import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.models.author_style import AuthorStyle
from app.models.character import Character
from app.models.chapter import Chapter, ChapterVersion
from app.models.memory import PlotThreadStatus
from app.models.novel import Novel
from app.models.outline import ChapterOutline, MasterOutline, VolumeOutline
from app.models.volume import Volume
from app.schemas.chapter import ChapterCreate, ChapterUpdate
from app.services.chapter_service import chapter_service
from app.services.humanizer import humanize_text
from app.services.llm_service import llm_service
from app.services.material_library import get_material_library
from app.services.memory_hub import MemoryHub
from app.services.technique_library import get_technique_library
from app.services.vector_store import get_vector_store
from app.services.web_search_service import search_web_inspirations

CHAPTER_PIPELINE_NODE_IDS = [
    "chapter_base_info_load",
    "chapter_position_tags",
    "chapter_techniques_load",
    "chapter_materials_load",
    "chapter_style_load",
    "chapter_memory_load",
    "chapter_prompt_build",
    "chapter_writer",
    "chapter_review_opt",
    "chapter_humanize",
    "chapter_memory_update",
    "chapter_persist",
]

POSITION_GUIDANCE_MAP: Dict[str, str] = {
    "opening": (
        "全书开篇关键区间：尽快建立阅读动力，优先冲突与钩子。"
        "世界观必须寄生在行动中，避免背景说明段。"
    ),
    "early_stage": "读者黏性建立期：强化主角处境与欲望，推动情感连接。",
    "mid_stage": "常规推进期：保持冲突递进与信息增量，避免重复强度。",
    "climax_approach": "后程提速期：减少新要素引入，集中触发前期伏笔。",
    "finale": "收尾区间：以角色成长弧线回应核心命题，确保情感落点完整。",
    "volume_opening": "卷首承接：直接接上上一卷局面，快速确立本卷新目标。",
    "volume_climax": "卷内高峰：提高动作与对白冲突密度，减少铺垫性段落。",
    "volume_ending": "卷尾双任务：先收束本卷主题，再引爆下一卷具体隐患。",
    "combat_scene": "战斗场景：关注局势变化与心理弧线，避免流水账打斗。",
    "emotional_scene": "情感场景：以细节和留白承载情绪，避免直白宣告。",
    "reveal_scene": "揭示场景：控制揭示前积累、揭示瞬间、揭示后余震。",
    "world_building_scene": "世界观呈现：只呈现当前场景必需信息，信息嵌入冲突。",
}

WRITER_SYSTEM_PROMPT = """
你是一位专业网络小说章节撰写者。你必须严格遵守：
1) 风格提示词优先于其他约束；
2) 必须体现细纲中的目标、冲突、转折、结果与结尾钩子；
3) 不得违背世界观硬规则与角色当前状态；
4) 输出正文后追加 META 注释块，格式如下：
<!--META
actual_word_count: 数值
hooks_included: true/false
foreshadowing_triggered: ["伏笔ID"]
new_foreshadowing_added: ["伏笔描述或ID"]
character_state_changes: [{"name":"角色名","change":"状态变化"}]
chapter_ending_summary: "100字以内章尾摘要"
-->
禁止输出除正文与 META 外的解释文本。
""".strip()

REVIEW_SYSTEM_PROMPT = """
你是章节评阅编辑。请严格返回 JSON：
{
  "total_score": 0-100,
  "passed": true/false,
  "dimensions": {
    "plot_completeness": 0-100,
    "pacing": 0-100,
    "character_consistency": 0-100,
    "style_alignment": 0-100,
    "emotional_payoff": 0-100
  },
  "issues": [{"type":"问题类型","paragraph_hint":"段落线索","reason":"原因"}],
  "suggestions": ["可执行修改建议"]
}
""".strip()


def _normalize_positive_int(value: Any, fallback: int = 0) -> int:
    try:
        number = int(value)
        if number > 0:
            return number
    except Exception:
        pass
    return fallback


def _normalize_bool(value: Any, fallback: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "y", "on"}:
            return True
        if lowered in {"0", "false", "no", "n", "off"}:
            return False
    if isinstance(value, (int, float)):
        return bool(value)
    return fallback


def _normalize_string_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in re.split(r"[，,、;；/]", value) if item.strip()]
    return []


def _trim_text(value: Any, max_len: int = 500) -> str:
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


def _extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    fence = re.search(r"```json\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if fence:
        try:
            parsed = json.loads(fence.group(1))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return None
    return None


def _extract_meta_block(text: str) -> Tuple[str, Dict[str, Any]]:
    content = str(text or "").strip()
    if not content:
        return "", {}

    meta_match = re.search(r"<!--META\s*([\s\S]*?)-->", content, re.IGNORECASE)
    if not meta_match:
        draft = content.strip()
        return draft, {}

    meta_raw = meta_match.group(1).strip()
    draft = (content[:meta_match.start()] + content[meta_match.end():]).strip()
    meta: Dict[str, Any] = {}

    def parse_possible_json(value: str) -> Any:
        raw = value.strip()
        if not raw:
            return raw
        if raw.startswith("[") or raw.startswith("{"):
            try:
                return json.loads(raw)
            except Exception:
                return raw
        lowered = raw.lower()
        if lowered in {"true", "false"}:
            return lowered == "true"
        if re.fullmatch(r"\d+", raw):
            return int(raw)
        return raw

    for line in meta_raw.splitlines():
        stripped = line.strip()
        if not stripped or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        meta[key.strip()] = parse_possible_json(value)

    return draft, meta


def _count_words_zh(text: str) -> int:
    if not text:
        return 0
    chars = re.sub(r"\s+", "", text)
    return max(0, len(chars))


def _safe_array(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _safe_object(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


class ChapterPipelineService:
    def __init__(
        self,
        db: Session,
        user_id: str,
        novel_id: str,
        query: str,
        chapter_number: int,
        *,
        conversation_history: Optional[List[str]] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.db = db
        self.user_id = str(user_id)
        self.novel_id = str(novel_id)
        self.query = str(query or "").strip()
        self.chapter_number = _normalize_positive_int(chapter_number, 1)
        self.history = [str(item).strip() for item in (conversation_history or []) if str(item).strip()]
        self.node_outputs: Dict[str, Dict[str, Any]] = {}
        self.novel: Optional[Novel] = None
        self.config = self._normalize_config(config or {})
        self.memory_hub = MemoryHub(db, self.novel_id)

    def _normalize_config(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "review_enabled": _normalize_bool(raw.get("review_enabled"), False),
            "review_threshold": max(60, min(_normalize_positive_int(raw.get("review_threshold"), 85), 100)),
            "short_term_window": max(1, min(_normalize_positive_int(raw.get("short_term_window"), 3), 5)),
            "mid_term_top_k": max(2, min(_normalize_positive_int(raw.get("mid_term_top_k"), 5), 12)),
            "technique_top_k": max(2, min(_normalize_positive_int(raw.get("technique_top_k"), 6), 12)),
            "material_top_k": max(2, min(_normalize_positive_int(raw.get("material_top_k"), 6), 12)),
            "enable_online_fallback": _normalize_bool(raw.get("enable_online_fallback"), True),
            "online_max_results": max(2, min(_normalize_positive_int(raw.get("online_max_results"), 4), 8)),
            "humanize_intensity": float(raw.get("humanize_intensity", 0.45) or 0.45),
            "style_id": str(raw.get("style_id") or "").strip() or None,
        }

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

    def _ensure_all_nodes_recorded(self) -> None:
        for node_id in CHAPTER_PIPELINE_NODE_IDS:
            if node_id not in self.node_outputs:
                self._record_skipped(node_id, "该节点在本次路径未执行")

    def _serialize_novel(self, novel: Novel) -> Dict[str, Any]:
        return {
            "id": novel.id,
            "title": novel.title,
            "synopsis": novel.synopsis,
            "genres": novel.genres or [],
            "expected_word_count": novel.expected_word_count,
            "current_words": novel.current_words,
            "current_chapters": novel.current_chapters,
        }

    def _build_chapter_volume_lookup(
        self,
        chapter_outlines: List[ChapterOutline],
        volume_outlines: List[VolumeOutline],
    ) -> Dict[int, Dict[str, Any]]:
        lookup: Dict[int, Dict[str, Any]] = {}

        for volume in volume_outlines:
            plans = _pick_first_array(volume.chapter_plans)
            ordered = sorted(
                [item for item in plans if isinstance(item, dict)],
                key=lambda item: _normalize_positive_int(item.get("chapter_number"), 10**9),
            )
            for idx, plan in enumerate(ordered):
                chapter_no = _normalize_positive_int(plan.get("chapter_number"), 0)
                if chapter_no <= 0:
                    continue
                lookup[chapter_no] = {
                    "volume_number": _normalize_positive_int(volume.volume_number, 1),
                    "volume_outline_id": volume.id,
                    "volume_word_budget": _normalize_positive_int(volume.word_budget, 30000),
                    "chapter_index_in_volume": idx + 1,
                    "volume_total_chapters": len(ordered),
                }

        if lookup:
            return lookup

        ordered_chapters = sorted(
            [item for item in chapter_outlines if _normalize_positive_int(item.chapter_number, 0) > 0],
            key=lambda item: _normalize_positive_int(item.chapter_number, 0),
        )
        for idx, chapter in enumerate(ordered_chapters):
            chapter_no = _normalize_positive_int(chapter.chapter_number, idx + 1)
            lookup[chapter_no] = {
                "volume_number": 1,
                "volume_outline_id": None,
                "volume_word_budget": 30000,
                "chapter_index_in_volume": idx + 1,
                "volume_total_chapters": len(ordered_chapters),
            }
        return lookup

    def _normalize_outline_for_writing(self, chapter_outline: ChapterOutline) -> Dict[str, Any]:
        scenes = _pick_first_array(chapter_outline.scenes)
        scene_strings: List[str] = []
        for scene in scenes[:3]:
            if isinstance(scene, dict):
                location = str(scene.get("location") or "").strip()
                tm = str(scene.get("time") or "").strip()
                if location and tm:
                    scene_strings.append(f"{location}/{tm}")
                elif location or tm:
                    scene_strings.append(location or tm)
            elif isinstance(scene, str) and scene.strip():
                scene_strings.append(scene.strip())
        scene_and_time = "；".join(scene_strings) or "待定场景"

        beats = _pick_first_array(chapter_outline.beats)
        action_texts: List[str] = []
        conflict_texts: List[str] = []
        outcome_texts: List[str] = []
        tone_texts: List[str] = []
        for beat in beats:
            if not isinstance(beat, dict):
                continue
            beat_type = str(beat.get("type") or "").lower()
            content = str(beat.get("content") or "").strip()
            mood = str(beat.get("mood") or "").strip()
            if mood:
                tone_texts.append(mood)
            if not content:
                continue
            if "action" in beat_type:
                action_texts.append(content)
            elif "conflict" in beat_type:
                conflict_texts.append(content)
            elif "outcome" in beat_type:
                outcome_texts.append(content)

        goals = _normalize_string_list(chapter_outline.chapter_goals)
        foreshadow = _safe_object(chapter_outline.foreshadow_actions)
        hook_end = str(foreshadow.get("hook_end") or "").strip()
        hook_start = str(foreshadow.get("hook_start") or "").strip()

        return {
            "chapter_title": chapter_outline.title or f"第{chapter_outline.chapter_number}章",
            "scene_and_time": scene_and_time,
            "characters": _normalize_string_list(chapter_outline.involved_characters),
            "chapter_goal": "；".join(goals) if goals else "推进主线并制造新的阻碍",
            "main_actions": "；".join(action_texts[:3]) or _trim_text(chapter_outline.summary, 220) or "主角推进阶段目标",
            "conflict_escalation": "；".join(conflict_texts[:2]) or "外部阻碍升级",
            "plot_twist": _trim_text(chapter_outline.summary, 120) or "局势发生变化",
            "result_and_cost": "；".join(outcome_texts[:2]) or "阶段目标达成并付出代价",
            "emotional_peak": "、".join(tone_texts[:3]) or "情绪张力上升",
            "ending_hook": hook_end or "新的问题在结尾浮现",
            "foreshadowing_to_plant": _normalize_string_list(foreshadow.get("plant")),
            "foreshadowing_to_trigger": _normalize_string_list(foreshadow.get("payoff")),
            "hook_start": hook_start,
            "summary": chapter_outline.summary or "",
            "raw_outline": {
                "id": chapter_outline.id,
                "chapter_number": chapter_outline.chapter_number,
                "title": chapter_outline.title,
                "summary": chapter_outline.summary,
                "word_budget": chapter_outline.word_budget,
                "beats": chapter_outline.beats or [],
                "chapter_goals": chapter_outline.chapter_goals or [],
                "foreshadow_actions": chapter_outline.foreshadow_actions or {},
                "involved_characters": chapter_outline.involved_characters or [],
                "scenes": chapter_outline.scenes or [],
            },
        }

    async def _node_1_load_base_info(self) -> Dict[str, Any]:
        chapter_outlines = (
            self.db.query(ChapterOutline)
            .filter(ChapterOutline.novel_id == self.novel_id)
            .all()
        )
        chapter_outlines.sort(key=lambda x: x.chapter_number or 0)
        volume_outlines = (
            self.db.query(VolumeOutline)
            .filter(VolumeOutline.novel_id == self.novel_id)
            .all()
        )
        volume_outlines.sort(key=lambda x: x.volume_number or 0)
        chapter_lookup = self._build_chapter_volume_lookup(chapter_outlines, volume_outlines)

        chapter_outline = self.db.query(ChapterOutline).filter(
            and_(
                ChapterOutline.novel_id == self.novel_id,
                ChapterOutline.chapter_number == self.chapter_number,
            )
        ).first()
        if not chapter_outline:
            raise ValueError(f"未找到第{self.chapter_number}章细纲，请先完成细纲生成。")

        chapter_detail = chapter_lookup.get(self.chapter_number, {})
        volume_index = _normalize_positive_int(chapter_detail.get("volume_number"), 1)
        volume_total_chapters = _normalize_positive_int(chapter_detail.get("volume_total_chapters"), 1)
        chapter_index_in_volume = _normalize_positive_int(chapter_detail.get("chapter_index_in_volume"), 1)
        total_chapters = max(
            len(chapter_outlines),
            max(chapter_lookup.keys()) if chapter_lookup else 0,
            self.chapter_number,
        )

        default_target = _normalize_positive_int(chapter_outline.word_budget, 2500)
        if default_target <= 0:
            volume_budget = _normalize_positive_int(chapter_detail.get("volume_word_budget"), 30000)
            default_target = max(2000, round(volume_budget / max(1, volume_total_chapters)))
        word_count_min = max(1200, int(default_target * 0.85))
        word_count_max = max(word_count_min + 300, int(default_target * 1.15))

        normalized_outline = self._normalize_outline_for_writing(chapter_outline)
        payload = {
            "chapter_id": chapter_outline.chapter_id or "",
            "chapter_index": self.chapter_number,
            "chapter_index_in_volume": chapter_index_in_volume,
            "volume_index": volume_index,
            "total_chapters": total_chapters,
            "volume_total_chapters": volume_total_chapters,
            "word_count_min": word_count_min,
            "word_count_max": word_count_max,
            "chapter_outline": normalized_outline,
            "chapter_outline_id": chapter_outline.id,
            "volume_outline_id": chapter_detail.get("volume_outline_id"),
        }
        self._record_success(
            "chapter_base_info_load",
            {"novel_id": self.novel_id, "chapter_number": self.chapter_number},
            payload,
        )
        return payload

    async def _node_2_position_tags(self, base_info: Dict[str, Any]) -> Dict[str, Any]:
        chapter_index = _normalize_positive_int(base_info.get("chapter_index"), 1)
        total_chapters = max(1, _normalize_positive_int(base_info.get("total_chapters"), 1))
        chapter_index_in_volume = _normalize_positive_int(base_info.get("chapter_index_in_volume"), 1)
        volume_total = max(1, _normalize_positive_int(base_info.get("volume_total_chapters"), 1))

        tags: List[str] = []
        if chapter_index <= 3:
            tags.append("opening")
        ratio = chapter_index / total_chapters
        if ratio <= 0.15:
            tags.append("early_stage")
        elif ratio >= 0.85:
            tags.append("climax_approach")
        else:
            tags.append("mid_stage")
        if chapter_index >= total_chapters - 2:
            tags.append("finale")

        if chapter_index_in_volume <= 2:
            tags.append("volume_opening")
        if chapter_index_in_volume >= max(1, volume_total - 4) and chapter_index_in_volume <= max(1, volume_total - 2):
            tags.append("volume_climax")
        if chapter_index_in_volume >= max(1, volume_total - 1):
            tags.append("volume_ending")

        outline = _pick_first_object(base_info.get("chapter_outline"))
        scene_text = json.dumps(outline, ensure_ascii=False)
        special_rules = [
            ("combat_scene", ["战斗", "交锋", "厮杀", "比武", "追击"]),
            ("emotional_scene", ["情感", "告白", "离别", "悲伤", "拥抱", "愧疚"]),
            ("reveal_scene", ["揭示", "真相", "反转", "身份曝光", "秘密"]),
            ("world_building_scene", ["设定", "宗门", "势力", "规则", "地理", "历史"]),
        ]
        for tag, keywords in special_rules:
            if any(keyword in scene_text for keyword in keywords):
                tags.append(tag)

        deduped_tags = list(dict.fromkeys(tags))
        output = {
            "position_tags": deduped_tags,
            "is_special_position": any(
                tag in {
                    "opening",
                    "finale",
                    "volume_opening",
                    "volume_climax",
                    "volume_ending",
                    "combat_scene",
                    "emotional_scene",
                    "reveal_scene",
                    "world_building_scene",
                }
                for tag in deduped_tags
            ),
        }
        self._record_success(
            "chapter_position_tags",
            {
                "chapter_index": chapter_index,
                "total_chapters": total_chapters,
                "chapter_index_in_volume": chapter_index_in_volume,
                "volume_total_chapters": volume_total,
            },
            output,
        )
        return output

    async def _search_web_fallback(self, query: str, max_results: Optional[int] = None) -> List[Dict[str, Any]]:
        if not self.config["enable_online_fallback"]:
            return []
        return await search_web_inspirations(
            query,
            max_results=max_results or self.config["online_max_results"],
            search_depth="advanced",
        )

    async def _node_3_load_techniques(
        self,
        base_info: Dict[str, Any],
        position_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        outline = _pick_first_object(base_info.get("chapter_outline"))
        genres = _normalize_string_list(self.novel.genres if self.novel else [])
        genre = genres[0] if genres else "网文"
        query_text = " ".join(
            [
                " ".join(_safe_array(position_info.get("position_tags"))),
                str(outline.get("chapter_goal") or ""),
                str(outline.get("conflict_escalation") or ""),
                str(outline.get("plot_twist") or ""),
                str(genre or ""),
            ]
        ).strip()
        technique_service = await get_technique_library(self.db, self.novel_id)
        matched = await technique_service.match_techniques_for_scene(
            scene_description=query_text or f"{genre}写作技巧",
            top_k=self.config["technique_top_k"],
        )
        techniques: List[Dict[str, Any]] = []
        for item in matched:
            techniques.append(
                {
                    "tag": ",".join(_safe_array(item.get("tags"))) or "scene",
                    "content": _trim_text(item.get("content"), 280),
                    "source": "technique_library",
                    "title": _trim_text(item.get("title"), 80),
                    "score": round(float(item.get("score", 0.0) or 0.0), 4),
                }
            )

        low_relevance = (not techniques) or max([float(item.get("score", 0.0) or 0.0) for item in techniques]) < 0.33
        online_items: List[Dict[str, Any]] = []
        if low_relevance:
            web_query = f"{genre}小说 {' '.join(_safe_array(position_info.get('position_tags')))} 写作技巧"
            online_items = await self._search_web_fallback(web_query, self.config["online_max_results"])
            for item in online_items:
                techniques.append(
                    {
                        "tag": "web",
                        "content": _trim_text(item.get("content"), 280),
                        "source": "web_search",
                        "title": _trim_text(item.get("title"), 80),
                        "url": item.get("url"),
                        "score": round(float(item.get("score", 0.0) or 0.0), 4),
                    }
                )

        output = {
            "techniques": techniques[: self.config["technique_top_k"]],
            "library_hit_count": len(matched),
            "online_hit_count": len(online_items),
            "fallback_triggered": low_relevance,
        }
        self._record_success(
            "chapter_techniques_load",
            {
                "position_tags": position_info.get("position_tags"),
                "query_text": query_text,
            },
            output,
            matched_branch="if" if not low_relevance else "else",
        )
        return output

    async def _node_4_load_materials(self, base_info: Dict[str, Any]) -> Dict[str, Any]:
        outline = _pick_first_object(base_info.get("chapter_outline"))
        material_query = " ".join(
            [
                str(outline.get("scene_and_time") or ""),
                str(outline.get("conflict_escalation") or ""),
                str(outline.get("emotional_peak") or ""),
                str(outline.get("main_actions") or ""),
            ]
        ).strip()
        material_service = await get_material_library(self.db, self.novel_id)
        matched = await material_service.search_materials_for_scene(
            scene_description=material_query or "小说场景描写",
            top_k=self.config["material_top_k"],
        )
        materials: List[Dict[str, Any]] = []
        for item in matched:
            materials.append(
                {
                    "type": str(item.get("category") or "描写"),
                    "content": _trim_text(item.get("content"), 280),
                    "source": "material_library",
                    "title": _trim_text(item.get("title"), 80),
                    "score": round(float(item.get("score", 0.0) or 0.0), 4),
                    "material_id": item.get("id"),
                }
            )

        low_relevance = (not materials) or max([float(item.get("score", 0.0) or 0.0) for item in materials]) < 0.33
        online_items: List[Dict[str, Any]] = []
        if low_relevance:
            web_query = f"网络小说 {outline.get('scene_and_time') or ''} {outline.get('emotional_peak') or ''} 描写参考"
            online_items = await self._search_web_fallback(web_query, self.config["online_max_results"])
            for item in online_items:
                materials.append(
                    {
                        "type": "web_reference",
                        "content": _trim_text(item.get("content"), 280),
                        "source": "web_search",
                        "title": _trim_text(item.get("title"), 80),
                        "score": round(float(item.get("score", 0.0) or 0.0), 4),
                        "url": item.get("url"),
                    }
                )

        output = {
            "materials": materials[: self.config["material_top_k"]],
            "library_hit_count": len(matched),
            "online_hit_count": len(online_items),
            "fallback_triggered": low_relevance,
        }
        self._record_success(
            "chapter_materials_load",
            {"material_query": material_query},
            output,
            matched_branch="if" if not low_relevance else "else",
        )
        return output

    async def _node_5_load_style(self) -> Dict[str, Any]:
        style_id = self.config.get("style_id")
        style_query = self.db.query(AuthorStyle).filter(AuthorStyle.novel_id == self.novel_id)
        if style_id:
            style_query = style_query.filter(AuthorStyle.id == style_id)
        style = style_query.order_by(AuthorStyle.updated_at.desc()).first()
        if not style:
            style = (
                self.db.query(AuthorStyle)
                .filter(AuthorStyle.user_id == self.user_id)
                .order_by(AuthorStyle.updated_at.desc())
                .first()
            )

        style_prompt = ""
        style_profile = {}
        if style:
            style_prompt = str(style.generated_prompt or "").strip()
            style_profile = {
                "name": style.name,
                "narration_profile": _safe_object(style.narration_profile),
                "language_profile": _safe_object(style.language_profile),
                "pacing_profile": _safe_object(style.pacing_profile),
                "markers_profile": _safe_object(style.markers_profile),
                "taboos_profile": _safe_object(style.taboos_profile),
                "intensity": style.intensity,
            }

        if not style_prompt:
            style_prompt = (
                "叙事视角：第三人称限知；句式：长短句交替；节奏：冲突段提速；"
                "对白：角色口吻差异化；描写密度：动作与环境并重。"
            )

        output = {
            "style_prompt": style_prompt,
            "style_source": "selected_style" if style else "default_style",
            "style_id": style.id if style else None,
            "style_profile": style_profile,
        }
        self._record_success(
            "chapter_style_load",
            {"requested_style_id": style_id},
            output,
        )
        return output

    def _build_long_term_context(self, master: Optional[MasterOutline], canon: Dict[str, Any]) -> Dict[str, Any]:
        narrative_forbidden_zones: List[str] = []
        if isinstance(self.novel.outline, dict):
            narrative_forbidden_zones = _normalize_string_list(self.novel.outline.get("narrative_forbidden_zones"))

        if not narrative_forbidden_zones and master and isinstance(master.main_conflicts, list):
            narrative_forbidden_zones = [f"不得绕开主冲突：{_trim_text(item.get('name') or item.get('description'), 60)}" for item in master.main_conflicts if isinstance(item, dict)]

        return {
            "worldview": canon.get("world_settings") or [],
            "character_profiles": canon.get("characters") or [],
            "core_theme": (master.core_synopsis if master else self.novel.synopsis) or "",
            "narrative_forbidden_zones": narrative_forbidden_zones,
        }

    def _find_chapter_entity(self, chapter_number: int, base_info: Dict[str, Any]) -> Optional[Chapter]:
        chapter_id = str(base_info.get("chapter_id") or "").strip()
        if chapter_id:
            chapter = self.db.query(Chapter).filter(Chapter.id == chapter_id).first()
            if chapter:
                return chapter

        volume_index = _normalize_positive_int(base_info.get("volume_index"), 1)
        chapter_index_in_volume = _normalize_positive_int(base_info.get("chapter_index_in_volume"), 1)
        volume = (
            self.db.query(Volume)
            .filter(and_(Volume.novel_id == self.novel_id, Volume.order == volume_index))
            .first()
        )
        if not volume:
            return None
        return (
            self.db.query(Chapter)
            .filter(and_(Chapter.volume_id == volume.id, Chapter.order == chapter_index_in_volume))
            .first()
        )

    async def _node_6_load_memory(self, base_info: Dict[str, Any]) -> Dict[str, Any]:
        chapter_index = _normalize_positive_int(base_info.get("chapter_index"), 1)
        chapter_outline = _pick_first_object(base_info.get("chapter_outline"))
        short_window = self.config["short_term_window"]

        recent_chapters: List[Dict[str, Any]] = []
        for prev_no in range(max(1, chapter_index - short_window), chapter_index):
            prev_outline = self.db.query(ChapterOutline).filter(
                and_(
                    ChapterOutline.novel_id == self.novel_id,
                    ChapterOutline.chapter_number == prev_no,
                )
            ).first()
            prev_base = {
                "chapter_id": prev_outline.chapter_id if prev_outline else "",
                "volume_index": base_info.get("volume_index"),
                "chapter_index_in_volume": max(1, _normalize_positive_int(base_info.get("chapter_index_in_volume"), 1) - (chapter_index - prev_no)),
            }
            prev_entity = self._find_chapter_entity(prev_no, prev_base)
            recent_chapters.append(
                {
                    "chapter_number": prev_no,
                    "title": prev_entity.title if prev_entity else (prev_outline.title if prev_outline else f"第{prev_no}章"),
                    "content": prev_entity.content if prev_entity else "",
                    "outline_summary": prev_outline.summary if prev_outline else "",
                }
            )

        query_keywords = [
            str(chapter_outline.get("chapter_goal") or ""),
            str(chapter_outline.get("scene_and_time") or ""),
            str(chapter_outline.get("conflict_escalation") or ""),
            " ".join(_normalize_string_list(chapter_outline.get("characters"))),
        ]
        mid_query = " ".join([item for item in query_keywords if item]).strip() or f"第{chapter_index}章"

        vector_store = await get_vector_store()
        related_fragments = await vector_store.search_chapter_summaries(
            self.novel_id,
            mid_query,
            n_results=self.config["mid_term_top_k"],
        )
        related_fragment_payload = [
            {
                "chapter_id": _safe_object(item.get("metadata")).get("chapter_id"),
                "chapter_number": _safe_object(item.get("metadata")).get("chapter_number"),
                "title": _safe_object(item.get("metadata")).get("title"),
                "content": _trim_text(item.get("document"), 220),
                "distance": item.get("distance"),
            }
            for item in related_fragments
        ]

        open_threads = await self.memory_hub.get_open_plot_threads()
        foreshadowing_list = [
            {
                "id": item.id,
                "title": item.title,
                "description": item.description,
                "status": item.status,
                "importance": item.importance,
                "created_chapter_number": item.created_chapter_number,
            }
            for item in open_threads
        ]

        states = await self.memory_hub.get_character_states()
        character_states = [
            {
                "character_id": item.character_id,
                "state_type": item.state_type,
                "state_key": item.state_key,
                "state_value": item.state_value,
                "chapter_number": item.chapter_number,
            }
            for item in states[-80:]
        ]

        master = self.db.query(MasterOutline).filter(MasterOutline.novel_id == self.novel_id).first()
        canon = await self.memory_hub.get_canon(use_cache=False)
        long_term = self._build_long_term_context(master, canon)

        output = {
            "short_term": {"recent_chapters": recent_chapters},
            "mid_term": {
                "related_fragments": related_fragment_payload,
                "foreshadowing_list": foreshadowing_list,
                "character_states": character_states,
            },
            "long_term": long_term,
            "foreshadowing_to_plant": _normalize_string_list(chapter_outline.get("foreshadowing_to_plant")),
            "foreshadowing_to_trigger": _normalize_string_list(chapter_outline.get("foreshadowing_to_trigger")),
        }
        self._record_success(
            "chapter_memory_load",
            {
                "chapter_number": chapter_index,
                "short_term_window": short_window,
                "mid_term_top_k": self.config["mid_term_top_k"],
            },
            output,
        )
        return output

    def _build_position_guidance(self, position_tags: List[str]) -> str:
        lines: List[str] = []
        for tag in position_tags:
            guidance = POSITION_GUIDANCE_MAP.get(tag)
            if guidance:
                lines.append(f"- [{tag}] {guidance}")
        return "\n".join(lines) if lines else "- [default] 保持节奏推进、冲突递进和明确钩子。"

    async def _node_7_build_prompt(
        self,
        base_info: Dict[str, Any],
        position_info: Dict[str, Any],
        techniques_info: Dict[str, Any],
        materials_info: Dict[str, Any],
        style_info: Dict[str, Any],
        memory_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        chapter_outline = _pick_first_object(base_info.get("chapter_outline"))
        position_tags = _normalize_string_list(position_info.get("position_tags"))
        position_guidance = self._build_position_guidance(position_tags)

        techniques_lines = []
        for idx, item in enumerate(_safe_array(techniques_info.get("techniques"))[:8], start=1):
            techniques_lines.append(
                f"{idx}. ({item.get('source')}) {item.get('title') or item.get('tag')}: {item.get('content')}"
            )
        materials_lines = []
        for idx, item in enumerate(_safe_array(materials_info.get("materials"))[:8], start=1):
            materials_lines.append(
                f"{idx}. ({item.get('source')})[{item.get('type')}] {item.get('content')}"
            )
        recent_chapter_lines = []
        for item in _safe_array(_pick_first_object(memory_info.get("short_term")).get("recent_chapters")):
            recent_chapter_lines.append(
                f"- 第{item.get('chapter_number')}章《{item.get('title')}》：{_trim_text(item.get('outline_summary') or item.get('content'), 240)}"
            )

        related_fragment_lines = []
        for item in _safe_array(_pick_first_object(memory_info.get("mid_term")).get("related_fragments")):
            related_fragment_lines.append(
                f"- 第{item.get('chapter_number')}章片段：{item.get('content')}"
            )

        character_state_lines = []
        for item in _safe_array(_pick_first_object(memory_info.get("mid_term")).get("character_states"))[:30]:
            character_state_lines.append(
                f"- 角色{item.get('character_id')} {item.get('state_key')}={item.get('state_value')} (章{item.get('chapter_number')})"
            )

        foreshadow_lines = []
        for item in _safe_array(_pick_first_object(memory_info.get("mid_term")).get("foreshadowing_list"))[:20]:
            foreshadow_lines.append(
                f"- {item.get('id')} | {item.get('title')} | status={item.get('status')}"
            )

        long_term = _pick_first_object(memory_info.get("long_term"))
        worldview_core = _trim_text(json.dumps(long_term.get("worldview") or [], ensure_ascii=False), 1200)
        character_profiles = _trim_text(json.dumps(long_term.get("character_profiles") or [], ensure_ascii=False), 1200)
        forbidden_zones = "；".join(_normalize_string_list(long_term.get("narrative_forbidden_zones"))) or "无"
        core_theme = str(long_term.get("core_theme") or "").strip() or "待明确"

        dynamic_prompt = f"""
【写作风格指令】
{style_info.get("style_prompt")}

【位置标签】
{position_tags}

【位置写作重点】
{position_guidance}

【动态技巧】
{chr(10).join(techniques_lines) if techniques_lines else "无"}

【参考素材（仅借鉴手法，不可复用原文）】
{chr(10).join(materials_lines) if materials_lines else "无"}

【本章任务】
- 章节编号：{base_info.get("chapter_index")} / {base_info.get("total_chapters")}
- 分卷：第{base_info.get("volume_index")}卷，卷内第{base_info.get("chapter_index_in_volume")}章 / {base_info.get("volume_total_chapters")}
- 目标字数：{base_info.get("word_count_min")}~{base_info.get("word_count_max")}
- 章节标题：{chapter_outline.get("chapter_title")}
- 场景与时间：{chapter_outline.get("scene_and_time")}
- 出场人物：{chapter_outline.get("characters")}
- 本章目标：{chapter_outline.get("chapter_goal")}
- 主要动作：{chapter_outline.get("main_actions")}
- 冲突升级：{chapter_outline.get("conflict_escalation")}
- 转折：{chapter_outline.get("plot_twist")}
- 结果与代价：{chapter_outline.get("result_and_cost")}
- 情绪点：{chapter_outline.get("emotional_peak")}
- 结尾钩子：{chapter_outline.get("ending_hook")}
- 需埋伏笔：{memory_info.get("foreshadowing_to_plant") or ['无']}
- 需触发伏笔：{memory_info.get("foreshadowing_to_trigger") or ['无']}

【短期记忆】
{chr(10).join(recent_chapter_lines) if recent_chapter_lines else "首章或暂无前文"}

【中期记忆-相关片段】
{chr(10).join(related_fragment_lines) if related_fragment_lines else "无"}

【中期记忆-伏笔状态】
{chr(10).join(foreshadow_lines) if foreshadow_lines else "无"}

【中期记忆-角色状态】
{chr(10).join(character_state_lines) if character_state_lines else "无"}

【长期记忆】
- 核心主题：{core_theme}
- 叙事禁区：{forbidden_zones}
- 世界观核心：{worldview_core}
- 角色档案：{character_profiles}
""".strip()

        output = {
            "system_prompt": WRITER_SYSTEM_PROMPT,
            "user_prompt": dynamic_prompt,
            "position_guidance": position_guidance,
        }
        self._record_success(
            "chapter_prompt_build",
            {
                "style_prompt": style_info.get("style_prompt"),
                "position_tags": position_tags,
                "technique_count": len(_safe_array(techniques_info.get("techniques"))),
                "material_count": len(_safe_array(materials_info.get("materials"))),
            },
            output,
        )
        return output

    def _normalize_writer_meta(self, meta: Dict[str, Any], draft: str) -> Dict[str, Any]:
        normalized = dict(meta or {})
        normalized.setdefault("actual_word_count", _count_words_zh(draft))
        normalized.setdefault("hooks_included", True)
        normalized.setdefault("foreshadowing_triggered", [])
        normalized.setdefault("new_foreshadowing_added", [])
        normalized.setdefault("character_state_changes", [])
        normalized.setdefault("chapter_ending_summary", _trim_text(draft[-140:], 100))

        if not isinstance(normalized.get("actual_word_count"), int):
            normalized["actual_word_count"] = _count_words_zh(draft)
        if not isinstance(normalized.get("hooks_included"), bool):
            normalized["hooks_included"] = _normalize_bool(normalized.get("hooks_included"), True)
        if not isinstance(normalized.get("foreshadowing_triggered"), list):
            normalized["foreshadowing_triggered"] = _normalize_string_list(normalized.get("foreshadowing_triggered"))
        if not isinstance(normalized.get("new_foreshadowing_added"), list):
            normalized["new_foreshadowing_added"] = _normalize_string_list(normalized.get("new_foreshadowing_added"))
        if not isinstance(normalized.get("character_state_changes"), list):
            normalized["character_state_changes"] = []
        if not isinstance(normalized.get("chapter_ending_summary"), str):
            normalized["chapter_ending_summary"] = _trim_text(str(normalized.get("chapter_ending_summary") or ""), 100)
        return normalized

    async def _node_8_write(self, prompt_info: Dict[str, Any]) -> Dict[str, Any]:
        response = await llm_service.generate_response(
            user_input=str(prompt_info.get("user_prompt") or ""),
            system_prompt=str(prompt_info.get("system_prompt") or WRITER_SYSTEM_PROMPT),
            db=self.db,
            user_id=self.user_id,
        )
        raw_text = str(response or "").strip()
        draft, meta = _extract_meta_block(raw_text)
        normalized_meta = self._normalize_writer_meta(meta, draft)
        output = {
            "draft": draft,
            "meta": normalized_meta,
            "raw_output": raw_text,
        }
        self._record_success(
            "chapter_writer",
            {"prompt_preview": _trim_text(prompt_info.get("user_prompt"), 500)},
            {
                "draft_preview": _trim_text(draft, 300),
                "meta": normalized_meta,
            },
        )
        return output

    async def _node_9_review_optimize(
        self,
        draft_info: Dict[str, Any],
        base_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self.config["review_enabled"]:
            self._record_skipped("chapter_review_opt", "评阅开关关闭，直接进入后续节点", {"review_enabled": False})
            return {
                "draft": draft_info.get("draft", ""),
                "meta": draft_info.get("meta", {}),
                "review_report": {"skipped": True},
                "revision_applied": False,
            }

        chapter_outline = _pick_first_object(base_info.get("chapter_outline"))
        review_input = f"""
章节细纲：
{json.dumps(chapter_outline, ensure_ascii=False)}

正文草稿：
{draft_info.get("draft")}
""".strip()
        review_raw = await llm_service.generate_response(
            user_input=review_input,
            system_prompt=REVIEW_SYSTEM_PROMPT,
            db=self.db,
            user_id=self.user_id,
        )
        parsed = _extract_json_object(str(review_raw or "")) or {}
        total_score = max(0, min(_normalize_positive_int(parsed.get("total_score"), 75), 100))
        passed = bool(parsed.get("passed")) if "passed" in parsed else total_score >= self.config["review_threshold"]
        suggestions = _normalize_string_list(parsed.get("suggestions"))

        revised_draft = str(draft_info.get("draft") or "")
        revised_meta = dict(draft_info.get("meta") or {})
        revision_applied = False

        if not passed:
            revise_prompt = f"""
请根据以下修改建议对章节正文做一次定向修订，保持核心情节不变：
{json.dumps(suggestions, ensure_ascii=False)}

原正文：
{draft_info.get("draft")}
""".strip()
            revised_raw = await llm_service.generate_response(
                user_input=revise_prompt,
                system_prompt="你是小说修订编辑，只输出修订后的正文与 META 注释块。",
                db=self.db,
                user_id=self.user_id,
            )
            revised_draft, revised_meta_raw = _extract_meta_block(str(revised_raw or ""))
            revised_meta = self._normalize_writer_meta(
                revised_meta_raw if isinstance(revised_meta_raw, dict) else revised_meta,
                revised_draft,
            )
            revision_applied = True

        report = {
            "total_score": total_score,
            "passed": passed,
            "threshold": self.config["review_threshold"],
            "issues": _safe_array(parsed.get("issues")),
            "suggestions": suggestions,
        }
        output = {
            "draft": revised_draft,
            "meta": revised_meta,
            "review_report": report,
            "revision_applied": revision_applied,
        }
        self._record_success(
            "chapter_review_opt",
            {"review_enabled": True, "threshold": self.config["review_threshold"]},
            {
                "review_report": report,
                "revision_applied": revision_applied,
                "draft_preview": _trim_text(revised_draft, 300),
            },
            matched_branch="if" if passed else "else",
        )
        return output

    async def _node_10_humanize(
        self,
        reviewed_info: Dict[str, Any],
        style_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        base_draft = str(reviewed_info.get("draft") or "")
        style_profile = _pick_first_object(style_info.get("style_profile"))
        humanized, report = await humanize_text(
            base_draft,
            intensity=float(self.config["humanize_intensity"]),
            style_profile=style_profile or None,
            layers=["sentence", "vocabulary"],
        )
        final_text = humanized if humanized and len(humanized) >= max(120, int(len(base_draft) * 0.6)) else base_draft
        meta = self._normalize_writer_meta(_pick_first_object(reviewed_info.get("meta")), final_text)
        output = {
            "final_text": final_text,
            "meta": meta,
            "humanize_report": report,
        }
        self._record_success(
            "chapter_humanize",
            {"intensity": self.config["humanize_intensity"]},
            {
                "humanize_report": report,
                "final_preview": _trim_text(final_text, 300),
                "meta": meta,
            },
        )
        return output

    async def _node_11_update_memory(
        self,
        base_info: Dict[str, Any],
        final_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        chapter_outline = _pick_first_object(base_info.get("chapter_outline"))
        meta = _pick_first_object(final_info.get("meta"))
        chapter_title = str(chapter_outline.get("chapter_title") or f"第{self.chapter_number}章")
        ending_summary = str(meta.get("chapter_ending_summary") or "").strip()
        if not ending_summary:
            ending_summary = _trim_text(str(final_info.get("final_text") or "")[-160:], 100)

        vector_store = await get_vector_store()
        vector_chapter_id = str(base_info.get("chapter_id") or f"outline-{base_info.get('chapter_outline_id')}")
        await vector_store.add_chapter_summary(
            novel_id=self.novel_id,
            chapter_id=vector_chapter_id,
            chapter_number=self.chapter_number,
            title=chapter_title,
            summary=ending_summary,
            metadata={"source": "chapter_pipeline"},
        )

        triggered_ids = _normalize_string_list(meta.get("foreshadowing_triggered"))
        triggered_count = 0
        for thread_id in triggered_ids:
            try:
                await self.memory_hub.update_plot_thread_status(
                    thread_id=thread_id,
                    new_status=PlotThreadStatus.STRENGTHEN,
                    chapter_number=self.chapter_number,
                    note=f"章节{self.chapter_number}触发",
                )
                triggered_count += 1
            except Exception:
                continue

        added_foreshadowing = _normalize_string_list(meta.get("new_foreshadowing_added"))
        created_threads: List[str] = []
        for item in added_foreshadowing:
            if not item:
                continue
            try:
                created = await self.memory_hub.create_plot_thread(
                    title=_trim_text(item, 80),
                    description=_trim_text(item, 300),
                    setup_text=_trim_text(str(final_info.get("final_text") or ""), 120),
                    chapter_number=self.chapter_number,
                    chapter_id=str(base_info.get("chapter_id") or None),
                )
                created_threads.append(created.id)
            except Exception:
                continue

        state_changes = _safe_array(meta.get("character_state_changes"))
        state_updated = 0
        for item in state_changes:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            change = str(item.get("change") or "").strip()
            if not name or not change:
                continue
            character = self.db.query(Character).filter(
                and_(Character.novel_id == self.novel_id, Character.name == name)
            ).first()
            if not character:
                continue
            try:
                await self.memory_hub.update_character_state(
                    character_id=character.id,
                    state_type="narrative",
                    state_key="chapter_change",
                    state_value=change,
                    chapter_number=self.chapter_number,
                    reason=f"章节{self.chapter_number}写作完成同步",
                    chapter_id=str(base_info.get("chapter_id") or None),
                )
                state_updated += 1
            except Exception:
                continue

        output = {
            "chapter_ending_summary": ending_summary,
            "vector_written": True,
            "foreshadowing_triggered_count": triggered_count,
            "foreshadowing_created_count": len(created_threads),
            "character_state_updated_count": state_updated,
            "created_thread_ids": created_threads,
        }
        self._record_success(
            "chapter_memory_update",
            {
                "triggered": triggered_ids,
                "new_foreshadowing": added_foreshadowing,
                "character_state_changes": state_changes,
            },
            output,
        )
        return output

    def _ensure_volume(self, volume_index: int) -> Volume:
        existing = self.db.query(Volume).filter(
            and_(Volume.novel_id == self.novel_id, Volume.order == volume_index)
        ).first()
        if existing:
            return existing
        created = Volume(
            novel_id=self.novel_id,
            title=f"第{volume_index}卷",
            order=volume_index,
        )
        self.db.add(created)
        self.db.commit()
        self.db.refresh(created)
        return created

    async def _node_12_persist(
        self,
        base_info: Dict[str, Any],
        final_info: Dict[str, Any],
        memory_update_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        volume_index = _normalize_positive_int(base_info.get("volume_index"), 1)
        chapter_index_in_volume = _normalize_positive_int(base_info.get("chapter_index_in_volume"), 1)
        chapter_outline = _pick_first_object(base_info.get("chapter_outline"))
        final_text = str(final_info.get("final_text") or "")
        meta = _pick_first_object(final_info.get("meta"))
        title = str(chapter_outline.get("chapter_title") or f"第{self.chapter_number}章")

        volume = self._ensure_volume(volume_index)
        existing_chapter = self._find_chapter_entity(self.chapter_number, base_info)
        if existing_chapter:
            chapter = chapter_service.update_chapter(
                self.db,
                existing_chapter.id,
                ChapterUpdate(
                    title=title,
                    content=final_text,
                    order=chapter_index_in_volume,
                ),
            )
        else:
            chapter = chapter_service.create_chapter(
                self.db,
                ChapterCreate(
                    volume_id=volume.id,
                    title=title,
                    content=final_text,
                    summary=memory_update_info.get("chapter_ending_summary"),
                    order=chapter_index_in_volume,
                    content_hash=None,
                ),
            )

        chapter.summary = memory_update_info.get("chapter_ending_summary")
        chapter.status = "completed"
        chapter.pipeline_meta = {
            "chapter_pipeline": {
                "chapter_number": self.chapter_number,
                "meta": meta,
                "query": self.query,
                "updated_at": datetime.utcnow().isoformat(),
            }
        }
        chapter.last_generated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(chapter)

        outline_row = self.db.query(ChapterOutline).filter(
            and_(
                ChapterOutline.novel_id == self.novel_id,
                ChapterOutline.chapter_number == self.chapter_number,
            )
        ).first()
        if outline_row:
            outline_row.chapter_id = chapter.id
            outline_row.status = "completed"
            qa_result = _safe_object(outline_row.qa_result)
            qa_result["chapter_pipeline_meta"] = {
                "actual_word_count": _normalize_positive_int(meta.get("actual_word_count"), chapter.word_count),
                "hooks_included": _normalize_bool(meta.get("hooks_included"), True),
                "updated_at": datetime.utcnow().isoformat(),
            }
            outline_row.qa_result = qa_result
            self.db.commit()

        last_version_no = (
            self.db.query(func.max(ChapterVersion.version_no))
            .filter(ChapterVersion.chapter_id == chapter.id)
            .scalar()
            or 0
        )
        version_row = ChapterVersion(
            chapter_id=chapter.id,
            novel_id=self.novel_id,
            version_no=int(last_version_no) + 1,
            title=chapter.title,
            content=chapter.content,
            word_count=chapter.word_count,
            meta={
                "source": "chapter_pipeline",
                "chapter_number": self.chapter_number,
                "meta": meta,
                "node_summary": {
                    node_id: state.get("status")
                    for node_id, state in self.node_outputs.items()
                },
                "query": self.query,
            },
        )
        self.db.add(version_row)
        self.db.commit()
        self.db.refresh(version_row)

        output = {
            "chapter_id": chapter.id,
            "chapter_title": chapter.title,
            "status": chapter.status,
            "word_count": chapter.word_count,
            "version_snapshot": {
                "version_id": version_row.id,
                "version_no": version_row.version_no,
                "created_at": version_row.created_at.isoformat() if version_row.created_at else None,
            },
            "saved_to_editor": True,
        }
        self._record_success(
            "chapter_persist",
            {
                "volume_id": volume.id,
                "chapter_index_in_volume": chapter_index_in_volume,
                "chapter_outline_id": base_info.get("chapter_outline_id"),
            },
            output,
        )
        return output

    async def load_context(self) -> Dict[str, Any]:
        if not self.novel:
            self.novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
        if not self.novel:
            raise ValueError("Novel not found")
        base = await self._node_1_load_base_info()
        position = await self._node_2_position_tags(base)
        self._ensure_all_nodes_recorded()
        return {
            "novel": self._serialize_novel(self.novel),
            "chapter_base_info": base,
            "position": position,
            "node_outputs": self.node_outputs,
        }

    async def execute(self) -> Dict[str, Any]:
        if not self.query:
            raise ValueError("query is required")

        self.novel = self.db.query(Novel).filter(
            and_(Novel.id == self.novel_id, Novel.user_id == self.user_id)
        ).first()
        if not self.novel:
            self.novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
        if not self.novel:
            raise ValueError("Novel not found")

        node1 = await self._node_1_load_base_info()
        node2 = await self._node_2_position_tags(node1)
        node3 = await self._node_3_load_techniques(node1, node2)
        node4 = await self._node_4_load_materials(node1)
        node5 = await self._node_5_load_style()
        node6 = await self._node_6_load_memory(node1)
        node7 = await self._node_7_build_prompt(node1, node2, node3, node4, node5, node6)
        node8 = await self._node_8_write(node7)
        node9 = await self._node_9_review_optimize(node8, node1)
        node10 = await self._node_10_humanize(node9, node5)
        node11 = await self._node_11_update_memory(node1, node10)
        node12 = await self._node_12_persist(node1, node10, node11)

        self._ensure_all_nodes_recorded()
        return {
            "mode": "chapter_writing",
            "novel_id": self.novel_id,
            "chapter_number": self.chapter_number,
            "chapter_result": {
                "chapter_id": node12.get("chapter_id"),
                "chapter_title": node12.get("chapter_title"),
                "word_count": node12.get("word_count"),
                "status": node12.get("status"),
                "version_snapshot": node12.get("version_snapshot"),
                "meta": node10.get("meta"),
            },
            "node_outputs": self.node_outputs,
        }
