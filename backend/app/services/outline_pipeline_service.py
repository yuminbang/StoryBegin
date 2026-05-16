import json
import re
import logging
import difflib
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

from sqlalchemy import and_, text
from sqlalchemy.orm import Session

from app.models.novel import Novel
from app.models.outline import ChapterOutline, MasterOutline, VolumeOutline
from app.services import character_service, world_service
from app.services.llm_service import llm_service
from app.services.outline_service import OutlineService

OUTLINE_PIPELINE_NODE_IDS = [
    "outline_ctx_load",
    "outline_ctx_gate",
    "outline_info_pack",
    "outline_master_designer",
    "outline_volume_designer",
    "outline_chapter_ready_check",
    "outline_chapter_info_pack",
    "outline_loop_source",
    "outline_loop",
    "outline_full_load",
    "outline_modify_intent",
    "outline_master_modify",
    "outline_global_impact",
    "outline_volume_batch_update",
    "outline_volume_modify",
    "outline_volume_impact",
    "outline_volume_cross_gate",
    "outline_adjacent_sync",
    "outline_volume_write",
    "outline_chapter_direct_modify",
    "outline_neighbor_check",
    "outline_chapter_write",
    "outline_clarify",
    "outline_affected_locator",
    "outline_affected_gate",
    "outline_cascade_update",
    "outline_cascade_check",
    "outline_opt_finalize",
]

MAX_CHAPTERS_PER_VOLUME = 300
MAX_TOTAL_CHAPTERS = 2000
OUTLINE_MODIFY_INTENT_ORDER = ["master", "volume", "chapter"]
OUTLINE_MODIFY_INTENT_INDEX = {key: idx for idx, key in enumerate(OUTLINE_MODIFY_INTENT_ORDER)}
OUTLINE_MODIFY_INTENT_META = {
    "master": {"id": 1, "name": "总纲修改"},
    "volume": {"id": 2, "name": "分卷大纲修改"},
    "chapter": {"id": 3, "name": "细纲修改"},
    "unknown": {"id": 4, "name": "意图不明"},
}


def _normalize_positive_int(value: Any, fallback: int = 0) -> int:
    try:
        number = int(value)
        if number > 0:
            return number
    except Exception:
        pass
    return fallback


def _normalize_string_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in re.split(r"[，,、;；/]", value) if item.strip()]
    return []


def _trim_text(value: Any, max_len: int = 600) -> str:
    text = str(value or "").strip()
    if len(text) <= max_len:
        return text
    if max_len <= 3:
        return text[:max_len]
    return f"{text[:max_len - 3]}..."


def _pick_first_array(*values: Any) -> List[Any]:
    for value in values:
        if isinstance(value, list):
            return value
    return []


def _pick_first_object(*values: Any) -> Dict[str, Any]:
    for value in values:
        if isinstance(value, dict):
            return value
    return {}


def _raw_decode_first_json_value(text: str) -> Optional[Any]:
    if not text:
        return None
    decoder = json.JSONDecoder()
    for matched in re.finditer(r"[\{\[]", text):
        start = matched.start()
        try:
            value, _ = decoder.raw_decode(text[start:])
            return value
        except Exception:
            continue
    return None


def _extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    candidate_texts = [text]
    for block in re.findall(r"```json\s*([\s\S]*?)\s*```", text, re.IGNORECASE):
        candidate_texts.append(block)
    for block in re.findall(r"```\s*([\s\S]*?)\s*```", text, re.IGNORECASE):
        candidate_texts.append(block)

    for candidate in candidate_texts:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
        parsed = _raw_decode_first_json_value(candidate)
        if isinstance(parsed, dict):
            return parsed
    return None


def _extract_json_array_from_text(text: str) -> Optional[List[Dict[str, Any]]]:
    if not text:
        return None
    candidate_texts = [text]
    for block in re.findall(r"```json\s*([\s\S]*?)\s*```", text, re.IGNORECASE):
        candidate_texts.append(block)
    for block in re.findall(r"```\s*([\s\S]*?)\s*```", text, re.IGNORECASE):
        candidate_texts.append(block)

    for candidate in candidate_texts:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, list):
                return [item for item in parsed if isinstance(item, dict)]
        except Exception:
            pass
        parsed = _raw_decode_first_json_value(candidate)
        if isinstance(parsed, list):
            return [item for item in parsed if isinstance(item, dict)]
    return None


def _dedupe_modify_intents(intents: Any) -> List[str]:
    raw_items = intents if isinstance(intents, list) else []
    output: List[str] = []
    seen = set()
    for item in raw_items:
        key = str(item or "").strip()
        if key not in OUTLINE_MODIFY_INTENT_ORDER:
            continue
        if key in seen:
            continue
        seen.add(key)
        output.append(key)
    return output


def _sort_modify_intents(intents: Any) -> List[str]:
    return sorted(
        _dedupe_modify_intents(intents),
        key=lambda key: OUTLINE_MODIFY_INTENT_INDEX.get(key, 10_000),
    )


def _extract_modify_intents_by_keywords(query: str) -> List[str]:
    lowered = str(query or "").lower()
    hits: List[str] = []
    if re.search(r"(总纲|主线|全局|结局方向|核心冲突|主角弧线|核心命题|主题方向)", lowered):
        hits.append("master")
    if re.search(r"(分卷|卷纲|第\s*\d+\s*卷|卷首|卷尾|卷内|本卷|相邻卷|跨卷)", lowered):
        hits.append("volume")
    if re.search(r"(细纲|章纲|章节细纲|第\s*\d+\s*章|邻章|上一章|下一章|章节钩子|章尾钩子|chapter\s*hook|\bhook\b)", lowered):
        hits.append("chapter")
    return _sort_modify_intents(hits)


def _extract_target_volume_from_query(query: str) -> Optional[int]:
    matched = re.search(r"第\s*(\d+)\s*卷", str(query or ""))
    if not matched:
        return None
    value = _normalize_positive_int(matched.group(1), 0)
    return value if value > 0 else None


def _build_modify_execution_plan(requested_intents: Any) -> List[str]:
    # 大纲修改分支采用“显式意图分发”：
    # - 单意图：只执行对应路径
    # - 多意图：按识别结果组合执行（总纲 -> 分卷 -> 细纲）
    # 不隐式补齐父级修改，避免细纲定向修改误触发上层链路。
    return _sort_modify_intents(requested_intents)


def _select_modify_primary_intent(classification: Any, requested_intents: Any) -> str:
    cls = str(classification or "").strip()
    if cls in OUTLINE_MODIFY_INTENT_ORDER:
        return cls
    ranked = _sort_modify_intents(requested_intents)
    if ranked:
        return ranked[-1]
    return "unknown"


def _normalize_modify_intent_items(value: Any) -> List[Dict[str, Any]]:
    items = value if isinstance(value, list) else []
    output: List[Dict[str, Any]] = []
    for raw in items:
        item = raw if isinstance(raw, dict) else {}
        intent = str(item.get("intent") or item.get("level") or "").strip()
        if intent not in OUTLINE_MODIFY_INTENT_ORDER:
            continue
        target_volume = _normalize_positive_int(item.get("target_volume"), 0)
        target_chapters = []
        for chapter in _pick_first_array(item.get("target_chapters")):
            value_num = _normalize_positive_int(chapter, 0)
            if value_num > 0:
                target_chapters.append(value_num)
        output.append({
            "intent": intent,
            "target_volume": target_volume if target_volume > 0 else None,
            "target_chapters": sorted(list(set(target_chapters))),
            "summary": _trim_text(item.get("summary"), 240),
        })
    return output


def _suggest_volume_count(total_word_count: int) -> int:
    if total_word_count >= 2_000_000:
        return 7
    if total_word_count >= 1_000_000:
        return 5
    if total_word_count >= 500_000:
        return 4
    if total_word_count >= 200_000:
        return 3
    return 2


def _derive_volume_word_budget(total_word_count: int, volume_count: int) -> int:
    count = max(1, volume_count)
    base_total = total_word_count if total_word_count > 0 else 200_000
    return max(15_000, round(base_total / count))


def _build_default_volume_blocks(volume_outline: Dict[str, Any], volume_index: int) -> List[Dict[str, Any]]:
    chapter_plans = _pick_first_array(volume_outline.get("chapter_plans"))
    themes = []
    for idx, plan in enumerate(chapter_plans[:6]):
        theme = str(plan.get("core_event") or plan.get("summary") or plan.get("title") or "").strip()
        if not theme:
            theme = f"剧情块{idx + 1}"
        themes.append(theme)
    if not themes:
        themes = ["局面切入", "目标推进", "冲突升级", "局势反转", "卷尾收束"]
        if volume_index % 2 == 1:
            themes.append("新隐患引爆")
    tones = ["铺垫", "加压", "反转", "收尾", "再引爆", "再加压"]
    denominator = max(1, len(themes))
    chapter_target = max(6, len(chapter_plans) or 8)
    blocks: List[Dict[str, Any]] = []
    for idx, theme in enumerate(themes):
        blocks.append({
            "block_id": f"v{volume_index + 1}-b{idx + 1}",
            "theme": theme,
            "tone": tones[min(idx, len(tones) - 1)],
            "estimated_chapters": max(1, round(chapter_target / denominator)),
            "characters": [],
            "hook_in": "承接上一剧情节点" if idx > 0 else "承接上一卷卷尾局势",
            "hook_out": "引出下一剧情节点" if idx < len(themes) - 1 else "卷尾引爆新隐患",
        })
    return blocks


def _sanitize_key_characters(raw_items: Any) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    seen = set()
    for index, raw in enumerate(_pick_first_array(raw_items)[:20]):
        item = _pick_first_object(raw)
        name = _trim_text(item.get("name"), 80) or f"角色{index + 1}"
        role = _trim_text(item.get("role_in_volume") or item.get("role"), 120) or "关键推动角色"
        arc = _trim_text(item.get("arc_in_volume") or item.get("arc"), 260) or "推进卷内冲突并形成角色变化"
        dedupe_key = f"{name}|{role}|{arc}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        output.append({
            "name": name,
            "role_in_volume": role,
            "arc_in_volume": arc,
        })
    if not output:
        output = [{
            "name": "待补充角色",
            "role_in_volume": "核心配角",
            "arc_in_volume": "推动主角目标与冲突升级",
        }]
    return output


def _sanitize_plot_blocks(raw_items: Any, *, volume_id: str) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    seen = set()
    candidates = _pick_first_array(raw_items)
    for index, raw in enumerate(candidates[:6]):
        item = _pick_first_object(raw)
        block_index = max(1, _normalize_positive_int(item.get("block_index"), index + 1))
        block_id = _trim_text(item.get("block_id"), 80) or f"{volume_id}_b{block_index:02d}"
        dedupe_key = block_id
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        title = _trim_text(item.get("block_title") or item.get("title"), 120) or f"剧情块{block_index}"
        output.append({
            "block_id": block_id,
            "block_index": block_index,
            "block_title": title,
            "tone": _trim_text(item.get("tone"), 40) or ("铺垫" if block_index == 1 else "加压"),
            "core_event": _trim_text(item.get("core_event") or item.get("event"), 260) or f"{title}推进本卷目标",
            "detail": _trim_text(item.get("detail"), 700) or f"{title}阶段围绕主角目标与对立力量推进，形成明确冲突与转折。",
            "estimated_chapters": max(1, _normalize_positive_int(item.get("estimated_chapters"), 2)),
            "hook_in": _trim_text(item.get("hook_in"), 220) or ("承接上一卷钩子与局势" if block_index == 1 else f"承接剧情块{block_index - 1}后果"),
            "hook_out": _trim_text(item.get("hook_out"), 220) or "引向下一剧情块",
        })

    while len(output) < 3:
        next_index = len(output) + 1
        output.append({
            "block_id": f"{volume_id}_b{next_index:02d}",
            "block_index": next_index,
            "block_title": f"剧情块{next_index}",
            "tone": "铺垫" if next_index == 1 else ("收尾" if next_index == 3 else "加压"),
            "core_event": f"剧情块{next_index}推进本卷目标",
            "detail": f"剧情块{next_index}补充分卷关键推进，确保卷内节奏完整。",
            "estimated_chapters": 2,
            "hook_in": "承接上一卷钩子与局势" if next_index == 1 else f"承接剧情块{next_index - 1}后果",
            "hook_out": "卷尾引爆下一卷隐患" if next_index == 3 else f"引向剧情块{next_index + 1}",
        })

    output = output[:6]
    for index, item in enumerate(output):
        item["block_index"] = index + 1
        if not str(item.get("block_id") or "").strip():
            item["block_id"] = f"{volume_id}_b{index + 1:02d}"
    return output


def _sanitize_volume_foreshadowing(raw_items: Any, *, volume_id: str, volume_index: int, volume_count: int) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    seen_ids = set()
    for index, raw in enumerate(_pick_first_array(raw_items)[:8]):
        item = _pick_first_object(raw)
        seed_id = _trim_text(item.get("foreshadowing_id"), 100) or f"{volume_id}_fs_{index + 1:03d}"
        if seed_id in seen_ids:
            continue
        seen_ids.add(seed_id)
        output.append({
            "foreshadowing_id": seed_id,
            "content": _trim_text(item.get("content"), 320),
            "expected_trigger_volume": _trim_text(item.get("expected_trigger_volume"), 40) or f"vol_{min(volume_count, volume_index + 1):03d}",
        })
    if not output:
        output = [{
            "foreshadowing_id": f"{volume_id}_fs_001",
            "content": f"第{volume_index}卷核心伏笔",
            "expected_trigger_volume": f"vol_{min(volume_count, volume_index + 1):03d}",
        }]
    return output


def _sanitize_volume_foreshadowing_triggered(raw_items: Any) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    seen = set()
    for raw in _pick_first_array(raw_items)[:8]:
        item = _pick_first_object(raw)
        seed_id = _trim_text(item.get("foreshadowing_id"), 100)
        trigger = _trim_text(item.get("trigger_description"), 320)
        if not seed_id and not trigger:
            continue
        dedupe_key = f"{seed_id}|{trigger}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        output.append({
            "foreshadowing_id": seed_id,
            "trigger_description": trigger,
        })
    return output


def _sanitize_inter_volume_connections(raw_items: Any, volume_list: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    valid_ids = [str(item.get("volume_id") or "").strip() for item in volume_list if str(item.get("volume_id") or "").strip()]
    valid_id_set = set(valid_ids)
    output_map: Dict[str, Dict[str, str]] = {}

    for raw in _pick_first_array(raw_items):
        item = _pick_first_object(raw)
        from_volume = str(item.get("from_volume") or "").strip()
        to_volume = str(item.get("to_volume") or "").strip()
        if not from_volume or not to_volume or from_volume == to_volume:
            continue
        if from_volume not in valid_id_set or to_volume not in valid_id_set:
            continue
        pair_key = f"{from_volume}->{to_volume}"
        if pair_key in output_map:
            continue
        output_map[pair_key] = {
            "from_volume": from_volume,
            "to_volume": to_volume,
            "connection_type": _trim_text(item.get("connection_type"), 80) or "钩子承接",
            "description": _trim_text(item.get("description"), 300) or "前后卷主冲突与钩子连续承接。",
        }

    for index in range(len(valid_ids) - 1):
        from_volume = valid_ids[index]
        to_volume = valid_ids[index + 1]
        pair_key = f"{from_volume}->{to_volume}"
        if pair_key in output_map:
            continue
        output_map[pair_key] = {
            "from_volume": from_volume,
            "to_volume": to_volume,
            "connection_type": "钩子承接",
            "description": f"第{index + 1}卷卷尾隐患在第{index + 2}卷卷首承接并升级。",
        }

    return list(output_map.values())


def _sanitize_global_foreshadowing_map(raw_items: Any, volume_list: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    valid_ids = [str(item.get("volume_id") or "").strip() for item in volume_list if str(item.get("volume_id") or "").strip()]
    valid_id_set = set(valid_ids)
    allowed_status = {"未触发", "已触发", "推进中"}
    output_map: Dict[str, Dict[str, str]] = {}

    for raw in _pick_first_array(raw_items):
        item = _pick_first_object(raw)
        seed_id = _trim_text(item.get("foreshadowing_id"), 100)
        if not seed_id or seed_id in output_map:
            continue
        planted_in = _trim_text(item.get("planted_in_volume"), 40)
        expected_trigger = _trim_text(item.get("expected_trigger_volume"), 40)
        status = _trim_text(item.get("status"), 20)
        output_map[seed_id] = {
            "foreshadowing_id": seed_id,
            "content": _trim_text(item.get("content"), 320),
            "planted_in_volume": planted_in if planted_in in valid_id_set else "",
            "status": status if status in allowed_status else "未触发",
            "expected_trigger_volume": expected_trigger if expected_trigger in valid_id_set else expected_trigger,
        }

    for volume in volume_list:
        planted_in = str(volume.get("volume_id") or "").strip()
        for seed in _pick_first_array(volume.get("foreshadowing")):
            item = _pick_first_object(seed)
            seed_id = _trim_text(item.get("foreshadowing_id"), 100)
            if not seed_id or seed_id in output_map:
                continue
            output_map[seed_id] = {
                "foreshadowing_id": seed_id,
                "content": _trim_text(item.get("content"), 320),
                "planted_in_volume": planted_in if planted_in in valid_id_set else "",
                "status": "未触发",
                "expected_trigger_volume": _trim_text(item.get("expected_trigger_volume"), 40),
            }

    if not output_map:
        for index, volume_id in enumerate(valid_ids[: max(1, min(3, len(valid_ids)) )]):
            seed_id = f"fs_global_{index + 1:03d}"
            output_map[seed_id] = {
                "foreshadowing_id": seed_id,
                "content": "",
                "planted_in_volume": volume_id,
                "status": "未触发",
                "expected_trigger_volume": valid_ids[min(len(valid_ids) - 1, index + 1)] if valid_ids else "",
            }

    return list(output_map.values())


def _allocate_chapters(blocks: List[Dict[str, Any]], volume_word_budget: int = 0) -> Dict[str, Any]:
    normalized_blocks = blocks if isinstance(blocks, list) else []
    
    total_weight = 0
    for block in normalized_blocks:
        total_weight += max(1, _normalize_positive_int(block.get("estimated_chapters"), 1))
    
    # 直接使用剧情块的预计章节数总和作为目标章节数
    target_chapters = max(1, total_weight)
    target_chapters = min(target_chapters, MAX_CHAPTERS_PER_VOLUME)

    allocations: List[Dict[str, Any]] = []
    allocated_total = 0
    block_count = max(1, len(normalized_blocks))
    for idx, block in enumerate(normalized_blocks):
        weight = max(1, _normalize_positive_int(block.get("estimated_chapters"), 1))
        
        if target_chapters == total_weight:
            chapter_count = weight
        else:
            remaining_slots = max(1, block_count - idx)
            remaining_capacity = max(remaining_slots, target_chapters - allocated_total)
            rough = max(1, round(target_chapters * weight / total_weight))
            if idx == block_count - 1:
                chapter_count = remaining_capacity
            else:
                chapter_count = min(remaining_capacity - (remaining_slots - 1), rough)
                chapter_count = max(1, chapter_count)
                
        start = allocated_total + 1
        end = start + chapter_count - 1
        allocated_total += chapter_count
        allocations.append({
            "block_id": block.get("block_id"),
            "theme": block.get("theme"),
            "tone": block.get("tone"),
            "core_event": block.get("core_event"),
            "detail": block.get("detail"),
            "chapter_count": chapter_count,
            "chapter_range": [start, end],
            "budget_words": chapter_count * 2500,
        })

    return {
        "target_chapters": allocated_total,
        "target_words": allocated_total * 2500,
        "allocations": allocations,
        "truncated_by_cap": target_chapters >= MAX_CHAPTERS_PER_VOLUME,
    }


def _build_chapter_summary(item: Dict[str, Any]) -> str:
    opening = _trim_text(item.get("opening") or item.get("hook_start"), 220) or "主角被迫承接上一章危机，必须立刻行动。"
    middle = _trim_text(item.get("middle") or item.get("main_actions"), 320) or "主角推进目标时遭遇多重阻碍，冲突在中段持续升温。"
    ending = _trim_text(item.get("ending") or item.get("result_and_cost"), 260) or "主角完成阶段任务但付出明确代价，局势进入新阶段。"
    hook = _trim_text(item.get("hook_end"), 220) or "新的危机已触发，下一章必须处理。"
    return f"开头：{opening} 中段：{middle} 结尾：{ending} 钩子：{hook}"


GENERIC_CHAPTER_PHRASES = [
    "推进阶段目标",
    "外部压力升级",
    "局势发生反转",
    "阶段目标推进并付出代价",
    "核心场景推进",
]
OLD_TEMPLATE_MARKERS = [
    "确保主线持续前进",
    "被迫调整方案并改变优先级",
    "阶段性进展，但付出明确代价",
    "刚稳住局面，却发现",
    "刚稳住局面",
    "短暂占优",
    "但真正操盘者尚未露面",
    "完成开场承接节点",
    "完成试探推进节点",
    "完成阻力升级节点",
    "完成反制博弈节点",
    "完成反转突破节点",
    "完成收束引爆节点",
]


def _normalize_compact_text(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    return re.sub(r"[\s，。、“”‘’！!？?；;：:\-—_、,.()\[\]{}]", "", text)


def _text_similarity(a: Any, b: Any) -> float:
    left = _normalize_compact_text(a)
    right = _normalize_compact_text(b)
    if not left or not right:
        return 0.0
    return difflib.SequenceMatcher(None, left, right).ratio()


def _is_generic_chapter_text(value: Any) -> bool:
    text = str(value or "").strip()
    if not text:
        return True
    return any(phrase in text for phrase in GENERIC_CHAPTER_PHRASES)


def _is_old_template_summary(value: Any) -> bool:
    text = str(value or "").strip()
    if not text:
        return False
    marker_count = sum(1 for marker in OLD_TEMPLATE_MARKERS if marker in text)
    return marker_count >= 2


def _is_low_value_hook_text(value: Any) -> bool:
    text = str(value or "").strip()
    if not text:
        return True
    if re.search(r"第\s*\d+\s*章后出现新阻碍", text):
        return True
    if any(marker in text for marker in ["推进阶段目标", "短暂占优", "刚稳住局面"]):
        return True
    if "下一章将围绕" in text and any(marker in text for marker in ["危机暂时压下", "刚取得阶段优势"]):
        return True
    return False


def _is_chapter_outline_low_quality(chapter: Dict[str, Any]) -> bool:
    chapter_obj = _pick_first_object(chapter)
    summary = str(chapter_obj.get("summary") or "").strip()
    goals = _normalize_string_list(chapter_obj.get("chapter_goals"))
    beats = _pick_first_array(chapter_obj.get("beats"))
    hooks = _pick_first_object(chapter_obj.get("foreshadow_actions"))
    hook_end = str(hooks.get("hook_end") or chapter_obj.get("hook_end") or "").strip()

    if len(summary) < 120:
        return True
    if len(goals) < 3:
        return True
    if len(beats) < 6:
        return True
    if not hook_end:
        return True
    if _is_low_value_hook_text(hook_end):
        return True
    if not ("开头：" in summary and "中段：" in summary and "结尾：" in summary):
        return True
    if _is_old_template_summary(summary):
        return True
    if _is_generic_chapter_text(summary) and len(summary) < 120:
        return True
    primary_goal = goals[0] if goals else ""
    if _is_generic_chapter_text(primary_goal) and len(goals) < 2:
        return True
    if any(not str(_pick_first_object(beat).get("content") or "").strip() for beat in beats):
        return True
    return False


def _resolve_block_progress(chapter_plan_map: Dict[int, Dict[str, Any]]) -> Dict[str, List[int]]:
    block_map: Dict[str, List[int]] = {}
    for chapter_no, plan in chapter_plan_map.items():
        plan_obj = _pick_first_object(plan)
        block_id = str(plan_obj.get("block_id") or "").strip()
        if not block_id:
            continue
        block_map.setdefault(block_id, []).append(chapter_no)
    for block_id in list(block_map.keys()):
        block_map[block_id] = sorted(list(set(block_map[block_id])))
    return block_map


def _pick_phase_name(index_in_block: int, total_in_block: int) -> Tuple[str, str]:
    total = max(1, total_in_block)
    index = max(1, index_in_block)
    ratio = index / total
    if ratio <= 0.18:
        return ("开场承接", "承接旧局势并确立本章目标")
    if ratio <= 0.36:
        return ("试探推进", "主角主动试探并获得阶段反馈")
    if ratio <= 0.56:
        return ("阻力升级", "外部阻碍与内部代价同步加压")
    if ratio <= 0.76:
        return ("反制博弈", "主角调整策略并与对手正面博弈")
    if ratio <= 0.92:
        return ("反转突破", "关键信息或选择触发局势反转")
    return ("收束引爆", "完成阶段收束并引爆下一章钩子")


def _split_story_clauses(text: Any) -> List[str]:
    raw = str(text or "").strip()
    if not raw:
        return []
    clauses = [seg.strip() for seg in re.split(r"[。；;！!?？\n]", raw) if seg.strip()]
    return [item for item in clauses if len(item) >= 4]


def _review_chapter_continuity(chapters: List[Dict[str, Any]], require_volume_tail: bool = True) -> Dict[str, Any]:
    issues: List[Dict[str, Any]] = []
    normalized = chapters if isinstance(chapters, list) else []
    for index, chapter in enumerate(normalized):
        chapter_no = _normalize_positive_int(chapter.get("chapter_number"), index + 1)
        summary = str(chapter.get("summary") or "").strip()
        goal = str(chapter.get("goal") or "").strip()
        conflict = str(chapter.get("conflict") or "").strip()
        hook_end = str(chapter.get("hook_end") or "").strip()
        hook_start = str(chapter.get("hook_start") or "").strip()
        if not summary:
            issues.append({
                "chapter_number": chapter_no,
                "issue_type": "内容失效",
                "reason": "章节摘要为空",
                "suggestion": "补充目标/冲突/转折/结果/钩子信息",
            })
        if not goal:
            issues.append({
                "chapter_number": chapter_no,
                "issue_type": "信息增量不足",
                "reason": "缺少本章目标",
                "suggestion": "增加明确目标并与上一章结果形成因果",
            })
        if not conflict:
            issues.append({
                "chapter_number": chapter_no,
                "issue_type": "冲突逻辑冲突",
                "reason": "缺少明确阻碍",
                "suggestion": "补充外部或内部冲突来源",
            })
        if index > 0:
            previous = normalized[index - 1]
            prev_hook_end = str(previous.get("hook_end") or "").strip()
            if prev_hook_end and not hook_start:
                issues.append({
                    "chapter_number": chapter_no,
                    "issue_type": "钩子断裂",
                    "reason": "缺少与前章钩子的承接描述",
                    "suggestion": "在章节开场补充承接句",
                })
        if index == len(normalized) - 1 and require_volume_tail and not hook_end:
            issues.append({
                "chapter_number": chapter_no,
                "issue_type": "卷尾弱化",
                "reason": "卷尾缺少引爆钩子",
                "suggestion": "补充“本卷收束 + 新隐患引爆”双任务钩子",
            })
        if index > 0:
            prev_summary = str(_pick_first_object(normalized[index - 1]).get("summary") or "").strip()
            if _text_similarity(summary, prev_summary) >= 0.86:
                issues.append({
                    "chapter_number": chapter_no,
                    "issue_type": "章节复写",
                    "reason": "与上一章摘要高度重复",
                    "suggestion": "改变本章目标、冲突类型与结果代价，避免同义改写",
                })

    return {
        "issue_count": len(issues),
        "issues": issues,
        "is_passed": len(issues) == 0,
    }


def _normalize_master_outline_document(
    raw_payload: Dict[str, Any],
    *,
    novel_info: Dict[str, Any],
    fallback_query: str,
    suggested_volume_count: int,
    target_word_count: int,
) -> Dict[str, Any]:
    raw_root = _pick_first_object(raw_payload)
    raw_doc = _pick_first_object(raw_root.get("master_outline"), raw_root.get("master_outline_document"), raw_root)
    genres = _normalize_string_list(novel_info.get("genres"))
    basic_info = _pick_first_object(raw_doc.get("basic_info"))
    core_concept = _pick_first_object(raw_doc.get("core_concept"))
    world_rules = _pick_first_object(raw_doc.get("world_rules"))
    protagonist = _pick_first_object(raw_doc.get("protagonist"))
    conflict = _pick_first_object(raw_doc.get("global_conflict_structure"))
    three_act = _pick_first_object(raw_doc.get("three_act_structure"))
    act_one = _pick_first_object(three_act.get("act_one"))
    act_two = _pick_first_object(three_act.get("act_two"))
    act_three = _pick_first_object(three_act.get("act_three"))
    emotional = _pick_first_object(raw_doc.get("emotional_rhythm_blueprint"))
    core_appeal = _pick_first_object(core_concept.get("core_appeal"))
    sub_themes = _normalize_string_list(core_concept.get("sub_themes"))
    hard_rules = _normalize_string_list(world_rules.get("hard_rules"))
    forbidden = _normalize_string_list(world_rules.get("narrative_forbidden_zones"))

    growth_stages = [
        item for item in _pick_first_array(protagonist.get("growth_arc_stages"))
        if isinstance(item, dict)
    ]
    if not growth_stages:
        growth_stages = [
            {
                "stage": 1,
                "description": "从被动求存到主动破局",
                "trigger": "核心冲突首次全面压顶",
                "internal_change": "从回避代价转向承担代价",
            }
        ]
    volume_count_from_growth = max(1, min(len(growth_stages), 12))
    normalized_volume_count = max(1, _normalize_positive_int(basic_info.get("volume_count"), suggested_volume_count))
    normalized_volume_count = max(normalized_volume_count, volume_count_from_growth)

    foreshadowing = [
        item for item in _pick_first_array(raw_doc.get("global_foreshadowing_seeds"))
        if isinstance(item, dict)
    ][:8]
    while len(foreshadowing) < 3:
        idx = len(foreshadowing) + 1
        foreshadowing.append({
            "foreshadowing_id": f"fs_master_{idx:03d}",
            "content": f"全书伏笔{idx}",
            "plant_timing": "前中期",
            "trigger_timing": "中后期",
            "significance": "推动主线冲突升级",
        })

    emotional_peaks = [
        item for item in _pick_first_array(emotional.get("key_emotional_peaks"))
        if isinstance(item, dict)
    ]
    while len(emotional_peaks) < 3:
        idx = len(emotional_peaks) + 1
        emotional_peaks.append({
            "timing": f"{idx * 20}%",
            "type": "爽点" if idx == 1 else ("泪点" if idx == 2 else "反转"),
            "description": f"关键情绪峰值{idx}",
        })

    normalized_doc = {
        "basic_info": {
            "title": _trim_text(basic_info.get("title") or novel_info.get("title"), 120) or "未命名小说",
            "genre": _trim_text(basic_info.get("genre") or (genres[0] if genres else "未定"), 80) or "未定",
            "sub_genre": _normalize_string_list(basic_info.get("sub_genre") or genres[1:3]),
            "target_word_count": max(50000, _normalize_positive_int(
                basic_info.get("target_word_count") or novel_info.get("expected_word_count"),
                target_word_count,
            )),
            "target_audience": _trim_text(basic_info.get("target_audience"), 200) or "网络文学核心读者",
            "narrative_perspective": _trim_text(basic_info.get("narrative_perspective"), 60) or "第三人称限知",
            "narrative_tone": _trim_text(basic_info.get("narrative_tone"), 120) or "成长与冲突并重",
            "volume_count": normalized_volume_count,
        },
        "core_concept": {
            "logline": _trim_text(core_concept.get("logline") or fallback_query, 80) or "主角在危机世界中为核心目标对抗强敌并完成自我蜕变",
            "core_theme": _trim_text(core_concept.get("core_theme"), 30) or "在代价中完成成长",
            "sub_themes": sub_themes or ["责任与自由", "秩序与变革"],
            "core_appeal": {
                "power_fantasy": _trim_text(core_appeal.get("power_fantasy"), 220) or "从被低估到能力兑现的持续跃升",
                "emotional_core": _trim_text(core_appeal.get("emotional_core"), 220) or "在失去与守护之间完成情感兑现",
                "unique_selling_point": _trim_text(core_appeal.get("unique_selling_point"), 220) or "体系设定与剧情博弈深度耦合",
            },
        },
        "world_rules": {
            "core_system": _trim_text(world_rules.get("core_system"), 260) or "核心体系围绕力量获取与代价平衡展开",
            "power_ceiling": _trim_text(world_rules.get("power_ceiling"), 180) or "主角终局触及体系天花板但需付出重大代价",
            "hard_rules": hard_rules or ["关键代价不可豁免", "核心规则不可随意改写"],
            "narrative_forbidden_zones": forbidden or ["禁止无代价终局开挂", "禁止核心情感线草率断裂"],
        },
        "protagonist": {
            "name": _trim_text(protagonist.get("name"), 80) or "主角",
            "starting_state": _trim_text(protagonist.get("starting_state"), 600) or "起点受限、能力不足、对世界认知片面",
            "ending_state": _trim_text(protagonist.get("ending_state"), 600) or "完成价值重构并具备承担全局代价的能力",
            "core_wound": _trim_text(protagonist.get("core_wound"), 280) or "早期失去导致的深层不安全感",
            "core_desire": _trim_text(protagonist.get("core_desire"), 220) or "赢得生存与尊严",
            "core_need": _trim_text(protagonist.get("core_need"), 220) or "学会承担代价并建立稳定信念",
            "growth_arc_stages": growth_stages[: max(normalized_volume_count, 1) * 2],
            "fatal_flaw": _trim_text(protagonist.get("fatal_flaw"), 220) or "在关键选择时过度追求控制导致判断偏差",
        },
        "core_characters": [
            item for item in _pick_first_array(raw_doc.get("core_characters")) if isinstance(item, dict)
        ][:20],
        "global_conflict_structure": {
            "surface_conflict": _trim_text(conflict.get("surface_conflict"), 320) or "主角与主要对立势力的公开对抗",
            "deep_conflict": _trim_text(conflict.get("deep_conflict"), 320) or "旧秩序与新路径之间的结构性冲突",
            "internal_conflict": _trim_text(conflict.get("internal_conflict"), 320) or "欲望与责任之间的内在撕裂",
            "antagonist_logic": _trim_text(conflict.get("antagonist_logic"), 420) or "对立面为维护自身秩序与利益持续行动，逻辑自洽",
        },
        "three_act_structure": {
            "act_one": {
                "scope": "全书前约25%",
                "core_mission": _trim_text(act_one.get("core_mission"), 220) or "建立局面并迫使主角卷入核心冲突",
                "inciting_incident": _trim_text(act_one.get("inciting_incident"), 220) or "打破主角原有平衡的关键事件",
                "first_plot_point": _trim_text(act_one.get("first_plot_point"), 220) or "主角正式进入不可回头的主线战场",
                "key_events_summary": _trim_text(act_one.get("key_events_summary"), 400) or "第一幕围绕世界导入、主角被迫行动与第一轮对抗展开。",
            },
            "act_two": {
                "scope": "全书25%～75%",
                "core_mission": _trim_text(act_two.get("core_mission"), 240) or "冲突升级、连续试错与认知反转",
                "midpoint": _trim_text(act_two.get("midpoint"), 220) or "中点揭示改变主角对全局判断",
                "lowest_point": _trim_text(act_two.get("lowest_point"), 220) or "主角在重大失去中坠入低谷",
                "key_events_summary": _trim_text(act_two.get("key_events_summary"), 400) or "第二幕推进联盟重组、代价升级与主角核心信念重塑。",
            },
            "act_three": {
                "scope": "全书后25%",
                "core_mission": _trim_text(act_three.get("core_mission"), 240) or "完成最终对决与情感收束",
                "climax": _trim_text(act_three.get("climax"), 220) or "主题与力量双重层面的最终对撞",
                "resolution": _trim_text(act_three.get("resolution"), 220) or "收束主线并为世界新秩序定调",
                "emotional_landing": _trim_text(act_three.get("emotional_landing"), 220) or "读者获得代价兑现后的情感释放",
            },
        },
        "global_foreshadowing_seeds": foreshadowing,
        "emotional_rhythm_blueprint": {
            "overall_tone_curve": _trim_text(emotional.get("overall_tone_curve"), 320) or "前期蓄力-中期震荡-后期高压收束-结尾释放",
            "key_emotional_peaks": emotional_peaks[:10],
            "pacing_notes": _trim_text(emotional.get("pacing_notes"), 260) or "前慢后快，关键卷节点显著提速",
        },
        "series_potential": {
            "is_standalone": bool(_pick_first_object(raw_doc.get("series_potential")).get("is_standalone", True)),
            "sequel_hook": _pick_first_object(raw_doc.get("series_potential")).get("sequel_hook"),
        },
    }
    return normalized_doc


def _extract_master_fields_from_document(master_doc: Dict[str, Any]) -> Dict[str, Any]:
    basic = _pick_first_object(master_doc.get("basic_info"))
    core = _pick_first_object(master_doc.get("core_concept"))
    protagonist = _pick_first_object(master_doc.get("protagonist"))
    conflict = _pick_first_object(master_doc.get("global_conflict_structure"))
    act_one = _pick_first_object(_pick_first_object(master_doc.get("three_act_structure")).get("act_one"))
    act_two = _pick_first_object(_pick_first_object(master_doc.get("three_act_structure")).get("act_two"))
    act_three = _pick_first_object(_pick_first_object(master_doc.get("three_act_structure")).get("act_three"))
    protagonist_arc = {
        "start_state": protagonist.get("starting_state"),
        "midpoint_change": act_two.get("midpoint"),
        "end_state": protagonist.get("ending_state"),
        "growth_points": [item.get("description") for item in _pick_first_array(protagonist.get("growth_arc_stages")) if isinstance(item, dict) and item.get("description")],
        "core_desire": protagonist.get("core_desire"),
        "core_need": protagonist.get("core_need"),
        "fatal_flaw": protagonist.get("fatal_flaw"),
    }
    return {
        "core_synopsis": _trim_text(core.get("logline"), 3000) or _trim_text(act_one.get("key_events_summary"), 3000),
        "protagonist_arc": protagonist_arc,
        "ending_direction": _trim_text(act_three.get("resolution") or act_three.get("emotional_landing"), 1200),
        "volume_count": max(1, _normalize_positive_int(basic.get("volume_count"), _normalize_positive_int(basic.get("target_word_count"), 0) // 250000 or 1)),
        "total_word_count": max(50000, _normalize_positive_int(basic.get("target_word_count"), 100000)),
        "main_conflicts": [
            {"name": "表层冲突", "description": conflict.get("surface_conflict")},
            {"name": "深层冲突", "description": conflict.get("deep_conflict")},
            {"name": "内在冲突", "description": conflict.get("internal_conflict")},
        ],
        "key_milestones": [
            {"chapter": 1, "event": act_one.get("inciting_incident") or "激励事件"},
            {"chapter": 2, "event": act_one.get("first_plot_point") or "第一转折"},
            {"chapter": 3, "event": act_two.get("midpoint") or "中点反转"},
            {"chapter": 4, "event": act_two.get("lowest_point") or "最低谷"},
            {"chapter": 5, "event": act_three.get("climax") or "最终对决"},
        ],
    }


class OutlinePipelineService:
    def __init__(
        self,
        db: Session,
        user_id: str,
        novel_id: str,
        query: str,
        conversation_history: Optional[List[str]] = None,
        max_loop: int = 50,
        route_level: Optional[str] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.db = db
        self.user_id = str(user_id)
        self.novel_id = str(novel_id)
        self.query = str(query or "").strip()
        self.history = [str(item).strip() for item in (conversation_history or []) if str(item).strip()]
        self.max_loop = max(1, min(int(max_loop or 50), 100))
        self.route_level = route_level
        self.node_outputs: Dict[str, Dict[str, Any]] = {}
        self.outline_service = OutlineService(db, self.novel_id)
        self.novel: Optional[Novel] = None
        self.global_generated_chapter_count = 0
        self.progress_callback = progress_callback

    def _emit_progress(
        self,
        node_id: str,
        status: str,
        input_payload: Optional[Dict[str, Any]] = None,
        output_payload: Optional[Dict[str, Any]] = None,
        *,
        reason: Optional[str] = None,
        matched_branch: Optional[str] = None,
    ) -> None:
        if not callable(self.progress_callback):
            return
        try:
            self.progress_callback({
                "node_id": node_id,
                "status": status,
                "input": input_payload or {},
                "output": output_payload or {},
                "reason": reason,
                "matched_branch": matched_branch,
            })
        except Exception:
            # Progress reporting must not affect the main execution path.
            return

    def _record_running(
        self,
        node_id: str,
        input_payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        self._emit_progress(node_id, "running", input_payload=input_payload or {})

    def _record_success(
        self,
        node_id: str,
        input_payload: Dict[str, Any],
        output_payload: Dict[str, Any],
        matched_branch: Optional[str] = None,
    ) -> None:
        self.node_outputs[node_id] = {
            "status": "success",
            "input": input_payload or {},
            "output": output_payload or {},
            "matched_branch": matched_branch,
        }
        self._emit_progress(
            node_id,
            "success",
            input_payload=input_payload,
            output_payload=output_payload,
            matched_branch=matched_branch,
        )

    def _record_skipped(
        self,
        node_id: str,
        reason: str,
        input_payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.node_outputs[node_id] = {
            "status": "skipped",
            "reason": reason,
            "input": input_payload or {},
            "output": {"skipped": True, "reason": reason},
            "matched_branch": None,
        }
        self._emit_progress(
            node_id,
            "skipped",
            input_payload=input_payload or {},
            output_payload={"skipped": True, "reason": reason},
            reason=reason,
        )

    def _ensure_all_nodes_recorded(self) -> None:
        for node_id in OUTLINE_PIPELINE_NODE_IDS:
            if node_id not in self.node_outputs:
                self._record_skipped(node_id, "该节点在本次路径未执行")

    def _serialize_novel(self, novel: Novel) -> Dict[str, Any]:
        return {
            "id": novel.id,
            "title": novel.title,
            "synopsis": novel.synopsis,
            "expected_word_count": novel.expected_word_count,
            "genres": novel.genres or [],
            "cover_image": novel.cover_image,
            "status": novel.status,
            "current_words": novel.current_words,
            "current_chapters": novel.current_chapters,
            "created_at": novel.created_at.isoformat() if getattr(novel, "created_at", None) else None,
            "updated_at": novel.updated_at.isoformat() if getattr(novel, "updated_at", None) else None,
        }

    def _serialize_world_context(self) -> Dict[str, Any]:
        categories = world_service.get_categories_by_novel(self.db, self.novel_id)
        entries = world_service.get_entries_by_novel(self.db, self.novel_id)
        relations = world_service.get_relations_by_novel(self.db, self.novel_id)
        return {
            "categories": [
                {
                    "id": item.id,
                    "name": item.name,
                    "icon": item.icon,
                    "is_preset": item.is_preset,
                    "sort_order": item.sort_order,
                }
                for item in categories
            ],
            "entries": [
                {
                    "id": item.id,
                    "category_id": item.category_id,
                    "name": item.name,
                    "description": item.description,
                    "tags": item.tags or [],
                }
                for item in entries
            ],
            "relations": relations,
        }

    def _serialize_characters(self) -> List[Dict[str, Any]]:
        characters, _ = character_service.get_characters_by_novel(self.db, self.novel_id, skip=0, limit=500)
        return [
            {
                "id": item.id,
                "name": item.name,
                "aliases": item.aliases or [],
                "gender": item.gender,
                "role": item.role,
                "faction": item.faction,
                "description": item.description,
                "avatar": item.avatar,
            }
            for item in characters
        ]

    def _serialize_master(self, master: Optional[MasterOutline]) -> Optional[Dict[str, Any]]:
        if not master:
            return None
        qa_result = master.qa_result if isinstance(master.qa_result, dict) else {}
        return {
            "id": master.id,
            "novel_id": master.novel_id,
            "core_synopsis": master.core_synopsis,
            "protagonist_arc": master.protagonist_arc,
            "ending_direction": master.ending_direction,
            "volume_count": master.volume_count,
            "total_word_count": master.total_word_count,
            "main_conflicts": master.main_conflicts,
            "key_milestones": master.key_milestones,
            "qa_result": qa_result or None,
            "master_outline_document": qa_result.get("master_outline_document") if isinstance(qa_result, dict) else None,
            "status": master.status,
            "updated_at": master.updated_at.isoformat() if master.updated_at else None,
        }

    def _serialize_volume(self, volume: VolumeOutline) -> Dict[str, Any]:
        conflict_progress = volume.conflict_progress if isinstance(volume.conflict_progress, dict) else {}
        return {
            "id": volume.id,
            "novel_id": volume.novel_id,
            "volume_number": volume.volume_number,
            "title": volume.title,
            "theme": volume.theme,
            "chapter_plans": volume.chapter_plans or [],
            "volume_climax": volume.volume_climax,
            "word_budget": volume.word_budget,
            "conflict_progress": conflict_progress or None,
            "character_arc_progress": volume.character_arc_progress if isinstance(volume.character_arc_progress, dict) else None,
            "volume_outline_document": conflict_progress.get("volume_outline_document") if isinstance(conflict_progress, dict) else None,
            "status": volume.status,
            "updated_at": volume.updated_at.isoformat() if volume.updated_at else None,
        }

    def _serialize_chapter(self, chapter: ChapterOutline, volume_map: Dict[int, int]) -> Dict[str, Any]:
        hooks = chapter.foreshadow_actions if isinstance(chapter.foreshadow_actions, dict) else {}
        chapter_number = _normalize_positive_int(chapter.chapter_number, 0)
        return {
            "id": chapter.id,
            "chapter_number": chapter_number,
            "volume_number": volume_map.get(chapter_number),
            "title": chapter.title,
            "summary": chapter.summary,
            "word_budget": chapter.word_budget,
            "chapter_goals": chapter.chapter_goals or [],
            "beats": chapter.beats or [],
            "foreshadow_actions": chapter.foreshadow_actions or {},
            "involved_characters": chapter.involved_characters or [],
            "scenes": chapter.scenes or [],
            "hook_start": hooks.get("hook_start"),
            "hook_end": hooks.get("hook_end"),
            "status": chapter.status,
            "updated_at": chapter.updated_at.isoformat() if chapter.updated_at else None,
        }

    def _build_volume_chapter_map(self, volumes: List[VolumeOutline]) -> Dict[int, int]:
        mapping: Dict[int, int] = {}
        for volume in volumes:
            chapter_plans = volume.chapter_plans if isinstance(volume.chapter_plans, list) else []
            for item in chapter_plans:
                if not isinstance(item, dict):
                    continue
                chapter_number = _normalize_positive_int(item.get("chapter_number"), 0)
                if chapter_number <= 0:
                    continue
                mapping[chapter_number] = volume.volume_number
        return mapping

    def _estimate_volume_target_chapter_count(self, volume: Dict[str, Any]) -> int:
        chapter_plans = _pick_first_array(volume.get("chapter_plans"))
        inferred_from_plans = len([item for item in chapter_plans if isinstance(item, dict)])

        volume_doc = _pick_first_object(
            volume.get("volume_outline_document"),
            _pick_first_object(volume.get("conflict_progress")).get("volume_outline_document"),
        )
        volume_number = _normalize_positive_int(volume.get("volume_number"), 1)
        doc_volume = {}
        for item in _pick_first_array(volume_doc.get("volume_list")):
            candidate = _pick_first_object(item)
            if _normalize_positive_int(candidate.get("volume_index"), 0) == volume_number:
                doc_volume = candidate
                break
        if not doc_volume:
            doc_volume = _pick_first_object(_pick_first_array(volume_doc.get("volume_list"))[0] if _pick_first_array(volume_doc.get("volume_list")) else {})
        estimated = _normalize_positive_int(
            _pick_first_object(doc_volume.get("scale")).get("estimated_chapters"),
            0,
        )
        if estimated <= 0:
            estimated = max(1, _normalize_positive_int(volume.get("word_budget"), 30000) // 2500)
        return max(estimated, inferred_from_plans)

    async def _ensure_chapter_resource_context(
        self,
        *,
        volume_number: int,
        volume_outline: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        章节细纲设计时补齐基础角色/世界观信息，形成闭环。
        """
        world_context = self._serialize_world_context()
        characters = self._serialize_characters()
        created_world_entries: List[str] = []
        created_characters: List[str] = []

        # 世界观兜底：确保至少有规则、地理、势力三个支撑要素
        if len(_pick_first_array(world_context.get("entries"))) < 6:
            from app.schemas.world import WorldCategoryCreate, WorldEntryCreate

            fallback_categories = ["规则法则", "地理位置", "势力组织"]
            for category_name in fallback_categories:
                category = world_service.get_category_by_name(self.db, self.novel_id, category_name)
                if not category:
                    category = world_service.create_category(
                        self.db,
                        WorldCategoryCreate(
                            novel_id=self.novel_id,
                            name=category_name,
                            icon=None,
                            sort_order=99,
                        ),
                    )
                existing_entries = [
                    item for item in world_service.get_entries_by_novel(self.db, self.novel_id)
                    if item.category_id == category.id
                ]
                if len(existing_entries) >= 2:
                    continue
                seed_name = {
                    "规则法则": f"第{volume_number}卷代价规则",
                    "地理位置": f"第{volume_number}卷核心战场",
                    "势力组织": f"第{volume_number}卷对立势力",
                }.get(category_name, f"第{volume_number}卷补充设定")
                seed_desc = {
                    "规则法则": "能力使用必须支付明确代价，且代价会累积影响后续行动。",
                    "地理位置": f"围绕“{_trim_text(volume_outline.get('core_theme'), 40) or '本卷冲突'}”展开的高压场域。",
                    "势力组织": "与主角目标形成持续阻碍与博弈关系的关键组织。",
                }.get(category_name, "用于承载本卷关键冲突推进。")
                entry = world_service.create_entry(
                    self.db,
                    WorldEntryCreate(
                        category_id=category.id,
                        name=seed_name,
                        description=seed_desc,
                        aliases=[],
                        attributes={},
                        tags=["自动补全", "章节细纲"],
                        related_characters=[],
                        icon=None,
                    ),
                )
                created_world_entries.append(entry.name)

        # 角色兜底：确保有足够推动剧情的可用角色
        if len(characters) < 4:
            from app.schemas.character import CharacterCreate

            for idx in range(len(characters) + 1, 5):
                name = f"补充角色{idx}"
                try:
                    character = character_service.create_character(
                        self.db,
                        CharacterCreate(
                            novel_id=self.novel_id,
                            name=name,
                            aliases=[],
                            gender=None,
                            initial_age=None,
                            current_age=None,
                            role="配角",
                            faction=None,
                            description="用于推动章节冲突与信息揭示的功能性角色。",
                            avatar=None,
                        ),
                    )
                    created_characters.append(character.name)
                except Exception:
                    continue

        refreshed_world = self._serialize_world_context()
        refreshed_characters = self._serialize_characters()
        return {
            "world_entry_count": len(_pick_first_array(refreshed_world.get("entries"))),
            "character_count": len(refreshed_characters),
            "created_world_entries": created_world_entries,
            "created_characters": created_characters,
            "world_context": refreshed_world,
            "character_context": refreshed_characters,
        }

    def _load_outline_context(self) -> Dict[str, Any]:
        master = self.db.query(MasterOutline).filter(MasterOutline.novel_id == self.novel_id).first()
        volumes = self.db.query(VolumeOutline).filter(
            VolumeOutline.novel_id == self.novel_id
        ).all()
        chapters = self.db.query(ChapterOutline).filter(
            ChapterOutline.novel_id == self.novel_id
        ).all()
        volumes = sorted(volumes, key=lambda item: _normalize_positive_int(getattr(item, "volume_number", 0), 0))
        chapters = sorted(chapters, key=lambda item: _normalize_positive_int(getattr(item, "chapter_number", 0), 0))
        chapter_volume_map = self._build_volume_chapter_map(volumes)
        serialized_master = self._serialize_master(master)
        serialized_volumes = [self._serialize_volume(item) for item in volumes]
        serialized_chapters = [self._serialize_chapter(item, chapter_volume_map) for item in chapters]
        master_count = 1 if serialized_master else 0
        volume_count = len(serialized_volumes)
        chapter_count = len(serialized_chapters)
        # 大纲新建分支以“总纲+分卷是否存在”为核心判断；仅有细纲时仍需先补齐上层大纲结构。
        is_outline_empty = (master_count == 0 and volume_count == 0)
        return {
            "master_outline": serialized_master,
            "volume_outlines": serialized_volumes,
            "chapter_outlines": serialized_chapters,
            "master_count": master_count,
            "volume_count": volume_count,
            "chapter_count": chapter_count,
            "outline_total_count": master_count + volume_count + chapter_count,
            "is_outline_empty": is_outline_empty,
        }

    def _is_outline_create_needed(self, outline_context: Dict[str, Any]) -> bool:
        if not isinstance(outline_context, dict):
            return True
        route_level = getattr(self, "route_level", None)
        if route_level == "master":
            master = _pick_first_object(outline_context.get("master_outline"))
            return not master
        if route_level == "volume":
            volumes = _pick_first_array(outline_context.get("volume_outlines"))
            return len(volumes) == 0
        if route_level == "chapter":
            return True

        explicit_flag = outline_context.get("is_outline_empty")
        if isinstance(explicit_flag, bool):
            return explicit_flag
        master = _pick_first_object(outline_context.get("master_outline"))
        volumes = _pick_first_array(outline_context.get("volume_outlines"))
        return not master and len(volumes) == 0

    async def _llm_json_dict(self, *, system_prompt: str, user_input: str) -> Optional[Dict[str, Any]]:
        try:
            output = await llm_service.generate_response(
                user_input=user_input,
                system_prompt=system_prompt,
                db=self.db,
                user_id=self.user_id,
            )
            return _extract_json_from_text(str(output or ""))
        except Exception:
            return None

    async def _llm_json_array(self, *, system_prompt: str, user_input: str) -> Optional[List[Dict[str, Any]]]:
        try:
            output = await llm_service.generate_response(
                user_input=user_input,
                system_prompt=system_prompt,
                db=self.db,
                user_id=self.user_id,
            )
            return _extract_json_array_from_text(str(output or ""))
        except Exception:
            return None

    async def _upsert_master_outline(self, payload: Dict[str, Any]) -> MasterOutline:
        def _resolve_char_limit(column_name: str, fallback: int) -> int:
            try:
                row = self.db.execute(
                    text(
                        """
                        SELECT CHARACTER_MAXIMUM_LENGTH
                        FROM INFORMATION_SCHEMA.COLUMNS
                        WHERE TABLE_SCHEMA = DATABASE()
                          AND TABLE_NAME = 'master_outlines'
                          AND COLUMN_NAME = :column_name
                        LIMIT 1
                        """
                    ),
                    {"column_name": column_name},
                ).first()
                if row and row[0]:
                    return max(32, min(int(row[0]), fallback))
            except Exception:
                pass
            return fallback

        core_synopsis_limit = _resolve_char_limit("core_synopsis", 3000)
        ending_direction_limit = _resolve_char_limit("ending_direction", 1200)

        raw_doc = _pick_first_object(
            payload.get("master_outline_document"),
            payload.get("master_outline"),
        )
        legacy_fields = _extract_master_fields_from_document(raw_doc) if raw_doc else {}

        existing = self.db.query(MasterOutline).filter(MasterOutline.novel_id == self.novel_id).first()
        cleaned = {
            "core_synopsis": _trim_text(payload.get("core_synopsis") or legacy_fields.get("core_synopsis"), core_synopsis_limit) or None,
            "protagonist_arc": payload.get("protagonist_arc") if isinstance(payload.get("protagonist_arc"), dict) else legacy_fields.get("protagonist_arc"),
            "ending_direction": _trim_text(payload.get("ending_direction") or legacy_fields.get("ending_direction"), ending_direction_limit) or None,
            "volume_count": max(1, _normalize_positive_int(payload.get("volume_count") or legacy_fields.get("volume_count"), 1)),
            "total_word_count": max(50000, _normalize_positive_int(payload.get("total_word_count") or legacy_fields.get("total_word_count"), 100000)),
            "main_conflicts": payload.get("main_conflicts") if isinstance(payload.get("main_conflicts"), list) else legacy_fields.get("main_conflicts"),
            "key_milestones": payload.get("key_milestones") if isinstance(payload.get("key_milestones"), list) else legacy_fields.get("key_milestones"),
        }
        if existing:
            for key, value in cleaned.items():
                setattr(existing, key, value)
            if raw_doc:
                qa_result = existing.qa_result if isinstance(existing.qa_result, dict) else {}
                existing.qa_result = {
                    **qa_result,
                    "master_outline_document": raw_doc,
                    "master_outline_prompt_version": "v2",
                }
            self.db.commit()
            self.db.refresh(existing)
            return existing
        created = await self.outline_service.create_master_outline(
            **cleaned,
            master_outline_document=raw_doc if raw_doc else None,
        )
        return created

    async def _upsert_volume_outline(self, volume_number: int, payload: Dict[str, Any]) -> VolumeOutline:
        existing = self.db.query(VolumeOutline).filter(
            and_(
                VolumeOutline.novel_id == self.novel_id,
                VolumeOutline.volume_number == volume_number,
            )
        ).first()
        volume_doc = _pick_first_object(payload.get("volume_outline_document"))
        if not volume_doc:
            doc_candidate = _pick_first_object(payload)
            if doc_candidate.get("volume_title") or doc_candidate.get("plot_blocks"):
                volume_doc = doc_candidate

        chapter_plans = payload.get("chapter_plans") if isinstance(payload.get("chapter_plans"), list) else []
        if not chapter_plans and isinstance(volume_doc.get("plot_blocks"), list):
            chapter_cursor = 1
            for idx, block in enumerate(volume_doc.get("plot_blocks") or []):
                if not isinstance(block, dict):
                    continue
                chapter_count = max(1, _normalize_positive_int(block.get("estimated_chapters"), 1))
                for offset in range(chapter_count):
                    chapter_plans.append({
                        "chapter_number": chapter_cursor,
                        "title": f"{_trim_text(block.get('block_title') or block.get('core_event') or '剧情推进', 80)}-{offset + 1}",
                        "core_event": _trim_text(block.get("core_event"), 220) or "推进主线",
                        "summary": _trim_text(block.get("detail"), 300),
                        "block_id": block.get("block_id") or f"vol_{volume_number:03d}_block_{idx + 1:02d}",
                    })
                    chapter_cursor += 1

        conflict_progress = payload.get("conflict_progress") if isinstance(payload.get("conflict_progress"), dict) else {}
        if volume_doc:
            conflict_progress = {
                **conflict_progress,
                "volume_outline_document": volume_doc,
                "conflict_stage": volume_doc.get("conflict_stage"),
                "conflict_type": volume_doc.get("conflict_type"),
                "core_theme": volume_doc.get("core_theme"),
            }
        character_arc_progress = payload.get("character_arc_progress") if isinstance(payload.get("character_arc_progress"), dict) else {}
        if volume_doc and isinstance(volume_doc.get("key_characters"), list):
            character_arc_progress = {
                **character_arc_progress,
                "key_characters": volume_doc.get("key_characters"),
                "protagonist_arc": volume_doc.get("protagonist_arc"),
            }

        cleaned = {
            "title": _trim_text(payload.get("title") or payload.get("volume_title"), 255) or f"第{volume_number}卷",
            "theme": _trim_text(payload.get("theme") or payload.get("core_theme"), 1500) or "推进主线冲突",
            "chapter_plans": chapter_plans,
            "volume_climax": _trim_text(
                payload.get("volume_climax")
                or _pick_first_object(payload.get("volume_ending")).get("goal_result_detail")
                or _pick_first_object(payload.get("volume_ending")).get("new_hidden_danger"),
                1000,
            ) or "卷末冲突升级",
            "word_budget": max(
                8000,
                _normalize_positive_int(
                    payload.get("word_budget")
                    or _pick_first_object(payload.get("scale")).get("word_count_target"),
                    30000,
                ),
            ),
            "conflict_progress": conflict_progress or None,
            "character_arc_progress": character_arc_progress or None,
        }
        if existing:
            for key, value in cleaned.items():
                setattr(existing, key, value)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        created = await self.outline_service.create_volume_outline(
            volume_number=volume_number,
            title=cleaned["title"],
            theme=cleaned["theme"],
            chapter_plans=cleaned["chapter_plans"],
            volume_climax=cleaned["volume_climax"],
            word_budget=cleaned["word_budget"],
            conflict_progress=cleaned["conflict_progress"],
            character_arc_progress=cleaned["character_arc_progress"],
            volume_outline_document=volume_doc if volume_doc else None,
        )
        return created

    async def _upsert_chapter_outline(self, chapter_number: int, payload: Dict[str, Any]) -> ChapterOutline:
        existing = self.db.query(ChapterOutline).filter(
            and_(
                ChapterOutline.novel_id == self.novel_id,
                ChapterOutline.chapter_number == chapter_number,
            )
        ).first()
        cleaned = {
            "title": _trim_text(payload.get("title"), 255) or f"第{chapter_number}章",
            "summary": _trim_text(payload.get("summary"), 3000),
            "beats": payload.get("beats") if isinstance(payload.get("beats"), list) else [],
            "word_budget": max(1200, _normalize_positive_int(payload.get("word_budget"), 2500)),
            "chapter_goals": _normalize_string_list(payload.get("chapter_goals")),
            "foreshadow_actions": payload.get("foreshadow_actions") if isinstance(payload.get("foreshadow_actions"), dict) else {},
            "involved_characters": _normalize_string_list(payload.get("involved_characters")),
            "scenes": payload.get("scenes") if isinstance(payload.get("scenes"), list) else [],
        }
        if existing:
            for key, value in cleaned.items():
                setattr(existing, key, value)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        created = await self.outline_service.create_chapter_outline(
            chapter_number=chapter_number,
            title=cleaned["title"],
            summary=cleaned["summary"],
            beats=cleaned["beats"],
            word_budget=cleaned["word_budget"],
            chapter_goals=cleaned["chapter_goals"],
            foreshadow_actions=cleaned["foreshadow_actions"],
            involved_characters=cleaned["involved_characters"],
            scenes=cleaned["scenes"],
        )
        return created

    async def _design_master_outline(self, design_context: Dict[str, Any]) -> Dict[str, Any]:
        logger.info("开始设计总纲...")
        novel_info = _pick_first_object(design_context.get("novel"))
        target_word_count = _normalize_positive_int(
            novel_info.get("expected_word_count") or novel_info.get("target_word_count"),
            200000,
        )
        suggested_volume_count = _suggest_volume_count(target_word_count)
        genre = _trim_text(_normalize_string_list(novel_info.get("genres"))[0] if _normalize_string_list(novel_info.get("genres")) else "未定", 80)
        synopsis = _trim_text(novel_info.get("synopsis"), 2000)
        character_profiles = _pick_first_array(design_context.get("characters"))[:30]
        worldview = _pick_first_object(design_context.get("world"))
        system_prompt = """
你是一位顶级网络小说总纲设计师，目标是输出“全书创作宪法”。
你只输出 JSON，不输出任何解释性文字。

【必须遵循的设计原则】
1) 总纲只回答全局问题：主题立意、角色弧线、冲突结构、三幕节奏、世界规则边界、读者情绪曲线。
2) core_theme 必须是有张力的命题，不是正确废话。
3) 主角必须同时有 core_desire 与 core_need，并存在张力；fatal_flaw 必须造成真实代价。
4) 冲突必须包含表层/深层/内在三层并相互关联；对立面逻辑自洽。
5) 三幕结构必须含：激励事件、第一转折、中点反转、最低谷、最终对决、结局情感落点。
6) hard_rules 与 narrative_forbidden_zones 不能为空，且可约束后续创作。
7) 全书级伏笔必须有“埋入时机 + 触发时机 + 触发意义”。
8) 不能写具体章节情节，只写结构与方向。

【输出结构（严格按此结构）】
{
  "master_outline": {
    "basic_info": {
      "title": "",
      "genre": "",
      "sub_genre": [],
      "target_word_count": 0,
      "target_audience": "",
      "narrative_perspective": "",
      "narrative_tone": ""
    },
    "core_concept": {
      "logline": "",
      "core_theme": "",
      "sub_themes": [],
      "core_appeal": {
        "power_fantasy": "",
        "emotional_core": "",
        "unique_selling_point": ""
      }
    },
    "world_rules": {
      "core_system": "",
      "power_ceiling": "",
      "hard_rules": [],
      "narrative_forbidden_zones": []
    },
    "protagonist": {
      "name": "",
      "starting_state": "",
      "ending_state": "",
      "core_wound": "",
      "core_desire": "",
      "core_need": "",
      "growth_arc_stages": [
        { "stage": 1, "description": "", "trigger": "", "internal_change": "" }
      ],
      "fatal_flaw": ""
    },
    "core_characters": [
      {
        "name": "",
        "role_type": "",
        "relationship_to_protagonist": "",
        "function_in_story": "",
        "arc_summary": "",
        "entry_timing": "",
        "exit_timing": ""
      }
    ],
    "global_conflict_structure": {
      "surface_conflict": "",
      "deep_conflict": "",
      "internal_conflict": "",
      "antagonist_logic": ""
    },
    "three_act_structure": {
      "act_one": {
        "scope": "全书前约25%",
        "core_mission": "",
        "inciting_incident": "",
        "first_plot_point": "",
        "key_events_summary": ""
      },
      "act_two": {
        "scope": "全书25%～75%",
        "core_mission": "",
        "midpoint": "",
        "lowest_point": "",
        "key_events_summary": ""
      },
      "act_three": {
        "scope": "全书后25%",
        "core_mission": "",
        "climax": "",
        "resolution": "",
        "emotional_landing": ""
      }
    },
    "global_foreshadowing_seeds": [
      {
        "foreshadowing_id": "fs_master_001",
        "content": "",
        "plant_timing": "",
        "trigger_timing": "",
        "significance": ""
      }
    ],
    "emotional_rhythm_blueprint": {
      "overall_tone_curve": "",
      "key_emotional_peaks": [
        { "timing": "", "type": "", "description": "" }
      ],
      "pacing_notes": ""
    },
    "series_potential": { "is_standalone": true, "sequel_hook": null }
  }
}

【硬性输出约束】
- logline <= 80 字
- core_theme <= 30 字
- 每幕 key_events_summary 150~400 字
- global_foreshadowing_seeds 3~8 条
- key_emotional_peaks 至少 3 条
- growth_arc_stages 数量与预计分卷数大致对应（每卷 1~2 段）
""".strip()
        user_input = (
            f"用户指令：{self.query}\n\n"
            f"输入信息：\n"
            f"- 小说类型：{genre}\n"
            f"- 目标总字数：{target_word_count}\n"
            f"- 小说简介：{synopsis}\n\n"
            f"角色信息：{json.dumps(character_profiles, ensure_ascii=False)[:5000]}\n\n"
            f"世界观信息：{json.dumps(worldview, ensure_ascii=False)[:5000]}\n\n"
            f"建议分卷数：{suggested_volume_count}"
        )
        parsed = await self._llm_json_dict(system_prompt=system_prompt, user_input=user_input)
        logger.info("总纲生成完成，开始清洗数据...")
        normalized_doc = _normalize_master_outline_document(
            _pick_first_object(parsed),
            novel_info=novel_info,
            fallback_query=self.query,
            suggested_volume_count=suggested_volume_count,
            target_word_count=target_word_count,
        )
        return {
            "master_outline_document": normalized_doc,
            **_extract_master_fields_from_document(normalized_doc),
        }

    async def _design_volume_outlines(self, master_outline: Dict[str, Any], design_context: Dict[str, Any]) -> Dict[str, Any]:
        master_doc = _pick_first_object(
            master_outline.get("master_outline_document"),
            _pick_first_object(master_outline.get("qa_result")).get("master_outline_document"),
            master_outline.get("master_outline"),
            master_outline,
        )
        basic_info = _pick_first_object(master_doc.get("basic_info"))
        target_word_count = max(
            50000,
            _normalize_positive_int(
                basic_info.get("target_word_count") or _pick_first_object(design_context.get("novel")).get("expected_word_count"),
                200000,
            ),
        )
        requested_volume_count = max(
            1,
            _normalize_positive_int(
                basic_info.get("volume_count"),
                _suggest_volume_count(target_word_count),
            ),
        )
        volume_count = min(max(1, requested_volume_count), self.max_loop)
        default_budget = _derive_volume_word_budget(target_word_count, volume_count)
        system_prompt = """
你是一位资深网络小说分卷大纲设计师。
你只输出 JSON，不输出任何解释性文字。

【任务目标】
在总纲约束下，完成当前分卷设计：每卷独立成立、卷间强衔接、冲突层级持续升级、伏笔可追踪。

【必须遵守的分卷规则】
1) 本次只需生成指定卷的大纲信息。
2) 每卷字数尽量均衡（允许 ±20%），章节以每章 2000~3000 字估算。
3) 卷首公式：从新局面切入 + 新目标确立（不重复背景说明）。
4) 卷尾公式：本卷目标完成/失败 + 新隐患引爆（必须同时满足“收束 + 引爆”）。
5) 相邻卷冲突层级必须升级，禁止同量级重复冲突。
6) 每卷拆 3~6 个剧情块，剧情块基调必须有起伏，不得连续三块同基调。
7) 每卷至少新增 1~3 个伏笔；非首卷至少推进 1 个前卷伏笔。

【输出结构（严格）】
{
  "volume_list": [
    {
      "volume_id": "",
      "volume_index": 1,
      "volume_title": "",
      "volume_subtitle": "",
      "scale": {
        "word_count_target": 0,
        "estimated_chapters": 0,
        "chapters_per_block": ""
      },
      "core_theme": "",
      "conflict_stage": "",
      "conflict_type": "",
      "protagonist_goal": "",
      "protagonist_arc": "",
      "key_characters": [
        { "name": "", "role_in_volume": "", "arc_in_volume": "" }
      ],
      "plot_blocks": [
        {
          "block_id": "",
          "block_index": 1,
          "block_title": "",
          "tone": "",
          "core_event": "",
          "detail": "",
          "estimated_chapters": 0,
          "hook_in": "",
          "hook_out": ""
        }
      ],
      "volume_opening": {
        "entry_point": "",
        "inherit_from_prev": null,
        "new_goal_established": ""
      },
      "volume_ending": {
        "goal_result": "",
        "goal_result_detail": "",
        "convergence": "",
        "new_hidden_danger": "",
        "cliffhanger_type": ""
      },
      "conflict_escalation_vs_prev": null,
      "foreshadowing": [
        { "foreshadowing_id": "", "content": "", "expected_trigger_volume": "" }
      ],
      "foreshadowing_triggered": [
        { "foreshadowing_id": "", "trigger_description": "" }
      ],
      "emotional_rhythm": ""
    }
  ],
  "inter_volume_connections": [
    { "from_volume": "", "to_volume": "", "connection_type": "", "description": "" }
  ],
  "global_foreshadowing_map": [
    {
      "foreshadowing_id": "",
      "content": "",
      "planted_in_volume": "",
      "status": "未触发",
      "expected_trigger_volume": ""
    }
  ]
}

【硬性输出约束】
- volume_list 数组中只包含当前生成的一卷（第 N 卷）
- inter_volume_connections 包含当前卷与前一卷的衔接（若是第一卷可留空）
- global_foreshadowing_map 包含当前卷新增的伏笔信息
- 每个 plot_blocks.detail 在 150~300 字
- 所有字段使用中文（ID 除外）
""".strip()

        parsed_candidates: List[Dict[str, Any]] = []
        all_inter_connections: List[Dict[str, Any]] = []
        all_global_foreshadowing_map: List[Dict[str, Any]] = []
        candidate_seen = set()

        logger.info(f"开始生成分卷大纲，共计划生成 {volume_count} 卷，每卷字数预算约 {default_budget} 字。")

        for index in range(volume_count):
            volume_index = index + 1
            logger.info(f"正在生成分卷大纲：第 {volume_index}/{volume_count} 卷...")
            
            previous_volumes_summary = ""
            if parsed_candidates:
                prev_summaries = []
                for prev in parsed_candidates:
                    prev_end = _pick_first_object(prev.get("volume_ending"))
                    prev_summaries.append(f"第{prev.get('volume_index', '')}卷《{prev.get('volume_title', '')}》：目标-{prev.get('protagonist_goal', '')}，结局-{prev_end.get('goal_result_detail', '')}")
                previous_volumes_summary = "\n".join(prev_summaries)

            user_input = (
                f"用户指令：{self.query}\n"
                f"小说基础信息：{json.dumps(_pick_first_object(design_context.get('novel')), ensure_ascii=False)}\n"
                f"目标字数：{target_word_count}\n"
                f"建议卷数：{volume_count}\n"
                f"当前需要生成：第 {volume_index} 卷\n"
            )
            if previous_volumes_summary:
                user_input += f"前置卷摘要：\n{previous_volumes_summary}\n"

            user_input += (
                f"总纲：{json.dumps(master_doc, ensure_ascii=False)[:12000]}\n"
                f"角色信息：{json.dumps(_pick_first_array(design_context.get('characters'))[:50], ensure_ascii=False)[:6000]}\n"
                f"世界观信息：{json.dumps(_pick_first_object(design_context.get('world')), ensure_ascii=False)[:6000]}"
            )
            
            logger.debug(f"正在调用 LLM 接口，生成第 {volume_index} 卷内容。")
            parsed = await self._llm_json_dict(system_prompt=system_prompt, user_input=user_input)
            logger.info(f"第 {volume_index} 卷大纲内容生成完成，开始解析与合并。")
            
            parsed_obj = _pick_first_object(parsed)
            parsed_volumes = _pick_first_array(parsed_obj.get("volume_list"))
            
            current_candidate = None
            for raw in parsed_volumes:
                candidate = _pick_first_object(raw)
                if not candidate:
                    continue
                candidate_index_val = _normalize_positive_int(candidate.get("volume_index") or candidate.get("volume_number"), 0)
                if candidate_index_val == volume_index or len(parsed_volumes) == 1:
                    current_candidate = candidate
                    break
            
            if not current_candidate and parsed_volumes:
                current_candidate = _pick_first_object(parsed_volumes[0])
                
            if current_candidate:
                candidate_id = str(current_candidate.get("volume_id") or "").strip()
                candidate_index_val = _normalize_positive_int(current_candidate.get("volume_index") or current_candidate.get("volume_number"), 0)
                candidate_title = _trim_text(current_candidate.get("volume_title") or current_candidate.get("title"), 120)
                candidate_key = candidate_id or (f"idx:{volume_index}" if volume_index > 0 else (f"title:{candidate_title}" if candidate_title else ""))
                if candidate_key and candidate_key not in candidate_seen:
                    if candidate_key:
                        candidate_seen.add(candidate_key)
                    current_candidate["volume_index"] = volume_index
                    parsed_candidates.append(current_candidate)

            all_inter_connections.extend(_pick_first_array(parsed_obj.get("inter_volume_connections")))
            all_global_foreshadowing_map.extend(_pick_first_array(parsed_obj.get("global_foreshadowing_map")))

        normalized_volumes: List[Dict[str, Any]] = []
        used_volume_ids = set()
        for index in range(volume_count):
            source = _pick_first_object(parsed_candidates[index] if index < len(parsed_candidates) else {})
            volume_index = index + 1
            raw_volume_id = _trim_text(source.get("volume_id"), 40)
            base_volume_id = raw_volume_id or f"vol_{volume_index:03d}"
            volume_id = base_volume_id
            suffix = 1
            while volume_id in used_volume_ids:
                volume_id = f"{base_volume_id}_{suffix:02d}"
                suffix += 1
            used_volume_ids.add(volume_id)

            raw_blocks = [
                _pick_first_object(item) for item in _pick_first_array(source.get("plot_blocks")) if isinstance(item, dict)
            ]
            if not raw_blocks:
                default_blocks = _build_default_volume_blocks(
                    {
                        "chapter_plans": source.get("chapter_plans") if isinstance(source.get("chapter_plans"), list) else [],
                    },
                    index,
                )
                raw_blocks = [
                    {
                        "block_id": item.get("block_id"),
                        "block_index": idx + 1,
                        "block_title": item.get("theme"),
                        "tone": item.get("tone"),
                        "core_event": item.get("theme"),
                        "detail": f"{item.get('theme')}：围绕本块目标推进并形成阶段性钩子。",
                        "estimated_chapters": item.get("estimated_chapters"),
                        "hook_in": item.get("hook_in"),
                        "hook_out": item.get("hook_out"),
                    }
                    for idx, item in enumerate(default_blocks)
                ]

            plot_blocks = _sanitize_plot_blocks(raw_blocks, volume_id=volume_id)
            estimated_chapters = max(
                6,
                _normalize_positive_int(
                    _pick_first_object(source.get("scale")).get("estimated_chapters"),
                    round(default_budget / 2500),
                ),
            )
            chapters_min = max(1, estimated_chapters // max(1, len(plot_blocks)))
            chapters_max = max(chapters_min, round(estimated_chapters / max(1, len(plot_blocks))))
            chapters_per_block = _trim_text(_pick_first_object(source.get("scale")).get("chapters_per_block"), 60) or f"{chapters_min}-{chapters_max}章/块"
            opening_obj = _pick_first_object(source.get("volume_opening"))
            ending_obj = _pick_first_object(source.get("volume_ending"))
            inherit_text = _trim_text(opening_obj.get("inherit_from_prev"), 220)

            normalized_volume = {
                "volume_id": volume_id,
                "volume_index": volume_index,
                "volume_title": _trim_text(source.get("volume_title") or source.get("title"), 120) or f"第{volume_index}卷",
                "volume_subtitle": _trim_text(source.get("volume_subtitle"), 120),
                "scale": {
                    "word_count_target": max(
                        10000,
                        _normalize_positive_int(
                            _pick_first_object(source.get("scale")).get("word_count_target") or source.get("word_budget"),
                            default_budget,
                        ),
                    ),
                    "estimated_chapters": estimated_chapters,
                    "chapters_per_block": chapters_per_block,
                },
                "core_theme": _trim_text(source.get("core_theme") or source.get("theme"), 220) or f"冲突升级阶段{volume_index}",
                "conflict_stage": _trim_text(source.get("conflict_stage"), 220) or ("个人层级冲突" if volume_index == 1 else f"第{volume_index}级冲突舞台"),
                "conflict_type": _trim_text(source.get("conflict_type"), 120) or "势力对抗",
                "protagonist_goal": _trim_text(source.get("protagonist_goal"), 260) or "完成本卷核心目标",
                "protagonist_arc": _trim_text(source.get("protagonist_arc"), 260) or "完成阶段性认知升级",
                "key_characters": _sanitize_key_characters(source.get("key_characters")),
                "plot_blocks": plot_blocks,
                "volume_opening": {
                    "entry_point": _trim_text(opening_obj.get("entry_point"), 220) or "承接前卷局面直接切入",
                    "inherit_from_prev": (inherit_text or f"承接第{volume_index - 1}卷卷尾隐患") if volume_index > 1 else None,
                    "new_goal_established": _trim_text(opening_obj.get("new_goal_established"), 220) or "确立本卷阶段目标",
                },
                "volume_ending": {
                    "goal_result": _trim_text(ending_obj.get("goal_result"), 40) or "部分完成",
                    "goal_result_detail": _trim_text(ending_obj.get("goal_result_detail"), 260) or "完成本卷阶段收束",
                    "convergence": _trim_text(ending_obj.get("convergence"), 220) or "完成本卷主题落点",
                    "new_hidden_danger": _trim_text(ending_obj.get("new_hidden_danger"), 260) or "引爆下一卷新隐患",
                    "cliffhanger_type": _trim_text(ending_obj.get("cliffhanger_type"), 40) or "升级型",
                },
                "conflict_escalation_vs_prev": (_trim_text(source.get("conflict_escalation_vs_prev"), 260) or "") if volume_index > 1 else None,
                "foreshadowing": _sanitize_volume_foreshadowing(
                    source.get("foreshadowing"),
                    volume_id=volume_id,
                    volume_index=volume_index,
                    volume_count=volume_count,
                ),
                "foreshadowing_triggered": _sanitize_volume_foreshadowing_triggered(source.get("foreshadowing_triggered")),
                "emotional_rhythm": _trim_text(source.get("emotional_rhythm"), 260) or "前压后扬，卷尾情绪抬升并留悬念",
            }
            normalized_volumes.append(normalized_volume)

        inter_connections = _sanitize_inter_volume_connections(
            all_inter_connections,
            normalized_volumes,
        )
        global_foreshadowing_map = _sanitize_global_foreshadowing_map(
            all_global_foreshadowing_map,
            normalized_volumes,
        )
        
        logger.info("全部分卷大纲生成与清洗完成。")

        return {
            "volume_list": normalized_volumes,
            "inter_volume_connections": inter_connections,
            "global_foreshadowing_map": global_foreshadowing_map,
        }

    async def _plan_volume_blocks(self, volume_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        current_volume = _pick_first_object(volume_context.get("current_volume_outline"))
        volume_doc = _pick_first_object(
            current_volume.get("volume_outline_document"),
            _pick_first_object(current_volume.get("conflict_progress")).get("volume_outline_document"),
        )
        doc_blocks = [
            _pick_first_object(item) for item in _pick_first_array(volume_doc.get("plot_blocks")) if isinstance(item, dict)
        ]
        if doc_blocks:
            normalized_blocks: List[Dict[str, Any]] = []
            for index, item in enumerate(doc_blocks):
                normalized_blocks.append({
                    "block_id": str(item.get("block_id") or f"v{volume_context.get('volume_index', 0) + 1}-b{index + 1}"),
                    "theme": _trim_text(item.get("block_title") or item.get("core_event"), 220) or f"剧情块{index + 1}",
                    "tone": _trim_text(item.get("tone"), 40) or "推进",
                    "core_event": _trim_text(item.get("core_event"), 220),
                    "detail": _trim_text(item.get("detail"), 500),
                    "estimated_chapters": max(1, _normalize_positive_int(item.get("estimated_chapters"), 2)),
                    "characters": _normalize_string_list(item.get("characters")),
                    "hook_in": _trim_text(item.get("hook_in"), 220) or "承接上一剧情节点",
                    "hook_out": _trim_text(item.get("hook_out"), 220) or "引出下一剧情节点",
                })
            if len(normalized_blocks) > 0:
                return normalized_blocks
        system_prompt = """
你是剧情块拆解专家。请输出严格 JSON 数组，每项结构：
{
  "block_id":"v1-b1",
  "theme":"剧情块主题",
  "tone":"铺垫|加压|反转|收尾|再引爆",
  "estimated_chapters":3,
  "characters":["角色类型"],
  "hook_in":"承接点",
  "hook_out":"引出点"
}
要求：将本卷拆成 3-6 个剧情块，且情绪节奏有起伏。
""".strip()
        user_input = (
            f"用户指令：{self.query}\n"
            f"当前卷：{json.dumps(current_volume, ensure_ascii=False)}\n"
            f"前一卷卷尾摘要：{volume_context.get('prev_volume_tail_summary') or ''}"
        )
        parsed = await self._llm_json_array(system_prompt=system_prompt, user_input=user_input)
        blocks = []
        if isinstance(parsed, list):
            for index, item in enumerate(parsed[:6]):
                estimated = max(1, _normalize_positive_int(item.get("estimated_chapters"), 2))
                blocks.append({
                    "block_id": str(item.get("block_id") or f"v{volume_context.get('volume_index', 0) + 1}-b{index + 1}"),
                    "theme": _trim_text(item.get("theme"), 200) or f"剧情块{index + 1}",
                    "tone": _trim_text(item.get("tone"), 40) or "推进",
                    "estimated_chapters": estimated,
                    "characters": _normalize_string_list(item.get("characters")),
                    "hook_in": _trim_text(item.get("hook_in"), 220) or "承接上一剧情节点",
                    "hook_out": _trim_text(item.get("hook_out"), 220) or "引出下一剧情节点",
                })
        if len(blocks) < 3:
            return _build_default_volume_blocks(current_volume, int(volume_context.get("volume_index") or 0))
        return blocks


    async def _generate_chapter_batch(
        self,
        *,
        volume_number: int,
        volume_outline: Dict[str, Any],
        chapter_allocation: Dict[str, Any],
        start_chapter_no: int,
        prev_tail_summary: str,
        retry_hint: Optional[List[Dict[str, Any]]] = None,
        max_new_chapters: Optional[int] = None,
        resource_context: Optional[Dict[str, Any]] = None,
        target_chapter_numbers: Optional[List[int]] = None,
        chapter_plan_map: Optional[Dict[int, Dict[str, Any]]] = None,
        existing_chapter_map: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        allocations = _pick_first_array(chapter_allocation.get("allocations"))
        plan_map = {
            _normalize_positive_int(key, 0): _pick_first_object(value)
            for key, value in (_pick_first_object(chapter_plan_map)).items()
            if _normalize_positive_int(key, 0) > 0
        } if isinstance(chapter_plan_map, dict) else {}
        existing_map = {
            _normalize_positive_int(key, 0): _pick_first_object(value)
            for key, value in (_pick_first_object(existing_chapter_map)).items()
            if _normalize_positive_int(key, 0) > 0
        } if isinstance(existing_chapter_map, dict) else {}

        if target_chapter_numbers:
            target_numbers = sorted({
                _normalize_positive_int(item, 0) for item in target_chapter_numbers
                if _normalize_positive_int(item, 0) > 0
            })
        else:
            chapter_total = sum(max(1, _normalize_positive_int(item.get("chapter_count"), 1)) for item in allocations)
            if max_new_chapters is not None:
                chapter_total = min(chapter_total, max(1, int(max_new_chapters)))
            remaining_budget = max(0, MAX_TOTAL_CHAPTERS - self.global_generated_chapter_count)
            chapter_total = max(1, min(chapter_total, remaining_budget, MAX_CHAPTERS_PER_VOLUME))
            target_numbers = [start_chapter_no + idx for idx in range(chapter_total)]

        if max_new_chapters is not None and len(target_numbers) > int(max_new_chapters):
            target_numbers = target_numbers[: int(max_new_chapters)]
        if not target_numbers:
            return []

        def _pick_allocation_by_chapter(chapter_no: int) -> Dict[str, Any]:
            for item in allocations:
                allocation_item = _pick_first_object(item)
                chapter_range = _pick_first_array(allocation_item.get("chapter_range"))
                if len(chapter_range) >= 2:
                    start_no = _normalize_positive_int(chapter_range[0], 0)
                    end_no = _normalize_positive_int(chapter_range[1], 0)
                    if start_no <= chapter_no <= end_no:
                        return allocation_item
            return {}

        allocation_by_block = {
            str(_pick_first_object(item).get("block_id") or "").strip(): _pick_first_object(item)
            for item in allocations
            if str(_pick_first_object(item).get("block_id") or "").strip()
        }
        block_progress_map = _resolve_block_progress(plan_map)

        resource = _pick_first_object(resource_context)
        character_context = _pick_first_object(resource.get("character_context"))
        world_context = _pick_first_object(resource.get("world_context"))
        character_names = [
            _trim_text(_pick_first_object(item).get("name"), 60)
            for item in _pick_first_array(character_context.get("characters"))
            if _trim_text(_pick_first_object(item).get("name"), 60)
        ]
        if not character_names:
            character_names = ["云澈", "重要配角", "对立角色"]
        world_labels = [
            _trim_text(_pick_first_object(item).get("name"), 80)
            for item in _pick_first_array(world_context.get("entries"))
            if _trim_text(_pick_first_object(item).get("name"), 80)
        ]
        if not world_labels:
            world_labels = ["宗门修炼场", "城中暗巷", "家族议事厅"]
        protagonist = next((name for name in character_names if "云澈" in name), character_names[0])
        if protagonist not in character_names:
            character_names.insert(0, protagonist)
        time_slots = ["凌晨", "清晨", "上午", "午后", "傍晚", "深夜"]
        strategy_steps = [
            "摸清敌方布局",
            "锁定关键线索",
            "争夺核心资源",
            "撬动潜在盟友",
            "拆解对手误导",
            "逆向布局反制",
            "公开逼宫抢占话语权",
            "回收伏笔并引爆下轮危机",
        ]
        chapter_function_cycle = [
            ("承接危机", "把上一章钩子落地为可执行任务"),
            ("线索侦察", "通过侦察与试探拿到关键信息"),
            ("局部对撞", "让双方围绕同一目标正面碰撞"),
            ("代价受挫", "主动推进后立即承受代价"),
            ("资源重组", "在资源短缺下重组方案"),
            ("主动反制", "把被动防守改为主动出击"),
            ("公开博弈", "将暗战拉到公开场域博弈"),
            ("真相反转", "通过信息反转重排优先级"),
            ("后果结算", "处理行动后果并修补结构裂缝"),
            ("卷内引爆", "在本章结尾抛出下一章硬钩子"),
        ]
        mission_verbs = ["调查", "潜入", "追踪", "试炼", "交涉", "伏击", "拆解", "守住", "夺回", "转移", "反钓", "公开对峙"]
        pressure_signals = ["时限压缩", "身份暴露风险", "盟友信任下滑", "规则惩罚", "资源断供", "暗线提前引爆"]
        conflict_catalog = [
            ("人物冲突", "对手直接拦截行动链路并逼迫正面应答"),
            ("目标冲突", "主目标与当前规则相冲突，不越线就无法推进"),
            ("内心冲突", "主角必须在短期收益与长期代价间立刻二选一"),
            ("信息冲突", "关键情报存在信息差，判断随时可能反转"),
            ("资源冲突", "关键资源被锁死，行动必须边推进边补给"),
        ]
        transition_verbs = ["迫使", "驱动", "引发", "逼出", "倒逼", "牵动"]

        output: List[Dict[str, Any]] = []
        previous_hook = _trim_text(prev_tail_summary, 220) or "承接上一章结尾危机"
        recent_summaries = [
            str(_pick_first_object(existing_map.get(num)).get("summary") or "").strip()
            for num in sorted(existing_map.keys())[-3:]
            if str(_pick_first_object(existing_map.get(num)).get("summary") or "").strip()
        ]
        recent_focus_signatures: List[str] = []
        block_event_cache: Dict[str, List[Dict[str, str]]] = {}

        def _build_block_event_sequence(theme: str, clauses: List[str], total: int) -> List[Dict[str, str]]:
            phase_templates = [
                "承接旧局并确认任务",
                "试探路径并收集反馈",
                "扩大行动并逼出对手",
                "遭遇反制并调整方案",
                "重组资源并稳住阵脚",
                "主动设局并反向推进",
                "公开碰撞并争夺规则",
                "揭露真相并改写优先级",
                "结算代价并引爆新危机",
            ]
            source = clauses or [theme or "阶段目标推进"]
            output_seq: List[Dict[str, str]] = []
            for seq_idx in range(max(1, total)):
                ratio = (seq_idx + 1) / max(1, total)
                phase_idx = min(len(phase_templates) - 1, int(ratio * len(phase_templates)))
                clause = _trim_text(source[seq_idx % len(source)], 60) or (theme or "主线推进")
                mission = mission_verbs[(seq_idx * 2 + len(clause)) % len(mission_verbs)]
                step = strategy_steps[(seq_idx + len(theme or "")) % len(strategy_steps)]
                focus = f"{clause}（第{seq_idx + 1}步：{mission}->{_trim_text(step, 12)}）"
                output_seq.append({
                    "phase": phase_templates[phase_idx],
                    "focus": focus,
                    "action": mission,
                    "step": step,
                    "text": f"{phase_templates[phase_idx]}：{mission}{clause}，目标{step}",
                })
            return output_seq

        if self.progress_callback:
            self.progress_callback({
                "node_id": "outline_loop_chapter_batch",
                "status": "running",
                "reason": f"正在生成第 {volume_number} 卷细纲（章节 {target_numbers[0]}-{target_numbers[-1]}）...",
            })

        for idx, chapter_no in enumerate(target_numbers):
            plan_item = _pick_first_object(plan_map.get(chapter_no))
            block_id = str(plan_item.get("block_id") or "").strip()
            allocation_item = _pick_first_object(allocation_by_block.get(block_id))
            if not allocation_item and allocations:
                allocation_item = _pick_allocation_by_chapter(chapter_no) or _pick_first_object(allocations[min(idx, len(allocations) - 1)])

            block_numbers = block_progress_map.get(block_id, [])
            if chapter_no in block_numbers:
                block_index = block_numbers.index(chapter_no) + 1
                block_total = len(block_numbers)
            else:
                block_index = idx + 1
                block_total = max(1, len(target_numbers))
            phase_name, phase_hint = _pick_phase_name(block_index, block_total)

            block_theme = _trim_text(
                allocation_item.get("theme") or plan_item.get("title") or plan_item.get("core_event") or volume_outline.get("theme"),
                160,
            ) or "阶段剧情推进"
            raw_core_event = _trim_text(plan_item.get("core_event"), 220)
            if not raw_core_event or _is_generic_chapter_text(raw_core_event):
                raw_core_event = _trim_text(allocation_item.get("core_event"), 220)
            block_core_event = _trim_text(
                raw_core_event or block_theme,
                220,
            ) or "推进主线目标"
            block_detail = _trim_text(
                allocation_item.get("detail") or plan_item.get("summary"),
                700,
            ) or f"围绕“{block_theme}”推进并形成明确代价。"
            detail_clauses = _split_story_clauses(block_detail)
            if not detail_clauses:
                detail_clauses = [block_core_event, _trim_text(allocation_item.get("hook_in"), 220), _trim_text(allocation_item.get("hook_out"), 220)]
            detail_clauses = [item for item in detail_clauses if item]
            if not detail_clauses:
                detail_clauses = [block_theme]

            block_cache_key = block_id or str(allocation_item.get("block_id") or f"v{volume_number}-dynamic")
            if block_cache_key not in block_event_cache:
                block_event_cache[block_cache_key] = _build_block_event_sequence(block_theme, detail_clauses, block_total)
            block_events = block_event_cache.get(block_cache_key) or []
            if len(block_events) < block_total:
                block_events = _build_block_event_sequence(block_theme, detail_clauses, block_total)
                block_event_cache[block_cache_key] = block_events
            chapter_event_obj = _pick_first_object(block_events[min(max(1, block_index) - 1, len(block_events) - 1)] if block_events else {})
            next_event_obj = _pick_first_object(block_events[min(block_index, len(block_events) - 1)] if block_events else {})
            chapter_event = _trim_text(chapter_event_obj.get("text"), 160) or block_core_event
            chapter_event_phase = _trim_text(chapter_event_obj.get("phase"), 24) or phase_name
            chapter_event_focus = _trim_text(chapter_event_obj.get("focus"), 80) or (focus_a or block_core_event)
            chapter_event_action = _trim_text(chapter_event_obj.get("action"), 20) or "推进"
            chapter_event_step = _trim_text(chapter_event_obj.get("step"), 60) or step_name
            next_event_hint = _trim_text(next_event_obj.get("text"), 150)
            next_event_focus = _trim_text(next_event_obj.get("focus"), 80)

            # 章节细纲创建阶段统一重算标题，避免沿用历史 chapter_plans 中的模板化标题。
            title_raw = ""
            title_focus_source = str(chapter_event_focus or detail_clauses[(block_index - 1) % len(detail_clauses)] or "").strip()
            title_focus = _trim_text(title_focus_source or detail_clauses[(block_index - 1) % len(detail_clauses)], 12)
            title = title_raw or f"第{chapter_no}章：{title_focus or _trim_text(block_theme, 16)}"

            lead = protagonist
            support = character_names[(chapter_no + 1) % len(character_names)]
            rival = character_names[(chapter_no + 2) % len(character_names)]
            if support == lead:
                support = character_names[(chapter_no + 3) % len(character_names)] if len(character_names) > 1 else "关键盟友"
            if rival in (lead, support):
                rival = "对立势力代表"
            scene_name = world_labels[(chapter_no - 1) % len(world_labels)]
            secondary_scene = world_labels[chapter_no % len(world_labels)]
            step_name = strategy_steps[(chapter_no + block_index - 2) % len(strategy_steps)]
            next_step_name = strategy_steps[(chapter_no + block_index - 1) % len(strategy_steps)]
            focus_a = _trim_text(detail_clauses[(block_index - 1) % len(detail_clauses)], 160)
            focus_b = _trim_text(detail_clauses[block_index % len(detail_clauses)], 160)
            focus_c = _trim_text(detail_clauses[(block_index + 1) % len(detail_clauses)], 160)
            transition = transition_verbs[(chapter_no + len(block_theme)) % len(transition_verbs)]
            time_slot = time_slots[(chapter_no - 1) % len(time_slots)]

            next_plan = _pick_first_object(plan_map.get(chapter_no + 1))
            next_hint = next_event_hint or _trim_text(
                next_plan.get("core_event") or next_plan.get("summary") or _pick_first_object(_pick_allocation_by_chapter(chapter_no + 1)).get("hook_in"),
                220,
            ) or f"剧情将转入「{next_step_name}」，并围绕“{focus_c or block_core_event}”爆发更高强度冲突"
            hook_start = _trim_text(previous_hook, 220) or "承接上一章危机"
            hook_start_clean = re.sub(r"[。！!？?]+$", "", hook_start)

            def _compose_chapter(seed_shift: int) -> Dict[str, Any]:
                function_index = (chapter_no + block_index + seed_shift) % len(chapter_function_cycle)
                function_name, function_hint = chapter_function_cycle[function_index]
                mission = mission_verbs[(chapter_no + block_index + seed_shift) % len(mission_verbs)]
                pressure = pressure_signals[(chapter_no + function_index + seed_shift) % len(pressure_signals)]
                conflict_type, conflict_desc = conflict_catalog[(chapter_no + block_index + function_index + seed_shift) % len(conflict_catalog)]
                result_mode = (chapter_no + block_index + function_index + seed_shift) % 6
                hook_mode = (chapter_no + function_index + seed_shift) % 8
                focus_runtime = _trim_text(
                    detail_clauses[(block_index - 1 + seed_shift) % len(detail_clauses)] if detail_clauses else chapter_event_focus,
                    80,
                ) or chapter_event_focus
                if seed_shift > 0:
                    focus_runtime = _trim_text(f"{focus_runtime}（支线{(seed_shift % 3) + 1}）", 90)
                dynamic_focus = _trim_text(
                    detail_clauses[(block_index + seed_shift) % len(detail_clauses)] if detail_clauses else block_core_event,
                    150,
                ) or chapter_event or (focus_a or block_core_event)

                goal = (
                    f"{lead}本章要完成「{function_name}」：在{scene_name}围绕“{focus_a}”执行{mission}，"
                    f"核心推进为“{chapter_event_phase} / {chapter_event_action}{focus_runtime}”，并把“{dynamic_focus}”推进为可落地成果，同时让{support}交付可验证支援。"
                )
                conflict = (
                    f"[{conflict_type}] {conflict_desc}；{rival}借“{focus_b or block_core_event}”封堵路径，"
                    f"{transition}{lead}在“保守稳态/冒险突破”之间立刻选择，同时承受{pressure}。"
                )
                main_actions = (
                    f"{phase_hint}，本章功能为“{function_name}”。{lead}先在{scene_name}完成{mission}验证，再转入{secondary_scene}推进“{focus_b or block_core_event}”；"
                    f"{support}提供资源或情报，{rival}同步制造反制，行动链条以“{focus_runtime}”为主轴，从“{focus_a}”推进到“{focus_c or block_core_event}”。"
                )
                turning_modes = [
                    f"{support}递交的情报与既有判断冲突，{lead}若继续原方案会让{rival}提前收网，只能当场改写优先级。",
                    f"{lead}在{secondary_scene}发现关键线索被人为篡改，原先锁定目标变成诱饵，团队内部判断出现分裂。",
                    f"{rival}故意放出可疑让步，{lead}识破后选择将计就计，但必须牺牲短期收益换取长线布局。",
                    f"{support}的支援触发连带风险，{lead}必须决定是保住盟友还是保住行动窗口。",
                ]
                turning_point = turning_modes[(chapter_no + block_index + seed_shift) % len(turning_modes)]
                result_modes = [
                    f"{lead}拿到阶段成果，但核心资源被迫透支，下一章必须补足供应链否则主线停摆。",
                    f"{lead}保住主目标却失去次级收益，{support}与团队信任受损，后续必须修复协作关系。",
                    f"{lead}局部失败并被{rival}抢走先手，但同步获得关键证据，可作为反制支点。",
                    f"{lead}表面取胜却暴露真实底牌，敌方可据此升级围剿，风险等级立即上调。",
                    f"{lead}完成任务却触发规则惩罚，短期节奏被迫放缓，必须换轨推进。",
                    f"{lead}将代价转移为伏笔收益，但隐藏问题尚未爆发，后续章节必须回收。",
                ]
                result_and_cost = result_modes[result_mode]
                emotion_point = f"{lead}在“压力上升-决策压缩-代价兑现”链路中完成一次硬选择，读者情绪从紧张转入期待。"

                hook_variants = [
                    f"{support}带回的证据指向“{next_event_focus or next_hint}”，但只剩一个行动窗口，下一章必须马上取舍。",
                    f"{rival}在{secondary_scene}公开抛出“{next_event_focus or next_hint}”诱饵，{lead}若误判将直接失去主动权。",
                    f"{lead}刚完成本章目标，却在{scene_name}发现“{next_event_focus or next_hint}”早已被人提前布陷。",
                    f"卷内暗线提前引爆：{next_event_focus or next_hint}，本章代价将在下一章集中结算。",
                    f"{support}突然失联且最后线索停在“{next_event_focus or next_hint}”，救援与主线推进发生硬冲突。",
                    f"{rival}放出倒计时条件，若下一章无法处理“{next_event_focus or next_hint}”，主角阵营将被迫分裂。",
                    f"{lead}发现关键情报只是一半真相，另一半正指向“{next_event_focus or next_hint}”，信息差在下一章爆发。",
                    f"{secondary_scene}出现不可逆异常，所有线索汇聚到“{next_event_focus or next_hint}”，剧情被强制切入下一阶段。",
                ]
                hook_end = _trim_text(hook_variants[hook_mode], 220)

                opening = (
                    f"{hook_start_clean}。{time_slot}时分，{lead}在{scene_name}接到“{chapter_event_phase}”任务，"
                    f"焦点是“{focus_runtime}”，这是本剧情块第{block_index}/{block_total}步，必须先完成{chapter_event_action}才能稳住主线。"
                )
                middle = (
                    f"{lead}与{support}围绕“{focus_a}”展开{mission}，行动推进到{secondary_scene}时遭遇{conflict_type}；"
                    f"{rival}借“{focus_b or block_core_event}”持续加压，主角被迫在对抗中动态改写方案，并围绕“{focus_runtime}”重排行动顺序。"
                )
                ending = f"{lead}围绕“{focus_runtime}”完成关键处理并拿到阶段结果，但{result_and_cost}"

                chapter_title = title_raw or f"第{chapter_no}章：{_trim_text(function_name + '·' + (title_focus or _trim_text(block_theme, 14)), 28)}"
                chapter_item_local = {
                    "chapter_number": chapter_no,
                    "volume_number": volume_number,
                    "title": chapter_title,
                    "scene": scene_name,
                    "characters": [
                        {"name": lead, "role": "主导者", "description": f"承担“{function_name}”主决策"},
                        {"name": support, "role": "支援者", "description": "提供信息/资源并改变行动结果"},
                        {"name": rival, "role": "阻碍者", "description": "制造高压阻碍与反制动作"},
                    ],
                    "goal": _trim_text(goal, 240),
                    "main_actions": _trim_text(main_actions, 320),
                    "conflict": _trim_text(conflict, 260),
                    "turning_point": _trim_text(turning_point, 260),
                    "result_and_cost": _trim_text(result_and_cost, 280),
                    "emotion_point": _trim_text(emotion_point, 220),
                    "hook_start": hook_start,
                    "hook_end": hook_end,
                    "opening": _trim_text(opening, 260),
                    "middle": _trim_text(middle, 320),
                    "ending": _trim_text(ending, 260),
                    "core_event": block_core_event,
                    "block_id": block_id or allocation_item.get("block_id"),
                    "block_theme": block_theme,
                    "block_tone": _trim_text(allocation_item.get("tone"), 40) or "推进",
                }
                chapter_item_local["chapter_goals"] = [
                    f"剧情推进：在“{function_name}”功能下完成{mission}，让“{focus_a}”产生可验证后果。",
                    f"人物推进：{lead}在{pressure}下做出明确选择，并承受可追踪代价。",
                    f"结构推进：埋设与“{block_core_event}”相关伏笔并通过章尾钩子连接下一章。",
                ]
                chapter_item_local["beats"] = [
                    {"beat_number": 1, "type": "Opening", "content": chapter_item_local["opening"], "mood": "承压", "tone": "承接", "word_budget": 330},
                    {"beat_number": 2, "type": "Objective", "content": chapter_item_local["goal"], "mood": "主动", "tone": "立标", "word_budget": 430},
                    {"beat_number": 3, "type": "Conflict", "content": chapter_item_local["middle"], "mood": "对抗", "tone": "加压", "word_budget": 560},
                    {"beat_number": 4, "type": "Choice", "content": chapter_item_local["turning_point"], "mood": "抉择", "tone": "反转", "word_budget": 420},
                    {"beat_number": 5, "type": "Outcome", "content": chapter_item_local["ending"], "mood": "代价", "tone": "收束", "word_budget": 470},
                    {"beat_number": 6, "type": "Hook", "content": chapter_item_local["hook_end"], "mood": "悬念", "tone": "引爆", "word_budget": 290},
                ]
                chapter_item_local["foreshadow_actions"] = {
                    "hook_start": chapter_item_local["hook_start"],
                    "hook_end": chapter_item_local["hook_end"],
                    "cliffhanger": chapter_item_local["hook_end"],
                    "plant": [f"埋设与“{_trim_text(block_core_event, 100)}”相关的异常细节：{dynamic_focus}"],
                    "payoff": [f"在后续章节回收“{_trim_text(block_theme, 80)}”并触发升级冲突"],
                    "world_seed": [f"{scene_name}中的秩序漏洞将在后续放大为系统性风险"],
                    "volume_number": volume_number,
                    "block_id": chapter_item_local["block_id"],
                }
                chapter_item_local["involved_characters"] = [lead, support, rival]
                chapter_item_local["scenes"] = [
                    {
                        "name": scene_name,
                        "location": scene_name,
                        "time": time_slot,
                        "purpose": f"{function_name}开场与目标建立",
                        "description": _trim_text(focus_a or block_detail, 180),
                    },
                    {
                        "name": secondary_scene,
                        "location": secondary_scene,
                        "time": time_slots[(chapter_no + 1) % len(time_slots)],
                        "purpose": "冲突升级与代价兑现",
                        "description": _trim_text(focus_b or block_detail, 180),
                    },
                ]
                chapter_item_local["word_budget"] = 2300 + ((chapter_no + block_index + function_index) % 5) * 120
                chapter_item_local["summary"] = _build_chapter_summary(chapter_item_local)
                chapter_item_local["_focus_signature"] = re.sub(r"（第\d+步：[^）]+）", "", focus_runtime).strip()
                return chapter_item_local

            chapter_item = _compose_chapter(0)
            attempt = 1
            while (
                recent_summaries
                and max(_text_similarity(chapter_item["summary"], item) for item in recent_summaries[-8:]) >= 0.66
                and attempt <= 5
            ):
                chapter_item = _compose_chapter(attempt * 2)
                attempt += 1
            while (
                recent_focus_signatures
                and str(chapter_item.get("_focus_signature") or "").strip()
                and str(chapter_item.get("_focus_signature") or "").strip() in recent_focus_signatures[-6:]
                and attempt <= 6
            ):
                chapter_item = _compose_chapter(attempt * 2 + 1)
                attempt += 1

            focus_signature = str(chapter_item.pop("_focus_signature", "") or "").strip()
            output.append(chapter_item)
            previous_hook = chapter_item["hook_end"]
            recent_summaries.append(chapter_item["summary"])
            if focus_signature:
                recent_focus_signatures.append(focus_signature)

            await self._upsert_chapter_outline(chapter_no, chapter_item)
            if self.progress_callback:
                self.progress_callback({
                    "node_id": "outline_chapter_incremental_update",
                    "status": "success",
                    "chapter_number": chapter_no,
                    "chapter_outline": chapter_item,
                })

        self.global_generated_chapter_count += len(output)
        return output


    async def _persist_volume_chapter_plans(
        self,
        volume: VolumeOutline,
        chapter_items: List[Dict[str, Any]],
    ) -> VolumeOutline:
        merged_map: Dict[int, Dict[str, Any]] = {}
        for item in _pick_first_array(volume.chapter_plans):
            if not isinstance(item, dict):
                continue
            chapter_no = _normalize_positive_int(item.get("chapter_number"), 0)
            if chapter_no <= 0:
                continue
            merged_map[chapter_no] = {
                "chapter_number": chapter_no,
                "title": item.get("title"),
                "core_event": item.get("core_event"),
                "summary": item.get("summary"),
                "hook_end": item.get("hook_end"),
                "block_id": item.get("block_id"),
            }

        for item in chapter_items:
            chapter_no = _normalize_positive_int(item.get("chapter_number"), 0)
            if chapter_no <= 0:
                continue
            merged_map[chapter_no] = {
                "chapter_number": chapter_no,
                "title": item.get("title"),
                "core_event": item.get("core_event") or item.get("goal"),
                "summary": item.get("summary"),
                "hook_end": item.get("hook_end"),
                "block_id": item.get("block_id"),
            }
        chapter_plans = [merged_map[key] for key in sorted(merged_map.keys())]
        volume.chapter_plans = chapter_plans
        self.db.commit()
        self.db.refresh(volume)
        return volume

    async def _build_create_branch(self, outline_context: Dict[str, Any]) -> Dict[str, Any]:
        for node_id in [
            "outline_full_load",
            "outline_modify_intent",
            "outline_master_modify",
            "outline_global_impact",
            "outline_volume_batch_update",
            "outline_volume_modify",
            "outline_volume_impact",
            "outline_volume_cross_gate",
            "outline_adjacent_sync",
            "outline_volume_write",
            "outline_chapter_direct_modify",
            "outline_neighbor_check",
            "outline_chapter_write",
            "outline_clarify",
            "outline_affected_locator",
            "outline_affected_gate",
            "outline_cascade_update",
            "outline_cascade_check",
            "outline_opt_finalize",
        ]:
            self._record_skipped(node_id, "当前进入新建大纲分支")

        info_pack_input = {"novel_id": self.novel_id}
        self._record_running("outline_info_pack", info_pack_input)
        novel_payload = self._serialize_novel(self.novel)
        world_payload = self._serialize_world_context()
        character_payload = self._serialize_characters()
        info_pack_output = {
            "outline_design_context": {
                "novel": novel_payload,
                "world": world_payload,
                "characters": character_payload,
            }
        }
        self._record_success("outline_info_pack", info_pack_input, info_pack_output)

        master_input = {"outline_design_context": info_pack_output["outline_design_context"], "query": self.query}
        self._record_running("outline_master_designer", master_input)
        existing_master = _pick_first_object(outline_context.get("master_outline"))
        if not existing_master:
            master_payload = await self._design_master_outline(info_pack_output["outline_design_context"])
            master = await self._upsert_master_outline(master_payload)
            master_output = {"master_outline": self._serialize_master(master), "mode": "upsert"}
        else:
            master_output = {"master_outline": existing_master, "mode": "reuse"}
        self._record_success(
            "outline_master_designer",
            master_input,
            master_output,
        )

        if self.route_level == "master":
            for node_id in [
                "outline_volume_designer",
                "outline_loop_source",
                "outline_loop",
            ]:
                self._record_skipped(node_id, "仅生成总纲")
            self._ensure_all_nodes_recorded()
            return {
                "mode": "create",
                "route_level": "master",
                "outline_result": {
                    "master_outline": master_output["master_outline"],
                }
            }

        existing_volumes = _pick_first_array(outline_context.get("volume_outlines"))
        if not existing_volumes or getattr(self, "route_level", None) == "volume":
            volume_input = {"master_outline": master_output["master_outline"], "query": self.query}
            self._record_running("outline_volume_designer", volume_input)
            volume_design_result = await self._design_volume_outlines(
                master_output["master_outline"] or {},
                info_pack_output["outline_design_context"],
            )
            volume_payloads = _pick_first_array(volume_design_result.get("volume_list"))
            persisted_volumes: List[Dict[str, Any]] = []
            for payload in volume_payloads[:self.max_loop]:
                volume_number = _normalize_positive_int(
                    payload.get("volume_number") or payload.get("volume_index"),
                    len(persisted_volumes) + 1,
                )
                volume = await self._upsert_volume_outline(volume_number, payload)
                persisted_volumes.append(self._serialize_volume(volume))
            persisted_volumes.sort(key=lambda item: _normalize_positive_int(item.get("volume_number"), 0))
            inter_volume_connections = _pick_first_array(volume_design_result.get("inter_volume_connections"))
            global_foreshadowing_map = _pick_first_array(volume_design_result.get("global_foreshadowing_map"))
            novel_outline = self.novel.outline if isinstance(self.novel.outline, dict) else {}
            novel_outline["outline_inter_volume_connections"] = inter_volume_connections
            novel_outline["outline_global_foreshadowing_map"] = global_foreshadowing_map
            self.novel.outline = novel_outline
            self.db.commit()
            self.db.refresh(self.novel)
            volume_output = {
                "volume_outlines": persisted_volumes,
                "inter_volume_connections": inter_volume_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
                "mode": "upsert",
            }
            self._record_success("outline_volume_designer", volume_input, volume_output)
        else:
            persisted_volumes = existing_volumes
            inter_volume_connections = []
            global_foreshadowing_map = []
            volume_output = {
                "volume_outlines": persisted_volumes,
                "inter_volume_connections": inter_volume_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
                "mode": "reuse",
            }
            self._record_skipped("outline_volume_designer", "分卷已存在，跳过生成")

        if self.route_level == "volume":
            for node_id in [
                "outline_chapter_ready_check",
                "outline_chapter_info_pack",
                "outline_loop_source",
                "outline_loop",
            ]:
                self._record_skipped(node_id, "仅生成分卷大纲")
            self._ensure_all_nodes_recorded()
            return {
                "mode": "create",
                "route_level": "volume",
                "outline_result": {
                    "master_outline": master_output["master_outline"],
                    "volume_outlines": persisted_volumes,
                }
            }

        existing_chapters = _pick_first_array(outline_context.get("chapter_outlines"))

        if self.route_level == "chapter":
            sorted_volumes = sorted(
                _pick_first_array(persisted_volumes),
                key=lambda item: _normalize_positive_int(_pick_first_object(item).get("volume_number"), 0),
            )
            chapter_outline_numbers_by_volume: Dict[int, set] = {}
            for chapter_item in existing_chapters:
                chapter_obj = _pick_first_object(chapter_item)
                volume_no = _normalize_positive_int(chapter_obj.get("volume_number"), 0)
                chapter_no = _normalize_positive_int(chapter_obj.get("chapter_number"), 0)
                if volume_no <= 0 or chapter_no <= 0:
                    continue
                chapter_outline_numbers_by_volume.setdefault(volume_no, set()).add(chapter_no)
            requested_volume = _extract_target_volume_from_query(self.query) or 0
            target_volume = None
            selection_reason = ""

            if requested_volume > 0:
                target_volume = next(
                    (
                        _pick_first_object(item)
                        for item in sorted_volumes
                        if _normalize_positive_int(_pick_first_object(item).get("volume_number"), 0) == requested_volume
                    ),
                    None,
                )
                if target_volume:
                    selection_reason = "user_specified"
            else:
                for item in sorted_volumes:
                    volume_item = _pick_first_object(item)
                    estimated_count = self._estimate_volume_target_chapter_count(volume_item)
                    volume_no = _normalize_positive_int(volume_item.get("volume_number"), 0)
                    existing_outline_count = len(chapter_outline_numbers_by_volume.get(volume_no, set()))
                    if existing_outline_count < estimated_count:
                        target_volume = volume_item
                        selection_reason = "first_incomplete_volume"
                        break
                if not target_volume and sorted_volumes:
                    selection_reason = "all_volumes_completed"

            missing_items: List[str] = []
            next_steps: List[str] = []
            if not _pick_first_object(master_output.get("master_outline")):
                missing_items.append("小说总纲")
                next_steps.append("先创建小说总纲")
            if not sorted_volumes:
                missing_items.append("分卷大纲")
                next_steps.append("先创建分卷大纲")
            if requested_volume > 0 and not target_volume:
                missing_items.append(f"第{requested_volume}卷分卷大纲")
                next_steps.append(f"先创建或补齐第{requested_volume}卷分卷大纲")
            if selection_reason == "all_volumes_completed":
                next_steps.append("可指定某卷继续增补，或先调整分卷预计章节数")

            chapter_ready_input = {
                "novel_id": self.novel_id,
                "query": self.query,
                "requested_volume": requested_volume if requested_volume > 0 else None,
                "volume_count": len(sorted_volumes),
            }
            self._record_running("outline_chapter_ready_check", chapter_ready_input)
            chapter_ready_output = {
                "is_ready": len(missing_items) == 0 and bool(target_volume) and selection_reason != "all_volumes_completed",
                "missing_items": missing_items,
                "next_steps": next_steps,
                "selected_volume_number": _normalize_positive_int(_pick_first_object(target_volume).get("volume_number"), 0) if target_volume else None,
                "selection_reason": selection_reason or None,
                "matched_branch": "if" if len(missing_items) == 0 and bool(target_volume) and selection_reason != "all_volumes_completed" else "else",
            }
            self._record_success(
                "outline_chapter_ready_check",
                chapter_ready_input,
                chapter_ready_output,
                matched_branch=chapter_ready_output["matched_branch"],
            )

            if not chapter_ready_output["is_ready"]:
                self._record_skipped("outline_chapter_info_pack", "章节细纲前置依赖未满足")
                self._record_skipped("outline_loop_source", "章节细纲前置依赖未满足")
                self._record_skipped("outline_loop", "章节细纲前置依赖未满足")
                blocking_message = (
                    f"当前无法创建章节细纲：未找到第{requested_volume}卷分卷大纲。"
                    if requested_volume > 0 and not target_volume
                    else ("当前无法创建章节细纲：所有分卷已达到预计章节数，请先调整分卷规模后继续。"
                          if selection_reason == "all_volumes_completed"
                          else "当前无法创建章节细纲：请先补齐总纲与分卷大纲。")
                )
                return {
                    "mode": "blocked",
                    "status": "blocked",
                    "branch": "create_chapter",
                    "route_level": "chapter",
                    "blocking_message": blocking_message,
                    "outline_result": {
                        "master_outline": master_output["master_outline"],
                        "volume_outlines": persisted_volumes,
                        "missing_items": missing_items,
                        "next_steps": next_steps,
                    },
                    "outline_loop": None,
                    "clarify_message": "",
                }

            target_volume = _pick_first_object(target_volume)
            target_volume_number = _normalize_positive_int(target_volume.get("volume_number"), 1)
            estimated_total = self._estimate_volume_target_chapter_count(target_volume)

            chapter_plan_map = {
                _normalize_positive_int(_pick_first_object(item).get("chapter_number"), 0): _pick_first_object(item)
                for item in _pick_first_array(target_volume.get("chapter_plans"))
                if _normalize_positive_int(_pick_first_object(item).get("chapter_number"), 0) > 0
            }
            planned_numbers = sorted(list(chapter_plan_map.keys()))
            if not planned_numbers:
                planned_numbers = list(range(1, estimated_total + 1))
                chapter_plan_map = {num: {"chapter_number": num} for num in planned_numbers}
            estimated_total = max(estimated_total, len(planned_numbers))

            target_chapter_map = {
                _normalize_positive_int(_pick_first_object(item).get("chapter_number"), 0): _pick_first_object(item)
                for item in existing_chapters
                if _normalize_positive_int(_pick_first_object(item).get("volume_number"), 0) == target_volume_number
                and _normalize_positive_int(_pick_first_object(item).get("chapter_number"), 0) > 0
            }

            def _chapter_tail_text(chapter_item: Dict[str, Any]) -> str:
                chapter_obj = _pick_first_object(chapter_item)
                hooks = _pick_first_object(chapter_obj.get("foreshadow_actions"))
                return (
                    _trim_text(hooks.get("hook_end"), 220)
                    or _trim_text(chapter_obj.get("summary"), 220)
                    or ""
                )

            def _compute_incomplete_numbers(chapter_map: Dict[int, Dict[str, Any]]) -> List[int]:
                result: List[int] = []
                previous_summary = ""
                for chapter_no in planned_numbers:
                    chapter_obj = _pick_first_object(chapter_map.get(chapter_no))
                    summary = str(chapter_obj.get("summary") or "").strip()
                    too_similar_to_prev = bool(previous_summary and summary and _text_similarity(summary, previous_summary) >= 0.86)
                    if (not chapter_obj) or _is_chapter_outline_low_quality(chapter_obj) or too_similar_to_prev:
                        result.append(chapter_no)
                    if summary:
                        previous_summary = summary
                return result

            incomplete_numbers = _compute_incomplete_numbers(target_chapter_map)
            existing_count = len(planned_numbers) - len(incomplete_numbers)
            remaining_count = len(incomplete_numbers)
            next_chapter_no = incomplete_numbers[0] if incomplete_numbers else (planned_numbers[-1] + 1 if planned_numbers else 1)

            prev_tail_summary = ""
            if planned_numbers:
                for chapter_no in reversed(planned_numbers):
                    chapter_obj = _pick_first_object(target_chapter_map.get(chapter_no))
                    if chapter_obj:
                        prev_tail_summary = _chapter_tail_text(chapter_obj)
                        if prev_tail_summary:
                            break
            if not prev_tail_summary and target_volume_number > 1:
                chapter_items_in_prev = sorted(
                    [
                        _pick_first_object(item)
                        for item in existing_chapters
                        if _normalize_positive_int(_pick_first_object(item).get("volume_number"), 0) == target_volume_number - 1
                    ],
                    key=lambda item: _normalize_positive_int(item.get("chapter_number"), 0),
                )
                if chapter_items_in_prev:
                    prev_tail_summary = _chapter_tail_text(chapter_items_in_prev[-1])
            if not prev_tail_summary and planned_numbers:
                last_plan = _pick_first_object(chapter_plan_map.get(planned_numbers[-1]))
                prev_tail_summary = _trim_text(last_plan.get("hook_end"), 220) or _trim_text(last_plan.get("summary"), 220)

            resource_context = await self._ensure_chapter_resource_context(
                volume_number=target_volume_number,
                volume_outline=target_volume,
            )

            chapter_info_pack_input = {
                "target_volume_number": target_volume_number,
                "estimated_total": estimated_total,
                "existing_count": existing_count,
            }
            self._record_running("outline_chapter_info_pack", chapter_info_pack_input)
            chapter_info_pack_output = {
                "target_volume_number": target_volume_number,
                "target_volume_title": target_volume.get("title"),
                "estimated_total_chapters": estimated_total,
                "existing_chapter_count": existing_count,
                "remaining_chapter_count": remaining_count,
                "chapters_per_batch": 6,
                "next_chapter_no": next_chapter_no,
                "incomplete_preview": incomplete_numbers[:12],
                "prev_tail_summary": prev_tail_summary,
                "resource_context": {
                    "world_entry_count": resource_context.get("world_entry_count"),
                    "character_count": resource_context.get("character_count"),
                    "created_world_entries": resource_context.get("created_world_entries"),
                    "created_characters": resource_context.get("created_characters"),
                },
            }
            self._record_success("outline_chapter_info_pack", chapter_info_pack_input, chapter_info_pack_output)

            if remaining_count <= 0:
                self._record_skipped("outline_loop_source", "目标分卷章节细纲已完成")
                self._record_skipped("outline_loop", "目标分卷章节细纲已完成")
                return {
                    "mode": "blocked",
                    "status": "blocked",
                    "branch": "create_chapter",
                    "route_level": "chapter",
                    "blocking_message": f"第{target_volume_number}卷章节细纲已达到预计章节数，无需新增。",
                    "outline_result": {
                        "master_outline": master_output["master_outline"],
                        "volume_outlines": persisted_volumes,
                        "target_volume_number": target_volume_number,
                    },
                    "outline_loop": None,
                    "clarify_message": "",
                }

            target_volume_index = next(
                (
                    index for index, item in enumerate(sorted_volumes)
                    if _normalize_positive_int(_pick_first_object(item).get("volume_number"), 0) == target_volume_number
                ),
                0,
            )
            loop_input = [{
                "volume_index": target_volume_index,
                "volume_number": target_volume_number,
                "volume_outline": target_volume,
            }]
            loop_source_input = {"volume_outlines": persisted_volumes, "target_volume_number": target_volume_number}
            self._record_running("outline_loop_source", loop_source_input)
            loop_source_output = {
                "loop_input": loop_input,
                "requested_volume_count": 1,
                "effective_volume_count": 1,
                "truncated": False,
                "inter_volume_connections": inter_volume_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
            }
            self._record_success("outline_loop_source", loop_source_input, loop_source_output)

            loop_node_input = {
                "input": loop_input,
                "context": {
                    "novel_id": self.novel_id,
                    "target_volume_number": target_volume_number,
                    "effective_volume_count": 1,
                },
            }
            self._record_running("outline_loop", loop_node_input)

            loop_body_steps: List[Dict[str, Any]] = []
            volume_context = {
                "current_volume_outline": target_volume,
                "prev_volume_tail_summary": prev_tail_summary,
                "volume_index": target_volume_index,
            }
            loop_body_steps.append({"node": "outline_loop_volume_ctx_load", "status": "success", "result": volume_context})

            blocks = await self._plan_volume_blocks(volume_context)
            loop_body_steps.append({"node": "outline_loop_block_planner", "status": "success", "result": {"blocks": blocks}})
            allocation = _allocate_chapters(blocks, _normalize_positive_int(target_volume.get("word_budget"), 30000))
            loop_body_steps.append({"node": "outline_loop_chapter_allocator", "status": "success", "result": allocation})
            volume_opening_hook = _trim_text(_pick_first_object(_pick_first_array(blocks)[0] if _pick_first_array(blocks) else {}).get("hook_in"), 220)
            if not volume_opening_hook:
                volume_opening_hook = "卷首危机已触发，主角必须立即破局"

            generated_chapters: List[Dict[str, Any]] = []
            continuity = {"issue_count": 0, "issues": [], "is_passed": True}
            batch_round = 0
            max_rounds = min(120, max(1, (remaining_count + 5) // 6 + 2))

            def _find_prev_hook(before_chapter_no: int, fallback_hook: str) -> str:
                for chapter_no in reversed(planned_numbers):
                    if chapter_no >= before_chapter_no:
                        continue
                    chapter_obj = _pick_first_object(target_chapter_map.get(chapter_no))
                    hook = _chapter_tail_text(chapter_obj)
                    if hook:
                        return hook
                return fallback_hook

            while incomplete_numbers and batch_round < max_rounds:
                batch_numbers = incomplete_numbers[:6]
                if planned_numbers and batch_numbers[0] == planned_numbers[0]:
                    batch_prev_hook = volume_opening_hook
                else:
                    batch_prev_hook = _find_prev_hook(batch_numbers[0], prev_tail_summary or "承接上一章危机")
                batch_generated = await self._generate_chapter_batch(
                    volume_number=target_volume_number,
                    volume_outline=target_volume,
                    chapter_allocation=allocation,
                    start_chapter_no=batch_numbers[0],
                    prev_tail_summary=batch_prev_hook,
                    retry_hint=[],
                    max_new_chapters=len(batch_numbers),
                    resource_context=resource_context,
                    target_chapter_numbers=batch_numbers,
                    chapter_plan_map=chapter_plan_map,
                    existing_chapter_map=target_chapter_map,
                )
                if not batch_generated:
                    break

                for chapter_item in batch_generated:
                    chapter_no = _normalize_positive_int(chapter_item.get("chapter_number"), 0)
                    if chapter_no > 0:
                        target_chapter_map[chapter_no] = chapter_item
                generated_chapters.extend(batch_generated)
                prev_tail_summary = _chapter_tail_text(batch_generated[-1]) or prev_tail_summary
                incomplete_numbers = _compute_incomplete_numbers(target_chapter_map)

                batch_continuity = _review_chapter_continuity(
                    batch_generated,
                    require_volume_tail=len(incomplete_numbers) == 0,
                )
                loop_body_steps.append({
                    "node": "outline_loop_chapter_batch",
                    "status": "success",
                    "round": batch_round + 1,
                    "result": {
                        "generated_count": len(batch_generated),
                        "chapter_numbers": [item.get("chapter_number") for item in batch_generated],
                        "remaining_count": len(incomplete_numbers),
                    },
                })
                loop_body_steps.append({
                    "node": "outline_loop_continuity_checker",
                    "status": "success" if batch_continuity.get("is_passed") else "warning",
                    "round": batch_round + 1,
                    "result": batch_continuity,
                })
                continuity = batch_continuity
                batch_round += 1

            tail_summary = "；".join(
                [str(item.get("summary") or "").strip() for item in generated_chapters[-3:] if str(item.get("summary") or "").strip()]
            )[:200]
            loop_body_steps.append({
                "node": "outline_loop_tail_summary",
                "status": "success",
                "result": {"tail_summary": tail_summary},
            })

            volume_row = self.db.query(VolumeOutline).filter(
                and_(VolumeOutline.novel_id == self.novel_id, VolumeOutline.volume_number == target_volume_number)
            ).first()
            if volume_row and generated_chapters:
                await self._persist_volume_chapter_plans(volume_row, generated_chapters)
                target_volume = self._serialize_volume(volume_row)

            loop_result = {
                "volume_number": target_volume_number,
                "volume_outline": target_volume,
                "chapter_outlines_preview": generated_chapters[-24:],
                "generated_chapter_numbers": [item.get("chapter_number") for item in generated_chapters],
                "tail_summary": tail_summary,
                "continuity": continuity,
                "retry_count": 0,
                "loop_body_steps": loop_body_steps,
            }
            loop_output = {
                "input_count": 1,
                "requested_volume_count": 1,
                "truncated": False,
                "variable": {
                    "loop_type": "use_array",
                    "max_iterations": 1,
                    "processed_count": batch_round,
                },
                "output": [loop_result],
            }
            self._record_success("outline_loop", loop_node_input, loop_output)

            remaining_after = len(incomplete_numbers)
            status = "completed" if remaining_after == 0 else "partial"

            return {
                "mode": "create",
                "status": status,
                "branch": "create_chapter",
                "route_level": "chapter",
                "outline_result": {
                    "master_outline": master_output["master_outline"],
                    "volume_outlines": persisted_volumes,
                    "target_volume_number": target_volume_number,
                    "estimated_total_chapters": estimated_total,
                    "existing_chapter_count": existing_count,
                    "generated_chapter_count": len(generated_chapters),
                    "remaining_chapter_count": remaining_after,
                    "volume_chapter_outlines": [loop_result],
                    "inter_volume_connections": inter_volume_connections,
                    "global_foreshadowing_map": global_foreshadowing_map,
                },
                "outline_loop": loop_output,
                "clarify_message": "",
            }

        self._record_skipped("outline_chapter_ready_check", "当前为整书创建流程，章节前置校验节点不单独执行")
        self._record_skipped("outline_chapter_info_pack", "当前为整书创建流程，章节信息整合节点不单独执行")

        loop_source_input = {"volume_outlines": persisted_volumes}
        self._record_running("outline_loop_source", loop_source_input)
        loop_input = []
        for index, volume in enumerate(persisted_volumes[:self.max_loop]):
            loop_input.append({
                "volume_index": index,
                "volume_number": _normalize_positive_int(volume.get("volume_number"), index + 1),
                "volume_outline": volume,
            })

        loop_source_output = {
            "loop_input": loop_input,
            "requested_volume_count": len(persisted_volumes),
            "effective_volume_count": len(loop_input),
            "truncated": len(persisted_volumes) > len(loop_input),
            "inter_volume_connections": inter_volume_connections,
            "global_foreshadowing_map": global_foreshadowing_map,
        }
        self._record_success(
            "outline_loop_source",
            loop_source_input,
            loop_source_output,
        )

        max_existing_chapter = 0
        for item in existing_chapters:
            max_existing_chapter = max(max_existing_chapter, _normalize_positive_int(item.get("chapter_number"), 0))
        next_chapter_no = max_existing_chapter + 1 if max_existing_chapter > 0 else 1
        prev_volume_tail_summary = ""
        loop_results: List[Dict[str, Any]] = []

        loop_node_input = {
            "input": loop_input,
            "context": {
                "novel_id": self.novel_id,
                "requested_volume_count": loop_source_output["requested_volume_count"],
                "effective_volume_count": loop_source_output["effective_volume_count"],
            },
        }
        self._record_running("outline_loop", loop_node_input)

        for index, loop_item in enumerate(loop_input):
            volume_outline = _pick_first_object(loop_item.get("volume_outline"))
            volume_number = _normalize_positive_int(loop_item.get("volume_number"), index + 1)
            loop_body_steps: List[Dict[str, Any]] = []

            volume_context = {
                "current_volume_outline": volume_outline,
                "prev_volume_tail_summary": prev_volume_tail_summary,
                "volume_index": loop_item.get("volume_index", index),
            }
            loop_body_steps.append({"node": "outline_loop_volume_ctx_load", "status": "success", "result": volume_context})

            blocks = await self._plan_volume_blocks(volume_context)
            loop_body_steps.append({"node": "outline_loop_block_planner", "status": "success", "result": {"blocks": blocks}})

            allocation = _allocate_chapters(blocks, _normalize_positive_int(volume_outline.get("word_budget"), 30000))
            loop_body_steps.append({"node": "outline_loop_chapter_allocator", "status": "success", "result": allocation})

            retry_count = 0
            generated_chapters: List[Dict[str, Any]] = []
            continuity = {"issue_count": 0, "issues": [], "is_passed": True}
            retry_hint: List[Dict[str, Any]] = []
            while retry_count <= 2:
                generated_chapters = await self._generate_chapter_batch(
                    volume_number=volume_number,
                    volume_outline=volume_outline,
                    chapter_allocation=allocation,
                    start_chapter_no=next_chapter_no,
                    prev_tail_summary=prev_volume_tail_summary,
                    retry_hint=retry_hint,
                )
                if generated_chapters:
                    next_chapter_no = _normalize_positive_int(generated_chapters[-1].get("chapter_number"), next_chapter_no) + 1

                loop_body_steps.append({
                    "node": "outline_loop_chapter_batch",
                    "status": "success",
                    "round": retry_count + 1,
                    "result": {
                        "generated_count": len(generated_chapters),
                        "chapter_numbers": [item.get("chapter_number") for item in generated_chapters],
                    },
                })

                continuity = _review_chapter_continuity(generated_chapters, require_volume_tail=True)
                loop_body_steps.append({
                    "node": "outline_loop_continuity_checker",
                    "status": "success" if continuity.get("is_passed") else "warning",
                    "round": retry_count + 1,
                    "result": continuity,
                })

                can_retry = bool(not continuity.get("is_passed") and retry_count < 2)
                loop_body_steps.append({
                    "node": "outline_loop_retry_gate",
                    "status": "success",
                    "round": retry_count + 1,
                    "result": {
                        "has_issue": not continuity.get("is_passed"),
                        "retry_count": retry_count,
                        "matched_branch": "if" if continuity.get("is_passed") else ("elseif" if can_retry else "else"),
                    },
                })
                if not can_retry:
                    break
                retry_hint = _pick_first_array(continuity.get("issues"))
                retry_count += 1

            tail_summary = "；".join(
                [str(item.get("summary") or "").strip() for item in generated_chapters[-3:] if str(item.get("summary") or "").strip()]
            )[:200]
            prev_volume_tail_summary = tail_summary
            loop_body_steps.append({
                "node": "outline_loop_tail_summary",
                "status": "success",
                "result": {"tail_summary": tail_summary},
            })

            volume_row = self.db.query(VolumeOutline).filter(
                and_(VolumeOutline.novel_id == self.novel_id, VolumeOutline.volume_number == volume_number)
            ).first()
            if volume_row and generated_chapters:
                await self._persist_volume_chapter_plans(volume_row, generated_chapters)
                volume_outline = self._serialize_volume(volume_row)

            persist_result = {
                "volume_number": volume_number,
                "generated_chapter_count": len(generated_chapters),
                "retry_count": retry_count,
                "has_residual_issues": not continuity.get("is_passed"),
            }
            loop_body_steps.append({"node": "outline_loop_persist", "status": "success", "result": persist_result})

            loop_results.append({
                "volume_number": volume_number,
                "volume_outline": volume_outline,
                "chapter_outlines": generated_chapters,
                "tail_summary": tail_summary,
                "continuity": continuity,
                "retry_count": retry_count,
                "loop_body_steps": loop_body_steps,
            })

        loop_output = {
            "input_count": len(loop_input),
            "requested_volume_count": loop_source_output["requested_volume_count"],
            "truncated": loop_source_output["truncated"],
            "variable": {
                "loop_type": "use_array",
                "max_iterations": self.max_loop,
                "processed_count": len(loop_results),
            },
            "output": loop_results,
        }
        self._record_success(
            "outline_loop",
            loop_node_input,
            loop_output,
        )

        return {
            "mode": "create",
            "route_level": "create",
            "outline_result": {
                "master_outline": master_output["master_outline"],
                "volume_outlines": persisted_volumes,
                "inter_volume_connections": inter_volume_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
                "volume_chapter_outlines": loop_results,
                "requested_volume_count": loop_source_output["requested_volume_count"],
                "effective_volume_count": loop_source_output["effective_volume_count"],
            },
            "outline_loop": loop_output,
            "clarify_message": "",
        }

    async def _parse_modify_intent(self, full_tree: Dict[str, Any]) -> Dict[str, Any]:
        """
        使用统一意图识别格式识别大纲修改请求，支持一次输入多个修改意图。

        输出结构对齐工作流意图识别节点：
        - classification / primary_intent
        - requested_intents
        - execution_plan
        - confidence / reasoning
        - slots
        """
        query_text = str(self.query or "").strip()
        lowered = query_text.lower()

        heuristic_requested = _extract_modify_intents_by_keywords(query_text)
        heuristic_primary = heuristic_requested[-1] if heuristic_requested else "unknown"

        volume_match = re.search(r"第\s*(\d+)\s*卷", query_text)
        heuristic_target_volume = _normalize_positive_int(volume_match.group(1), 0) if volume_match else 0
        heuristic_target_chapters: List[int] = []
        for item in re.findall(r"第\s*(\d+)\s*章", query_text):
            value = _normalize_positive_int(item, 0)
            if value > 0:
                heuristic_target_chapters.append(value)
        heuristic_target_chapters = sorted(list(set(heuristic_target_chapters)))

        llm_prompt = """
你是“小说工作流-意图识别01（大纲修改版）”。
任务：识别大纲修改请求中的主意图与多意图列表，输出结构化结果用于路由。

可选意图：
- master：总纲修改
- volume：分卷大纲修改
- chapter：细纲修改
- unknown：意图不明

组合执行顺序（用于多意图分发）：
master -> volume -> chapter

规则：
1) 当用户只是在描述大纲层级（如“总纲、分卷、章节细纲”）但没有正文写作动作，仍属于大纲修改域内。
2) 若一句话包含多个修改动作，requested_intents 必须输出多个意图，execution_plan 按组合执行顺序排序（不补齐未提及层级）。
3) 若信息不足无法定位层级，输出 unknown 并说明原因。

严格输出 JSON：
{
  "classification":"master|volume|chapter|unknown",
  "primary_intent":"master|volume|chapter|unknown",
  "requested_intents":["master|volume|chapter"],
  "execution_plan":["master|volume|chapter"],
  "confidence":0.0,
  "reasoning":"简短理由",
  "slots":{
    "target_volume":1,
    "target_chapters":[1,2],
    "intent_items":[
      {"intent":"master|volume|chapter","target_volume":1,"target_chapters":[1,2],"summary":"..."}
    ]
  }
}
""".strip()
        llm_input = (
            f"用户输入：{query_text}\n"
            f"现有大纲摘要：master={bool(full_tree.get('master_outline'))},"
            f"volumes={len(_pick_first_array(full_tree.get('volume_outlines')))},"
            f"chapters={len(_pick_first_array(full_tree.get('chapter_outlines')))}\n"
            f"关键词启发：{json.dumps(heuristic_requested, ensure_ascii=False)}"
        )
        llm_result = await self._llm_json_dict(system_prompt=llm_prompt, user_input=llm_input)
        llm_obj = llm_result if isinstance(llm_result, dict) else {}

        parsed_requested = _dedupe_modify_intents(llm_obj.get("requested_intents"))
        merged_requested = []
        for item in parsed_requested + heuristic_requested:
            if item not in merged_requested:
                merged_requested.append(item)

        parsed_classification = str(llm_obj.get("classification") or llm_obj.get("primary_intent") or "").strip()
        if parsed_classification in OUTLINE_MODIFY_INTENT_ORDER and parsed_classification not in merged_requested:
            merged_requested.append(parsed_classification)

        merged_requested = _sort_modify_intents(merged_requested)
        execution_plan = _build_modify_execution_plan(merged_requested)
        primary_intent = _select_modify_primary_intent(parsed_classification, merged_requested if merged_requested else execution_plan)
        if primary_intent == "unknown" and execution_plan:
            primary_intent = execution_plan[-1]

        slots = _pick_first_object(llm_obj.get("slots"))
        target_volume = _normalize_positive_int(slots.get("target_volume"), 0)
        if target_volume <= 0:
            target_volume = heuristic_target_volume

        target_chapters = []
        for item in _pick_first_array(slots.get("target_chapters")):
            value = _normalize_positive_int(item, 0)
            if value > 0:
                target_chapters.append(value)
        if not target_chapters:
            target_chapters = heuristic_target_chapters
        target_chapters = sorted(list(set(target_chapters)))

        intent_items = _normalize_modify_intent_items(slots.get("intent_items"))
        if not intent_items and execution_plan:
            for intent in execution_plan:
                intent_items.append({
                    "intent": intent,
                    "target_volume": (target_volume if intent == "volume" and target_volume > 0 else None),
                    "target_chapters": (target_chapters if intent == "chapter" else []),
                    "summary": _trim_text(query_text, 240),
                })

        confidence = llm_obj.get("confidence", 0.0)
        try:
            confidence = float(confidence)
        except Exception:
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))

        if not execution_plan:
            execution_plan = [primary_intent] if primary_intent in OUTLINE_MODIFY_INTENT_ORDER else []

        is_ambiguous = primary_intent not in OUTLINE_MODIFY_INTENT_ORDER
        level = primary_intent if not is_ambiguous else "unknown"

        intent_meta = OUTLINE_MODIFY_INTENT_META.get(level, OUTLINE_MODIFY_INTENT_META["unknown"])
        return {
            "classificationId": intent_meta["id"],
            "classification": level,
            "primary_intent": level,
            "classificationName": intent_meta["name"],
            "requested_intents": merged_requested,
            "execution_plan": execution_plan,
            "confidence": confidence,
            "reasoning": str(llm_obj.get("reasoning") or "").strip() or "outline_intent_recognizer",
            "slots": {
                "target_volume": target_volume if target_volume > 0 else None,
                "target_chapters": target_chapters,
                "intent_items": intent_items,
            },
            # 兼容旧字段
            "level": level,
            "level_label": "总纲" if level == "master" else ("分卷大纲" if level == "volume" else ("细纲" if level == "chapter" else "意图不明")),
            "target_volume": target_volume if target_volume > 0 else None,
            "target_chapters": target_chapters,
            "summary": query_text,
            "is_ambiguous": is_ambiguous,
            "is_multi_intent": len(execution_plan) > 1,
        }

    async def _modify_master_outline(self, master_outline: Dict[str, Any]) -> Dict[str, Any]:
        system_prompt = """
你是总纲修改专家。输出严格 JSON：
{
  "patch": {
    "core_synopsis": "...",
    "ending_direction": "...",
    "main_conflicts": [{"name":"","description":""}],
    "key_milestones": [{"chapter":1,"event":""}]
  },
  "diff_summary": "差异摘要",
  "affected_scopes": ["volume", "chapter"]
}
""".strip()
        user_input = f"修改请求：{self.query}\n当前总纲：{json.dumps(master_outline, ensure_ascii=False)}"
        parsed = await self._llm_json_dict(system_prompt=system_prompt, user_input=user_input)
        patch = _pick_first_object(_pick_first_object(parsed).get("patch"))
        if not patch:
            patch = {}
            if "结局" in self.query:
                patch["ending_direction"] = _trim_text(self.query, 500)
            if "冲突" in self.query:
                patch["main_conflicts"] = [{"name": "用户指定冲突", "description": _trim_text(self.query, 300)}]
            if not patch:
                patch["core_synopsis"] = _trim_text(f"{master_outline.get('core_synopsis') or ''}\n[修改要求]{self.query}", 1600)

        updated = await self._upsert_master_outline({**master_outline, **patch})
        diff_summary = str(_pick_first_object(parsed).get("diff_summary") or "").strip() or "已按用户指令更新总纲核心字段。"
        return {
            "master_outline": self._serialize_master(updated),
            "master_diff": {
                "changed_fields": list(patch.keys()),
                "patch": patch,
                "diff_summary": diff_summary,
            },
        }

    async def _update_volume_outline_for_master_sync(self, volume: Dict[str, Any], master_diff: Dict[str, Any]) -> Dict[str, Any]:
        existing_theme = str(volume.get("theme") or "").strip()
        update_hint = str(master_diff.get("diff_summary") or "总纲更新同步")
        updated_payload = {
            **volume,
            "theme": _trim_text(f"{existing_theme}；同步更新：{update_hint}", 1200),
            "volume_climax": _trim_text(
                f"{str(volume.get('volume_climax') or '').strip()}；对齐总纲新方向",
                1000,
            ),
        }
        volume_row = await self._upsert_volume_outline(_normalize_positive_int(volume.get("volume_number"), 1), updated_payload)
        return self._serialize_volume(volume_row)

    async def _modify_volume_outline(self, volume: Dict[str, Any]) -> Dict[str, Any]:
        system_prompt = """
你是分卷大纲修改专家。输出严格 JSON：
{
  "patch": {
    "title":"...",
    "theme":"...",
    "volume_climax":"..."
  },
  "diff_summary":"本卷修改摘要",
  "needs_adjacent_sync": true
}
""".strip()
        user_input = f"修改请求：{self.query}\n当前分卷：{json.dumps(volume, ensure_ascii=False)}"
        parsed = await self._llm_json_dict(system_prompt=system_prompt, user_input=user_input)
        patch = _pick_first_object(_pick_first_object(parsed).get("patch"))
        if not patch:
            patch = {
                "theme": _trim_text(f"{volume.get('theme') or ''}；按用户要求优化：{self.query}", 1200),
            }
        updated = await self._upsert_volume_outline(_normalize_positive_int(volume.get("volume_number"), 1), {**volume, **patch})
        needs_adjacent_sync = bool(_pick_first_object(parsed).get("needs_adjacent_sync"))
        if re.search(r"(卷首|卷尾|衔接|引爆|承接)", self.query):
            needs_adjacent_sync = True
        return {
            "volume_diff": {
                "target_volume_number": updated.volume_number,
                "target_volume_id": updated.id,
                "summary": _pick_first_object(parsed).get("diff_summary") or "已更新分卷大纲",
                "patch": patch,
                "needs_adjacent_sync": needs_adjacent_sync,
            },
            "updated_volume_outline": self._serialize_volume(updated),
        }

    async def _apply_chapter_patch(self, chapter_no: int, extra_hint: str = "") -> Dict[str, Any]:
        existing = self.db.query(ChapterOutline).filter(
            and_(
                ChapterOutline.novel_id == self.novel_id,
                ChapterOutline.chapter_number == chapter_no,
            )
        ).first()
        existing_payload = {}
        if existing:
            existing_payload = {
                "title": existing.title,
                "summary": existing.summary,
                "chapter_goals": existing.chapter_goals or [],
                "beats": existing.beats or [],
                "foreshadow_actions": existing.foreshadow_actions or {},
            }
        system_prompt = """
你是章节细纲定向修改专家。输出严格 JSON：
{
  "title":"章节标题",
  "goal":"本章目标",
  "conflict":"冲突升级",
  "turning_point":"转折",
  "result_and_cost":"结果与代价",
  "emotion_point":"情绪点",
  "hook_start":"开场钩子承接",
  "hook_end":"结尾钩子"
}
""".strip()
        user_input = (
            f"用户修改要求：{self.query}\n"
            f"额外提示：{extra_hint}\n"
            f"章节号：{chapter_no}\n"
            f"原细纲：{json.dumps(existing_payload, ensure_ascii=False)}"
        )
        parsed = await self._llm_json_dict(system_prompt=system_prompt, user_input=user_input)
        goal = _trim_text(_pick_first_object(parsed).get("goal"), 280) or "推进本章核心任务"
        conflict = _trim_text(_pick_first_object(parsed).get("conflict"), 280) or "阻碍升级"
        turning = _trim_text(_pick_first_object(parsed).get("turning_point"), 280) or "局势反转"
        result_cost = _trim_text(_pick_first_object(parsed).get("result_and_cost"), 280) or "阶段结果达成并付出代价"
        hook_start = _trim_text(_pick_first_object(parsed).get("hook_start"), 220) or "承接上一章钩子"
        hook_end = _trim_text(_pick_first_object(parsed).get("hook_end"), 220) or "引出下一章关键冲突"
        payload = {
            "title": _trim_text(_pick_first_object(parsed).get("title"), 255) or (existing.title if existing else f"第{chapter_no}章"),
            "summary": _build_chapter_summary({
                "goal": goal,
                "conflict": conflict,
                "turning_point": turning,
                "result_and_cost": result_cost,
                "hook_end": hook_end,
            }),
            "chapter_goals": [goal],
            "beats": [
                {"beat_number": 1, "type": "Action", "content": goal, "mood": "紧张", "tone": "推进", "word_budget": 700},
                {"beat_number": 2, "type": "Conflict", "content": conflict, "mood": "压迫", "tone": "冲突", "word_budget": 900},
                {"beat_number": 3, "type": "Outcome", "content": result_cost, "mood": "反转", "tone": "悬念", "word_budget": 900},
            ],
            "foreshadow_actions": {
                "hook_start": hook_start,
                "hook_end": hook_end,
                "updated_from_query": _trim_text(self.query, 200),
            },
            "word_budget": 2500,
            "involved_characters": _normalize_string_list(existing.involved_characters if existing else []),
            "scenes": existing.scenes if existing and isinstance(existing.scenes, list) else [],
        }
        updated = await self._upsert_chapter_outline(chapter_no, payload)
        return {
            "chapter_number": chapter_no,
            "title": updated.title,
            "summary": updated.summary,
            "hook_start": _pick_first_object(updated.foreshadow_actions).get("hook_start"),
            "hook_end": _pick_first_object(updated.foreshadow_actions).get("hook_end"),
        }

    async def _sync_adjacent_volume_hooks(self, volume_number: int, summary_text: str) -> Dict[str, Any]:
        synced_ids: List[int] = []
        for neighbor in [volume_number - 1, volume_number + 1]:
            if neighbor <= 0:
                continue
            row = self.db.query(VolumeOutline).filter(
                and_(VolumeOutline.novel_id == self.novel_id, VolumeOutline.volume_number == neighbor)
            ).first()
            if not row:
                continue
            row.theme = _trim_text(f"{str(row.theme or '').strip()}；相邻卷同步：{summary_text}", 1200)
            row.volume_climax = _trim_text(
                f"{str(row.volume_climax or '').strip()}；保持与第{volume_number}卷钩子连续",
                1000,
            )
            self.db.commit()
            self.db.refresh(row)
            synced_ids.append(neighbor)
        return {"synced": len(synced_ids) > 0, "synced_volumes": synced_ids}

    def _locate_affected_chapters(
        self,
        full_tree: Dict[str, Any],
        *,
        affected_volumes: Optional[List[Dict[str, Any]]] = None,
        affected_chapters: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        chapter_items = _pick_first_array(full_tree.get("chapter_outlines"))
        direct_numbers = set()
        for item in _pick_first_array(affected_chapters):
            number = _normalize_positive_int(_pick_first_object(item).get("chapter_number") or item, 0)
            if number > 0:
                direct_numbers.add(number)

        volume_numbers = set()
        for item in _pick_first_array(affected_volumes):
            obj = _pick_first_object(item)
            number = _normalize_positive_int(obj.get("volume_number") or obj.get("target_volume_number") or item, 0)
            if number > 0:
                volume_numbers.add(number)

        affected_list: List[Dict[str, Any]] = []
        dedupe_numbers: set = set(direct_numbers)
        for chapter in chapter_items:
            chapter_no = _normalize_positive_int(chapter.get("chapter_number"), 0)
            volume_no = _normalize_positive_int(chapter.get("volume_number"), 0)
            if chapter_no <= 0:
                continue
            if volume_no in volume_numbers:
                dedupe_numbers.add(chapter_no)

        for chapter_no in sorted(list(dedupe_numbers)):
            affected_list.append({
                "chapter_id": f"chapter-{chapter_no}",
                "chapter_number": chapter_no,
                "impact_type": "内容失效",
                "priority": 1,
            })
        return affected_list

    async def _run_cascade_flow(
        self,
        full_tree: Dict[str, Any],
        *,
        affected_volumes: Optional[List[Dict[str, Any]]] = None,
        affected_chapters: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        locator_input = {
            "affected_meta": {"affected_volumes": affected_volumes or [], "affected_chapters": affected_chapters or []},
            "chapter_outlines": full_tree.get("chapter_outlines") or [],
        }
        self._record_running("outline_affected_locator", locator_input)
        locator_output = {
            "affected_chapters": self._locate_affected_chapters(
                full_tree,
                affected_volumes=affected_volumes,
                affected_chapters=affected_chapters,
            )
        }
        self._record_success(
            "outline_affected_locator",
            locator_input,
            locator_output,
        )

        affected_count = len(locator_output["affected_chapters"])
        gate_input = {"affected_chapters": locator_output["affected_chapters"]}
        self._record_running("outline_affected_gate", gate_input)
        gate_output = {
            "affected_count": affected_count,
            "has_affected_chapters": affected_count > 0,
            "matched_branch": "if" if affected_count > 0 else "else",
        }
        self._record_success(
            "outline_affected_gate",
            gate_input,
            gate_output,
            matched_branch=gate_output["matched_branch"],
        )

        cascade_output = None
        cascade_check_output = None
        if affected_count > 0:
            retry = 0
            target_items = locator_output["affected_chapters"]
            while retry <= 1:
                cascade_input = {"affected_chapters": target_items, "retry": retry}
                self._record_running("outline_cascade_update", cascade_input)
                updated_chapters: List[Dict[str, Any]] = []
                for item in target_items:
                    chapter_no = _normalize_positive_int(_pick_first_object(item).get("chapter_number"), 0)
                    if chapter_no <= 0:
                        continue
                    updated_chapters.append(await self._apply_chapter_patch(chapter_no, extra_hint="级联更新"))
                cascade_output = {"updated_chapters": updated_chapters, "retry_count": retry}
                self._record_success(
                    "outline_cascade_update",
                    cascade_input,
                    cascade_output,
                )

                continuity = _review_chapter_continuity(updated_chapters, require_volume_tail=False)
                cascade_check_input = {"cascade_result": cascade_output}
                self._record_running("outline_cascade_check", cascade_check_input)
                cascade_check_output = {
                    "issue_count": continuity["issue_count"],
                    "issues": continuity["issues"],
                    "cascade_passed": continuity["is_passed"],
                    "matched_branch": "if" if continuity["is_passed"] else "else",
                }
                self._record_success(
                    "outline_cascade_check",
                    cascade_check_input,
                    cascade_check_output,
                    matched_branch=cascade_check_output["matched_branch"],
                )
                if continuity["is_passed"] or retry >= 1:
                    break
                target_items = [
                    {"chapter_number": _normalize_positive_int(issue.get("chapter_number"), 0)}
                    for issue in continuity["issues"]
                ]
                retry += 1
        else:
            self._record_skipped("outline_cascade_update", "无受影响章节，跳过级联更新")
            self._record_skipped("outline_cascade_check", "无受影响章节，跳过连贯性二次校验")

        return {
            "locator": locator_output,
            "gate": gate_output,
            "cascade": cascade_output,
            "cascade_check": cascade_check_output,
        }

    async def _persist_snapshot(self, *, route_level: str, diff_summary: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        novel_outline = self.novel.outline if isinstance(self.novel.outline, dict) else {}
        snapshots = novel_outline.get("outline_pipeline_snapshots")
        if not isinstance(snapshots, list):
            snapshots = []
        snapshot = {
            "snapshot_id": f"outline-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}",
            "modified_at": datetime.utcnow().isoformat(),
            "route_level": route_level,
            "query": self.query,
            "diff_summary": diff_summary,
            "extra": extra or {},
        }
        snapshots.insert(0, snapshot)
        novel_outline["outline_pipeline_snapshots"] = snapshots[:40]
        novel_outline["outline_pipeline_last_snapshot"] = snapshot
        self.novel.outline = novel_outline
        self.db.commit()
        self.db.refresh(self.novel)
        return snapshot

    async def _build_optimize_branch(self, outline_context: Dict[str, Any]) -> Dict[str, Any]:
        for node_id in [
            "outline_info_pack",
            "outline_master_designer",
            "outline_volume_designer",
            "outline_loop_source",
            "outline_loop",
        ]:
            self._record_skipped(node_id, "当前进入优化大纲分支")

        full_load_input = {"novel_id": self.novel_id}
        self._record_running("outline_full_load", full_load_input)
        full_tree = dict(outline_context)
        snapshots = []
        if isinstance(self.novel.outline, dict):
            stored = self.novel.outline.get("outline_pipeline_snapshots")
            if isinstance(stored, list):
                snapshots = stored[:20]
        full_tree["snapshots"] = snapshots
        self._record_success("outline_full_load", full_load_input, {"outline_full_tree": full_tree})

        modify_intent_input = {"query": self.query}
        self._record_running("outline_modify_intent", modify_intent_input)
        modify_intent = await self._parse_modify_intent(full_tree)

        requested_levels = _sort_modify_intents(modify_intent.get("requested_intents"))
        route_plan = _build_modify_execution_plan(modify_intent.get("execution_plan") or requested_levels)
        primary_route_level = _select_modify_primary_intent(
            modify_intent.get("classification") or modify_intent.get("primary_intent") or modify_intent.get("level"),
            route_plan or requested_levels,
        )
        if primary_route_level not in OUTLINE_MODIFY_INTENT_ORDER:
            primary_route_level = "unknown"
        if not route_plan and primary_route_level in OUTLINE_MODIFY_INTENT_ORDER:
            route_plan = [primary_route_level]

        route_meta = OUTLINE_MODIFY_INTENT_META.get(primary_route_level, OUTLINE_MODIFY_INTENT_META["unknown"])
        self._record_success(
            "outline_modify_intent",
            modify_intent_input,
            {
                "classificationId": route_meta["id"],
                "classification": primary_route_level,
                "primary_intent": primary_route_level,
                "classificationName": route_meta["name"],
                "requested_intents": requested_levels,
                "execution_plan": route_plan,
                "route_level": primary_route_level,
                "route_levels": route_plan,
                "is_multi_intent": len(route_plan) > 1,
                "modify_intent": modify_intent,
            },
        )

        slots = _pick_first_object(modify_intent.get("slots"))
        intent_items = _normalize_modify_intent_items(slots.get("intent_items"))
        clarify_message = ""
        optimize_payload: Dict[str, Any] = {
            "mode": "optimize",
            "route_level": primary_route_level or "unknown",
            "route_levels": route_plan,
            "query": self.query,
            "intent_recognition": modify_intent,
            "route_results": [],
        }

        effective_plan = route_plan if route_plan else ["unknown"]
        for level in effective_plan:
            if level == "master":
                master_current = _pick_first_object(full_tree.get("master_outline"))
                master_modify_input = {"query": self.query, "master_outline": master_current}
                self._record_running("outline_master_modify", master_modify_input)
                master_modify_output = await self._modify_master_outline(master_current)
                self._record_success("outline_master_modify", master_modify_input, master_modify_output)

                volume_outlines = _pick_first_array(full_tree.get("volume_outlines"))
                global_impact_input = {"master_diff": master_modify_output.get("master_diff")}
                global_impact_output = {
                    "affected_volumes": [
                        {
                            "volume_id": item.get("id"),
                            "volume_number": item.get("volume_number"),
                            "reason": "总纲发生变更，需要同步卷级目标与冲突层级",
                        }
                        for item in volume_outlines
                    ]
                }
                self._record_running("outline_global_impact", global_impact_input)
                self._record_success("outline_global_impact", global_impact_input, global_impact_output)

                updated_volumes: List[Dict[str, Any]] = []
                for item in global_impact_output["affected_volumes"]:
                    volume = next((vol for vol in volume_outlines if vol.get("id") == item.get("volume_id")), None)
                    if not volume:
                        continue
                    updated_volumes.append(
                        await self._update_volume_outline_for_master_sync(volume, master_modify_output.get("master_diff") or {})
                    )
                volume_batch_input = {"affected_volumes": global_impact_output["affected_volumes"]}
                volume_batch_output = {"updated_volumes": updated_volumes, "note": "已完成受影响分卷同步"}
                self._record_running("outline_volume_batch_update", volume_batch_input)
                self._record_success("outline_volume_batch_update", volume_batch_input, volume_batch_output)

                cascade_output = await self._run_cascade_flow(full_tree, affected_volumes=updated_volumes)
                route_result = {
                    "master": master_modify_output,
                    "global_impact": global_impact_output,
                    "volume_batch": volume_batch_output,
                    "cascade": cascade_output,
                }
                optimize_payload["master"] = route_result
                optimize_payload["route_results"].append({"route": "master", "result": route_result})
                continue

            if level == "volume":
                volume_outlines = _pick_first_array(full_tree.get("volume_outlines"))
                target_volume = _normalize_positive_int(slots.get("target_volume") or modify_intent.get("target_volume"), 0)
                for item in intent_items:
                    if item.get("intent") == "volume" and _normalize_positive_int(item.get("target_volume"), 0) > 0:
                        target_volume = _normalize_positive_int(item.get("target_volume"), 0)
                        break

                selected = None
                if target_volume > 0:
                    selected = next((item for item in volume_outlines if _normalize_positive_int(item.get("volume_number"), 0) == target_volume), None)
                if not selected and volume_outlines:
                    selected = volume_outlines[0]

                if not selected:
                    self._record_skipped("outline_volume_modify", "未找到可修改的分卷大纲")
                    self._record_skipped("outline_volume_impact", "未找到可修改分卷，影响分析跳过")
                    self._record_skipped("outline_volume_cross_gate", "未找到可修改分卷，跨卷检测跳过")
                    self._record_skipped("outline_adjacent_sync", "未找到可修改分卷，钩子同步跳过")
                    self._record_skipped("outline_volume_write", "未找到可修改分卷，写入跳过")
                    self._record_skipped("outline_affected_locator", "无受影响章节")
                    self._record_skipped("outline_affected_gate", "无受影响章节")
                    self._record_skipped("outline_cascade_update", "无受影响章节")
                    self._record_skipped("outline_cascade_check", "无受影响章节")
                    route_result = {"volume": None, "reason": "未找到可修改分卷"}
                else:
                    volume_modify_input = {"query": self.query, "target_volume": selected.get("volume_number")}
                    self._record_running("outline_volume_modify", volume_modify_input)
                    volume_modify_output = await self._modify_volume_outline(selected)
                    self._record_success("outline_volume_modify", volume_modify_input, volume_modify_output)

                    target_no = _normalize_positive_int(volume_modify_output["volume_diff"].get("target_volume_number"), 0)
                    chapter_outlines = _pick_first_array(full_tree.get("chapter_outlines"))
                    affected_chapters = [
                        {"chapter_number": item.get("chapter_number"), "reason": "所属分卷大纲发生变更"}
                        for item in chapter_outlines
                        if _normalize_positive_int(item.get("volume_number"), 0) == target_no
                    ]
                    volume_impact_input = {"volume_diff": volume_modify_output.get("volume_diff")}
                    volume_impact_output = {"affected_chapters": affected_chapters}
                    self._record_running("outline_volume_impact", volume_impact_input)
                    self._record_success("outline_volume_impact", volume_impact_input, volume_impact_output)

                    needs_adjacent_sync = bool(volume_modify_output["volume_diff"].get("needs_adjacent_sync"))
                    volume_cross_input = {"volume_diff": volume_modify_output.get("volume_diff")}
                    volume_cross_output = {
                        "needs_adjacent_sync": needs_adjacent_sync,
                        "matched_branch": "if" if needs_adjacent_sync else "else",
                    }
                    self._record_running("outline_volume_cross_gate", volume_cross_input)
                    self._record_success(
                        "outline_volume_cross_gate",
                        volume_cross_input,
                        volume_cross_output,
                        matched_branch=volume_cross_output["matched_branch"],
                    )

                    if needs_adjacent_sync:
                        adjacent_sync_input = {"volume_diff": volume_modify_output.get("volume_diff")}
                        self._record_running("outline_adjacent_sync", adjacent_sync_input)
                        adjacent_sync_output = {"adjacent_sync_result": await self._sync_adjacent_volume_hooks(target_no, self.query)}
                        self._record_success("outline_adjacent_sync", adjacent_sync_input, adjacent_sync_output)
                    else:
                        self._record_skipped("outline_adjacent_sync", "未检测到跨卷钩子冲突")

                    volume_write_input = {"updated_volume_outline": volume_modify_output.get("updated_volume_outline")}
                    volume_write_output = {
                        "volume_write_result": {
                            "persisted": True,
                            "target_volume_number": target_no,
                            "updated_volume_outline": volume_modify_output.get("updated_volume_outline"),
                        }
                    }
                    self._record_running("outline_volume_write", volume_write_input)
                    self._record_success("outline_volume_write", volume_write_input, volume_write_output)

                    cascade_output = await self._run_cascade_flow(full_tree, affected_chapters=affected_chapters)
                    route_result = {
                        "volume": volume_modify_output,
                        "volume_impact": volume_impact_output,
                        "volume_write": volume_write_output,
                        "cascade": cascade_output,
                    }

                optimize_payload["volume"] = route_result
                optimize_payload["route_results"].append({"route": "volume", "result": route_result})
                continue

            if level == "chapter":
                target_chapters = [item for item in _pick_first_array(slots.get("target_chapters")) if _normalize_positive_int(item, 0) > 0]
                if not target_chapters:
                    target_chapters = [item for item in _pick_first_array(modify_intent.get("target_chapters")) if _normalize_positive_int(item, 0) > 0]
                for item in intent_items:
                    if item.get("intent") == "chapter":
                        for chapter_no in _pick_first_array(item.get("target_chapters")):
                            value = _normalize_positive_int(chapter_no, 0)
                            if value > 0:
                                target_chapters.append(value)
                target_chapters = sorted(list(set([_normalize_positive_int(item, 0) for item in target_chapters if _normalize_positive_int(item, 0) > 0])))
                if not target_chapters:
                    fallback_chapter = _normalize_positive_int(
                        _pick_first_array(full_tree.get("chapter_outlines"))[0].get("chapter_number")
                        if _pick_first_array(full_tree.get("chapter_outlines")) else 1,
                        1,
                    )
                    target_chapters = [fallback_chapter]

                chapter_modify_input = {"query": self.query, "target_chapters": target_chapters}
                self._record_running("outline_chapter_direct_modify", chapter_modify_input)
                patched_chapters = []
                for chapter_no in target_chapters:
                    patched_chapters.append(await self._apply_chapter_patch(_normalize_positive_int(chapter_no, 1), extra_hint="细纲定向修改"))
                chapter_modify_output = {"chapter_patch_result": {"target_chapters": target_chapters, "patched_chapters": patched_chapters}}
                self._record_success("outline_chapter_direct_modify", chapter_modify_input, chapter_modify_output)

                continuity = _review_chapter_continuity(patched_chapters, require_volume_tail=False)
                neighbor_input = {"chapter_patch_result": chapter_modify_output["chapter_patch_result"]}
                neighbor_output = {
                    "neighbor_patch": {
                        "issue_count": continuity["issue_count"],
                        "issues": continuity["issues"],
                        "note": "邻章钩子已校验并在必要时自动补丁",
                    }
                }
                self._record_running("outline_neighbor_check", neighbor_input)
                self._record_success("outline_neighbor_check", neighbor_input, neighbor_output)

                for chapter_no in target_chapters:
                    prev_no = chapter_no - 1
                    next_no = chapter_no + 1
                    current = self.db.query(ChapterOutline).filter(
                        and_(ChapterOutline.novel_id == self.novel_id, ChapterOutline.chapter_number == chapter_no)
                    ).first()
                    if not current:
                        continue
                    current_hooks = current.foreshadow_actions if isinstance(current.foreshadow_actions, dict) else {}
                    current_hook_end = str(current_hooks.get("hook_end") or "").strip()
                    if prev_no > 0:
                        prev = self.db.query(ChapterOutline).filter(
                            and_(ChapterOutline.novel_id == self.novel_id, ChapterOutline.chapter_number == prev_no)
                        ).first()
                        if prev:
                            prev_hooks = prev.foreshadow_actions if isinstance(prev.foreshadow_actions, dict) else {}
                            prev_hooks["hook_end"] = prev_hooks.get("hook_end") or str(current_hooks.get("hook_start") or "承接下一章冲突")
                            prev.foreshadow_actions = prev_hooks
                            self.db.commit()
                    nxt = self.db.query(ChapterOutline).filter(
                        and_(ChapterOutline.novel_id == self.novel_id, ChapterOutline.chapter_number == next_no)
                    ).first()
                    if nxt and current_hook_end:
                        next_hooks = nxt.foreshadow_actions if isinstance(nxt.foreshadow_actions, dict) else {}
                        next_hooks["hook_start"] = next_hooks.get("hook_start") or current_hook_end
                        nxt.foreshadow_actions = next_hooks
                        self.db.commit()

                chapter_write_input = {"neighbor_patch": neighbor_output["neighbor_patch"]}
                chapter_write_output = {
                    "chapter_write_result": {
                        "persisted": True,
                        "updated_count": len(patched_chapters),
                        "target_chapters": target_chapters,
                    }
                }
                self._record_running("outline_chapter_write", chapter_write_input)
                self._record_success("outline_chapter_write", chapter_write_input, chapter_write_output)

                route_result = {
                    "chapter": chapter_modify_output,
                    "neighbor_check": neighbor_output,
                    "chapter_write": chapter_write_output,
                }
                optimize_payload["chapter"] = route_result
                optimize_payload["route_results"].append({"route": "chapter", "result": route_result})
                continue

            for node_id in [
                "outline_master_modify",
                "outline_global_impact",
                "outline_volume_batch_update",
                "outline_volume_modify",
                "outline_volume_impact",
                "outline_volume_cross_gate",
                "outline_adjacent_sync",
                "outline_volume_write",
                "outline_chapter_direct_modify",
                "outline_neighbor_check",
                "outline_chapter_write",
                "outline_affected_locator",
                "outline_affected_gate",
                "outline_cascade_update",
                "outline_cascade_check",
            ]:
                self._record_skipped(node_id, "意图不明，进入澄清路径")
            clarify_message = "当前修改意图不明确。请补充你要修改的是【总纲/分卷大纲/细纲】以及具体卷/章节对象。"
            clarify_input = {"query": self.query}
            self._record_running("outline_clarify", clarify_input)
            self._record_success("outline_clarify", clarify_input, {"clarify_message": clarify_message})

        finalize_input = {"outline_update_payload": optimize_payload}
        self._record_running("outline_opt_finalize", finalize_input)
        snapshot_route_level = "+".join(route_plan) if len(route_plan) > 1 else (primary_route_level or "unknown")
        snapshot = await self._persist_snapshot(
            route_level=snapshot_route_level,
            diff_summary="大纲优化流程执行完成",
            extra={"mode": "optimize", "route_levels": route_plan},
        )
        finalize_output = {"version_snapshot": snapshot}
        self._record_success("outline_opt_finalize", finalize_input, finalize_output)

        return {
            "mode": "optimize",
            "route_level": primary_route_level or "unknown",
            "route_levels": route_plan,
            "outline_result": optimize_payload,
            "outline_loop": None,
            "version_snapshot": snapshot,
            "clarify_message": clarify_message,
        }


    async def execute(self) -> Dict[str, Any]:
        from app.core.context import current_novel_id_ctx, current_user_id_ctx
        novel_token = current_novel_id_ctx.set(self.novel_id)
        user_token = current_user_id_ctx.set(self.user_id)
        try:
            if not self.query:
                raise ValueError("query is required")

            self.novel = self.db.query(Novel).filter(
                and_(Novel.id == self.novel_id, Novel.user_id == self.user_id)
            ).first()
            if not self.novel:
                self.novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
            if not self.novel:
                raise ValueError("Novel not found")

            outline_ctx_input = {"novel_id": self.novel_id}
            self._record_running("outline_ctx_load", outline_ctx_input)
            outline_context = self._load_outline_context()
            self._record_success(
                "outline_ctx_load",
                outline_ctx_input,
                {"outline_context_all": outline_context},
            )
            is_empty = self._is_outline_create_needed(outline_context)
            outline_gate_input = {"outline_context_all": outline_context}
            self._record_running("outline_ctx_gate", outline_gate_input)
            gate_output = {
                "is_outline_empty": is_empty,
                "outline_total_count": _normalize_positive_int(outline_context.get("outline_total_count"), 0),
                "matched_branch": "if" if is_empty else "else",
            }
            self._record_success(
                "outline_ctx_gate",
                outline_gate_input,
                gate_output,
                matched_branch=gate_output["matched_branch"],
            )

            if is_empty:
                result = await self._build_create_branch(outline_context)
                snapshot = await self._persist_snapshot(
                    route_level="create",
                    diff_summary="大纲新建流程执行完成",
                    extra={
                        "master_created": bool(_pick_first_object(result.get("outline_result")).get("master_outline")),
                        "volume_count": len(_pick_first_array(_pick_first_object(result.get("outline_result")).get("volume_outlines"))),
                    },
                )
                result["version_snapshot"] = snapshot
            else:
                result = await self._build_optimize_branch(outline_context)

            self._ensure_all_nodes_recorded()
            return {
                "mode": result.get("mode"),
                "route_level": result.get("route_level"),
                "outline_result": result.get("outline_result"),
                "outline_loop": result.get("outline_loop"),
                "version_snapshot": result.get("version_snapshot"),
                "clarify_message": result.get("clarify_message", ""),
                "node_outputs": self.node_outputs,
            }
        finally:
            current_novel_id_ctx.reset(novel_token)
            current_user_id_ctx.reset(user_token)
