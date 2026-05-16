from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional, List, Tuple
from pydantic import BaseModel, Field
from app.core.database import get_db
from app.services.agent_service import agent_service
from app.services.stream_manager import stream_manager
from app.services.llm_service import llm_service, get_llm
from app.services.agent.tools import ALL_TOOLS
from app.services.novel_service import novel_service
from app.services.image_service import image_service
from app.services.chapter_pipeline_service import ChapterPipelineService
from app.services.outline_pipeline_service import OutlinePipelineService
from app.services.prompt_service import prompt_service
from app.services import character_service
from app.services import world_service
from app.core.context import current_user_id_ctx, current_novel_id_ctx
from app.schemas.agent_workflow import TaskCreateRequest, TaskStatusResponse, HumanInputRequest
from app.schemas.character import CharacterCreate
from app.schemas.world import WorldCategoryCreate, WorldEntryCreate, WorldEntryUpdate
from app.models.novel import Novel as NovelModel
from app.models.relationship import Relationship as RelationshipModel
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
import asyncio
import json
import re

from app.core.security import get_current_active_user
from app.models.user import User

router = APIRouter(prefix="/agent/tasks", tags=["Agent Workflow"])


INTENT_KEY_TO_META = {
    "novel_init": {"id": 1, "name": "立项与初始化"},
    "character_mgmt": {"id": 2, "name": "角色创建与维护"},
    "world_building": {"id": 3, "name": "世界观构建与维护"},
    "outline_pipeline": {"id": 4, "name": "大纲体系创建与优化"},
    "chapter_writing": {"id": 5, "name": "章节创作"},
    "other": {"id": 6, "name": "其他意图"},
}

INTENT_DEPENDENCY_ORDER = [
    "novel_init",
    "world_building",
    "character_mgmt",
    "outline_pipeline",
    "chapter_writing",
]
INTENT_PARENT_MAP = {
    "world_building": "novel_init",
    "character_mgmt": "world_building",
    "outline_pipeline": "character_mgmt",
    "chapter_writing": "outline_pipeline",
}
INTENT_PRIORITY_INDEX = {key: index for index, key in enumerate(INTENT_DEPENDENCY_ORDER)}
INTENT_MULTI_KEYWORDS = {
    "novel_init": ["立项", "新小说", "创建小说", "开新书", "开一本", "书名", "题材", "目标字数", "小说简介"],
    "world_building": ["世界观", "设定", "规则", "体系", "势力", "地理", "历史"],
    "character_mgmt": ["角色", "人设", "人物关系", "角色弧光", "角色卡", "人物"],
    "outline_pipeline": ["大纲", "总纲", "卷纲", "章纲", "细纲"],
    "chapter_writing": ["写章节", "写正文", "写第", "续写", "重写", "扩写", "缩写", "改写", "润色正文", "生成正文"],
}

OUTLINE_HIERARCHY_MARKERS = [
    "大纲",
    "总纲",
    "分卷大纲",
    "卷纲",
    "章纲",
    "细纲",
    "章节细纲",
]

CHAPTER_WRITING_ACTION_MARKERS = [
    "写章节",
    "写正文",
    "写第",
    "续写",
    "重写",
    "扩写",
    "缩写",
    "改写",
    "润色正文",
    "生成正文",
]


INTRODUCER_ALLOWED_TOOL_NAMES = {
    "list_novels_tool",
    "get_novel_info_tool",
    "list_volumes_tool",
    "list_chapters_tool",
    "get_chapter_content_tool",
    "list_characters_tool",
    "get_world_setting_tool",
    "search_world_entries_tool",
    "list_world_locations_tool",
    "list_author_styles_tool",
    "get_author_style_details_tool",
    "list_inspirations_tool",
    "get_novel_statistics_tool",
    "list_plot_threads_tool",
    "get_plot_thread_context_tool",
    "get_foreshadow_checklist_tool",
    "get_plot_thread_report_tool",
    "get_master_outline_tool",
    "list_volume_outlines_tool",
    "get_creation_progress_tool",
    "check_writing_readiness_tool",
    "web_search_tool",
    "tvly_web_search_tool",
}

WORLD_EXPERT_TOOL_NAMES = [
    "list_world_categories_tool",
    "get_world_setting_tool",
    "create_world_category_tool",
    "delete_world_category_tool",
    "create_world_entry_tool",
    "update_world_entry_tool",
    "delete_world_entry_tool",
    "search_world_entries_tool",
    "tvly_web_search_tool",
    "web_search_tool",
]

CHARACTER_EXPERT_TOOL_NAMES = [
    "list_characters_tool",
    "create_character_tool",
    "update_character_tool",
    "delete_character_tool",
    "list_character_relationships_tool",
    "create_character_relationship_tool",
    "update_character_relationship_tool",
    "delete_character_relationship_tool",
    "get_novel_info_tool",
    "get_world_setting_tool",
    "tvly_web_search_tool",
    "web_search_tool",
    "generate_character_avatar_tool",
]


class IntentRecognizeRequest(BaseModel):
    query: str = Field(..., min_length=1, description="用户输入文本")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选的历史对话上下文")


class NovelIntroducerRequest(BaseModel):
    query: str = Field(..., min_length=1, description="用户咨询问题")
    novel_id: Optional[str] = Field(default=None, description="可选：当前小说ID")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选的历史对话上下文")


class NovelInitCompletenessRequest(BaseModel):
    query: str = Field(..., min_length=1, description="用户原始输入")
    slots: Optional[Dict[str, Any]] = Field(default=None, description="来自意图识别的初始槽位")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")


class NovelInitAutofillRequest(BaseModel):
    query: str = Field(..., min_length=1, description="用户原始输入")
    slots: Optional[Dict[str, Any]] = Field(default=None, description="当前槽位")
    required_fields: Optional[List[Dict[str, Any]]] = Field(default=None, description="待补全字段定义")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")


class NovelInitExecuteRequest(BaseModel):
    query: str = Field(..., min_length=1, description="用户原始输入")
    slots: Optional[Dict[str, Any]] = Field(default=None, description="最终初始化槽位")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")
    generate_cover: bool = Field(default=True, description="是否生成封面")


class WorldDesignerRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    query: str = Field(..., min_length=1, description="用户指令")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")


class WorldOptimizerRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    query: str = Field(..., min_length=1, description="用户指令")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")


class CharacterDesignerRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    query: str = Field(..., min_length=1, description="用户指令")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")


class CharacterOptimizerRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    query: str = Field(..., min_length=1, description="用户优化指令")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")


class OutlinePipelineExecuteRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    query: str = Field(..., min_length=1, description="用户输入指令")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")
    max_loop: int = Field(default=50, ge=1, le=100, description="循环上限")
    route_level: Optional[str] = Field(default=None, description="大纲生成层级：master/volume/chapter")


class OutlinePipelineContextRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")


class ChapterPipelineContextRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    chapter_number: int = Field(default=1, ge=1, description="章节号")


class ChapterPipelineExecuteRequest(BaseModel):
    novel_id: str = Field(..., min_length=1, description="小说ID")
    query: str = Field(..., min_length=1, description="章节创作指令")
    chapter_number: int = Field(default=1, ge=1, description="章节号")
    conversation_history: Optional[List[str]] = Field(default=None, description="可选历史对话")
    config: Optional[Dict[str, Any]] = Field(default=None, description="章节流水线配置")


NOVEL_INIT_REQUIRED_KEYS = ["novel_title", "synopsis", "genres", "selling_points", "target_word_count"]


def _normalize_string_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [seg.strip() for seg in re.split(r"[，,、;；/]", value) if seg.strip()]
    return []


def _normalize_positive_int(value: Any, fallback: Optional[int] = None) -> Optional[int]:
    try:
        num = int(value)
        if num > 0:
            return num
    except Exception:
        pass
    return fallback


def _normalize_novel_init_slots(slots: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    raw = slots if isinstance(slots, dict) else {}
    normalized = {
        "novel_title": str(raw.get("novel_title") or "").strip(),
        "genres": _normalize_string_list(raw.get("genres")),
        "selling_points": _normalize_string_list(raw.get("selling_points")),
        "target_word_count": _normalize_positive_int(raw.get("target_word_count"), None),
        "status": str(raw.get("status") or "连载中").strip() or "连载中",
        "synopsis": str(raw.get("synopsis") or "").strip(),
        "cover_prompt": str(raw.get("cover_prompt") or "").strip(),
    }
    return normalized


def _build_required_fields_from_slots(slots: Dict[str, Any], missing_keys: List[str]) -> List[Dict[str, Any]]:
    mapping = {
        "novel_title": {
            "label": "书名",
            "type": "text",
            "placeholder": "请输入小说书名",
        },
        "synopsis": {
            "label": "小说简介",
            "type": "text",
            "placeholder": "请输入小说简介（建议 80-260 字）",
        },
        "genres": {
            "label": "题材",
            "type": "text",
            "placeholder": "请输入题材，可用逗号分隔（如：玄幻,热血）",
        },
        "selling_points": {
            "label": "卖点",
            "type": "text",
            "placeholder": "请输入核心卖点，可用逗号分隔",
        },
        "target_word_count": {
            "label": "目标字数",
            "type": "number",
            "placeholder": "请输入目标字数（正整数）",
        },
    }
    required_fields: List[Dict[str, Any]] = []
    for key in missing_keys:
        if key not in mapping:
            continue
        current_value = slots.get(key)
        if isinstance(current_value, list):
            value = "，".join([str(item) for item in current_value if str(item).strip()])
        else:
            value = "" if current_value is None else str(current_value)
        required_fields.append({
            "key": key,
            "label": mapping[key]["label"],
            "required": True,
            "type": mapping[key]["type"],
            "placeholder": mapping[key]["placeholder"],
            "value": value,
        })
    return required_fields


def _serialize_novel(novel: NovelModel) -> Dict[str, Any]:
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


def _serialize_world_context(db: Session, novel_id: str) -> Dict[str, Any]:
    categories = world_service.get_categories_by_novel(db, novel_id)
    entries = world_service.get_entries_by_novel(db, novel_id)
    relations = world_service.get_relations_by_novel(db, novel_id)
    return {
        "categories": [
            {
                "id": c.id,
                "name": c.name,
                "icon": c.icon,
                "sort_order": c.sort_order,
                "is_preset": c.is_preset,
            }
            for c in categories
        ],
        "entries": [
            {
                "id": e.id,
                "category_id": e.category_id,
                "name": e.name,
                "description": e.description,
                "tags": e.tags or [],
            }
            for e in entries
        ],
        "relations": relations,
    }


def _get_novel_character_names(db: Session, novel_id: str) -> List[str]:
    try:
        items, _ = character_service.get_characters_by_novel(db, novel_id, skip=0, limit=300)
    except Exception:
        return []
    names = []
    seen = set()
    for item in items or []:
        name = str(getattr(item, "name", "") or "").strip()
        if not name:
            continue
        if name in seen:
            continue
        seen.add(name)
        names.append(name)
    return names


def _sanitize_text_without_character_names(text: str, character_names: List[str], fallback: str = "") -> str:
    result = str(text or "").strip()
    for name in character_names:
        if not name:
            continue
        result = result.replace(name, "关键角色")
    result = re.sub(r"\s+", " ", result).strip()
    return result or fallback


def _sanitize_world_operations_without_character_names(
    operations: List[Dict[str, Any]],
    character_names: List[str],
) -> List[Dict[str, Any]]:
    if not character_names:
        return operations

    sanitized: List[Dict[str, Any]] = []
    for index, op in enumerate(operations):
        if not isinstance(op, dict):
            continue
        current = dict(op)
        for key in ["category_name", "category", "entry_name", "name", "description"]:
            if key in current and isinstance(current[key], str):
                fallback = f"世界观设定{index + 1}" if key in {"entry_name", "name"} else ""
                current[key] = _sanitize_text_without_character_names(current[key], character_names, fallback=fallback)
        if isinstance(current.get("tags"), list):
            current["tags"] = [
                _sanitize_text_without_character_names(str(tag), character_names)
                for tag in current["tags"]
                if _sanitize_text_without_character_names(str(tag), character_names)
            ]
        sanitized.append(current)
    return sanitized


WORLD_CATEGORY_ALIAS_MAP = world_service.WORLD_CATEGORY_ALIAS_MAP
WORLD_CATEGORY_ICON_MAP = world_service.WORLD_CATEGORY_ICON_MAP


def _normalize_category_key(text: str) -> str:
    return world_service.normalize_category_key(text)


def _canonicalize_category_name(name: str) -> str:
    return world_service.canonicalize_category_name(name)


def _get_or_create_world_category(db: Session, novel_id: str, name: str, icon: Optional[str] = None):
    category_name = _canonicalize_category_name(name)
    if not category_name:
        return None

    existing = world_service.get_category_by_name(db, novel_id, category_name)
    if existing:
        return existing

    existing_categories = world_service.get_categories_by_novel(db, novel_id)

    final_icon = icon or WORLD_CATEGORY_ICON_MAP.get(category_name) or "custom"
    return world_service.create_category(
        db,
        WorldCategoryCreate(
            novel_id=novel_id,
            name=category_name,
            icon=final_icon,
            sort_order=max(100, len(existing_categories) + 1),
        ),
    )


def _apply_world_operations(
    db: Session,
    novel_id: str,
    operations: List[Dict[str, Any]],
    *,
    max_ops: int = 16,
) -> List[Dict[str, Any]]:
    categories = world_service.get_categories_by_novel(db, novel_id)
    category_map = {_normalize_category_key(_canonicalize_category_name(c.name or "")): c for c in categories}
    entries = world_service.get_entries_by_novel(db, novel_id)
    entry_map = {(e.name or "").strip().lower(): e for e in entries}
    applied_ops: List[Dict[str, Any]] = []

    for op in operations[:max_ops]:
        if not isinstance(op, dict):
            continue
        action = str(op.get("action") or "").strip().lower()
        category_name = _canonicalize_category_name(str(op.get("category_name") or op.get("category") or "").strip())
        entry_name = str(op.get("entry_name") or op.get("name") or "").strip()

        if action in {"create_category", "ensure_category"}:
            category = _get_or_create_world_category(db, novel_id, category_name, str(op.get("icon") or "").strip() or None)
            if category:
                category_map[_normalize_category_key(_canonicalize_category_name(category.name or ""))] = category
                applied_ops.append({"action": "ensure_category", "category": category.name})
            continue

        if action == "delete_category":
            if not category_name:
                continue
            categories_to_delete = world_service.get_categories_by_name(db, novel_id, category_name)
            if not categories_to_delete:
                continue
            keep_category = None
            if len(categories_to_delete) > 1:
                keep_category = world_service.choose_primary_category(categories_to_delete)
            deleted_any = False
            for category in categories_to_delete:
                if keep_category and category.id == keep_category.id:
                    continue
                merge_stats = {"moved": 0, "merged": 0}
                if keep_category:
                    merge_stats = world_service.merge_category_entries(db, category.id, keep_category.id)
                deleted = world_service.delete_category(db, category.id)
                if deleted:
                    deleted_any = True
                    category_map.pop(_normalize_category_key(_canonicalize_category_name(deleted.name or "")), None)
                    applied_ops.append({
                        "action": "delete_category",
                        "category": deleted.name,
                        "category_id": deleted.id,
                        "keep_category": keep_category.name if keep_category else None,
                        "keep_category_id": keep_category.id if keep_category else None,
                        "moved_entries": merge_stats.get("moved", 0),
                        "merged_entries": merge_stats.get("merged", 0),
                    })
            if not deleted_any:
                applied_ops.append({"action": "skip_delete_category", "category": category_name, "reason": "not_deleted"})
            continue

        if action in {"upsert_entry", "create_entry", "update_entry"}:
            if not category_name:
                category_name = "规则法则"
            category_key = _normalize_category_key(category_name)
            category = category_map.get(category_key)
            if not category:
                category = _get_or_create_world_category(db, novel_id, category_name, str(op.get("icon") or "").strip() or None)
                if category:
                    category_map[category_key] = category
            if not category or not entry_name:
                continue

            existing_entry = entry_map.get(entry_name.lower())
            description = str(op.get("description") or "").strip()
            tags = [str(t).strip() for t in (op.get("tags") or []) if str(t).strip()]

            if existing_entry:
                updated = world_service.update_entry(
                    db,
                    existing_entry.id,
                    WorldEntryUpdate(
                        description=description or existing_entry.description,
                        tags=tags or existing_entry.tags,
                    ),
                )
                if updated:
                    entry_map[entry_name.lower()] = updated
                    applied_ops.append({"action": "update_entry", "name": updated.name, "category": category.name})
            else:
                created = world_service.create_entry(
                    db,
                    WorldEntryCreate(
                        category_id=category.id,
                        name=entry_name,
                        description=description,
                        tags=tags,
                    ),
                )
                entry_map[entry_name.lower()] = created
                applied_ops.append({"action": "create_entry", "name": created.name, "category": category.name})
            continue

        if action == "delete_entry":
            target_name = str(op.get("entry_name") or op.get("name") or "").strip().lower()
            raw_target_name = str(op.get("entry_name") or op.get("name") or "").strip()
            matched_categories = world_service.get_categories_by_name(db, novel_id, raw_target_name) if raw_target_name else []
            if matched_categories and not bool(op.get("force_entry")):
                keep_category = None
                if len(matched_categories) > 1:
                    keep_category = world_service.choose_primary_category(matched_categories)
                deleted_any = False
                for category in matched_categories:
                    if keep_category and category.id == keep_category.id:
                        continue
                    merge_stats = {"moved": 0, "merged": 0}
                    if keep_category:
                        merge_stats = world_service.merge_category_entries(db, category.id, keep_category.id)
                    deleted = world_service.delete_category(db, category.id)
                    if deleted:
                        deleted_any = True
                        applied_ops.append({
                            "action": "delete_category",
                            "category": deleted.name,
                            "category_id": deleted.id,
                            "redirected_from": "delete_entry",
                            "keep_category": keep_category.name if keep_category else None,
                            "keep_category_id": keep_category.id if keep_category else None,
                            "moved_entries": merge_stats.get("moved", 0),
                            "merged_entries": merge_stats.get("merged", 0),
                        })
                if deleted_any:
                    continue

            target_entry = entry_map.get(target_name)
            if not target_entry:
                continue
            deleted = world_service.delete_entry(db, target_entry.id)
            if deleted:
                entry_map.pop(target_name, None)
                applied_ops.append({"action": "delete_entry", "name": deleted.name})

    dedupe_actions = world_service.deduplicate_categories(db, novel_id)
    applied_ops.extend(dedupe_actions)
    return applied_ops


def _extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None

    # 1) direct json
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass

    # 2) fenced block json
    fence = re.search(r"```json\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if fence:
        block = fence.group(1)
        try:
            obj = json.loads(block)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

    # 3) first object
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        snippet = match.group(0)
        try:
            obj = json.loads(snippet)
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None

    return None


def _map_world_action_to_tool(action: str) -> str:
    key = str(action or "").strip().lower()
    mapping = {
        "ensure_category": "create_world_category_tool",
        "create_category": "create_world_category_tool",
        "delete_category": "delete_world_category_tool",
        "skip_delete_category": "delete_world_category_tool",
        "dedupe_delete_category": "delete_world_category_tool",
        "create_entry": "create_world_entry_tool",
        "upsert_entry": "create_world_entry_tool",
        "update_entry": "update_world_entry_tool",
        "delete_entry": "delete_world_entry_tool",
    }
    return mapping.get(key, "get_world_setting_tool")


def _chunk_text(text: str, size: int = 24) -> List[str]:
    value = str(text or "")
    if not value:
        return []
    return [value[i:i + size] for i in range(0, len(value), size)]


def _build_world_agent_summary(agent_name: str, result: Dict[str, Any]) -> str:
    parsed_summary = str(result.get("summary") or "").strip()
    applied_ops = result.get("applied_operations") if isinstance(result.get("applied_operations"), list) else []
    complexity_profile = result.get("complexity_profile") if isinstance(result.get("complexity_profile"), dict) else {}
    distribution_profile = result.get("distribution_profile") if isinstance(result.get("distribution_profile"), dict) else {}
    lines = [f"{agent_name}执行完成。"]
    if complexity_profile:
        lines.append(
            f"复杂度目标：{complexity_profile.get('level', '未知')} "
            f"(分类≥{complexity_profile.get('target_categories', 0)}，条目≥{complexity_profile.get('target_entries', 0)})。"
        )
    distribution_plan = distribution_profile.get("target_entries_by_category") if isinstance(distribution_profile, dict) else {}
    if isinstance(distribution_plan, dict) and distribution_plan:
        ranking = sorted(distribution_plan.items(), key=lambda item: int(item[1] or 0), reverse=True)
        lines.append("分类侧重点配比：" + "；".join([f"{name}{count}条" for name, count in ranking[:6]]) + "。")
    if parsed_summary:
        lines.append(f"摘要：{parsed_summary}")
    if applied_ops:
        lines.append("本次执行动作：")
        for op in applied_ops[:12]:
            action = str(op.get("action") or "").strip()
            category = str(op.get("category") or "").strip()
            name = str(op.get("name") or op.get("entry_name") or "").strip()
            details = " / ".join([part for part in [category, name] if part])
            lines.append(f"- {action}{f'（{details}）' if details else ''}")
    world_result = result.get("world_result") if isinstance(result.get("world_result"), dict) else {}
    category_count = len(world_result.get("categories") or [])
    entry_count = len(world_result.get("entries") or [])
    lines.append(f"当前世界观：分类 {category_count}，条目 {entry_count}。")
    return "\n".join(lines)


WORLD_COMPLEXITY_CATEGORY_ORDER = [
    "时代背景",
    "地理位置",
    "势力组织",
    "规则法则",
    "力量体系",
    "历史事件",
    "文化习俗",
    "种族物种",
]


def _contains_any(text: str, keywords: List[str]) -> bool:
    value = str(text or "").lower()
    return any(keyword in value for keyword in keywords)


def _build_world_complexity_profile(expected_word_count: Any) -> Dict[str, Any]:
    words = _normalize_positive_int(expected_word_count, 0) or 0
    if words >= 1_000_000:
        level = "史诗级"
        target_categories = 8
        target_entries = 28
    elif words >= 600_000:
        level = "超长篇"
        target_categories = 7
        target_entries = 22
    elif words >= 300_000:
        level = "长篇"
        target_categories = 6
        target_entries = 16
    elif words >= 150_000:
        level = "中长篇"
        target_categories = 5
        target_entries = 12
    else:
        level = "中短篇"
        target_categories = 4
        target_entries = 8

    suggested_per_category = (target_entries + target_categories - 1) // target_categories
    return {
        "expected_word_count": words,
        "level": level,
        "target_categories": target_categories,
        "target_entries": target_entries,
        "suggested_entries_per_category": suggested_per_category,
        "category_order": WORLD_COMPLEXITY_CATEGORY_ORDER,
    }


def _build_world_design_distribution_profile(
    novel_basic: Dict[str, Any],
    query: str,
    existing_categories: List[Dict[str, Any]],
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    # Default non-uniform prior: even in neutral cases, categories should not be perfectly equal.
    category_weights: Dict[str, float] = {
        "时代背景": 0.95,
        "地理位置": 1.0,
        "势力组织": 1.25,
        "规则法则": 1.2,
        "力量体系": 1.05,
        "历史事件": 1.1,
        "文化习俗": 0.9,
        "种族物种": 0.85,
    }

    genres = novel_basic.get("genres")
    if isinstance(genres, list):
        genre_text = " ".join([str(item) for item in genres if str(item).strip()])
    else:
        genre_text = str(genres or "")
    query_text = str(query or "")
    combined_text = f"{genre_text} {query_text}".lower()

    def bump(keys: List[str], delta: float):
        for key in keys:
            if key in category_weights:
                category_weights[key] += delta

    if _contains_any(combined_text, ["玄幻", "仙侠", "奇幻", "修真", "魔法", "异能"]):
        bump(["力量体系", "规则法则"], 1.8)
        bump(["势力组织"], 1.4)
        bump(["种族物种", "历史事件"], 0.9)
    if _contains_any(combined_text, ["科幻", "赛博", "机甲", "星际", "太空", "未来"]):
        bump(["规则法则", "力量体系"], 1.6)
        bump(["地理位置", "势力组织"], 1.1)
        bump(["历史事件"], 0.8)
    if _contains_any(combined_text, ["历史", "古代", "朝堂", "宫廷", "架空历史"]):
        bump(["时代背景", "历史事件"], 1.8)
        bump(["势力组织", "文化习俗"], 1.2)
    if _contains_any(combined_text, ["都市", "现代", "现实", "商战", "职场", "刑侦"]):
        bump(["势力组织"], 1.6)
        bump(["规则法则", "地理位置", "文化习俗"], 1.0)
        bump(["历史事件"], 0.5)
    if _contains_any(combined_text, ["悬疑", "推理", "谍战", "阴谋"]):
        bump(["规则法则", "势力组织"], 1.3)
        bump(["历史事件"], 0.9)
    if _contains_any(combined_text, ["末世", "灾变", "废土", "生存"]):
        bump(["地理位置", "规则法则", "势力组织"], 1.4)
        bump(["历史事件"], 1.0)

    # Query-level focus preferences
    if _contains_any(query_text, ["阵营", "势力", "组织", "宗门", "家族", "帮派", "集团"]):
        bump(["势力组织"], 2.0)
    if _contains_any(query_text, ["规则", "法则", "禁忌", "代价", "限制", "边界"]):
        bump(["规则法则"], 2.0)
    if _contains_any(query_text, ["力量", "修炼", "等级", "能力", "科技树", "职业体系"]):
        bump(["力量体系"], 1.8)
    if _contains_any(query_text, ["历史", "传说", "神话", "旧事", "前朝"]):
        bump(["历史事件", "时代背景"], 1.6)
    if _contains_any(query_text, ["地理", "地图", "疆域", "城邦", "国家", "区域"]):
        bump(["地理位置"], 1.6)
    if _contains_any(query_text, ["文化", "宗教", "习俗", "语言", "节日"]):
        bump(["文化习俗"], 1.6)
    if _contains_any(query_text, ["种族", "物种", "生物", "族群"]):
        bump(["种族物种"], 1.5)

    # Keep continuity with current world focus: categories with more existing entries get a slight weight boost.
    for category in existing_categories:
        name = _canonicalize_category_name(str((category or {}).get("name") or "").strip())
        if not name or name not in category_weights:
            continue
        entry_count = int((category or {}).get("entry_count") or 0)
        if entry_count > 0:
            category_weights[name] += min(1.0, entry_count / 10.0)

    target_categories = max(1, int(profile.get("target_categories") or 1))
    ordered_candidates = sorted(
        WORLD_COMPLEXITY_CATEGORY_ORDER,
        key=lambda key: (-float(category_weights.get(key, 0.0)), WORLD_COMPLEXITY_CATEGORY_ORDER.index(key)),
    )
    selected_categories = ordered_candidates[:target_categories]
    if not selected_categories:
        selected_categories = ["规则法则"]

    target_entries = max(1, int(profile.get("target_entries") or len(selected_categories)))
    selected_weight_sum = sum(float(category_weights.get(name, 1.0)) for name in selected_categories) or 1.0

    target_entries_by_category: Dict[str, int] = {}
    remainders: List[Tuple[str, float]] = []
    assigned_total = 0
    for name in selected_categories:
        raw_quota = target_entries * float(category_weights.get(name, 1.0)) / selected_weight_sum
        assigned = max(1, int(raw_quota))
        target_entries_by_category[name] = assigned
        remainders.append((name, raw_quota - int(raw_quota)))
        assigned_total += assigned

    while assigned_total > target_entries:
        # Reduce low-priority categories first, but keep at least one entry.
        reduced = False
        for name in reversed([item[0] for item in sorted(remainders, key=lambda item: item[1])]):
            if target_entries_by_category.get(name, 1) > 1:
                target_entries_by_category[name] -= 1
                assigned_total -= 1
                reduced = True
                if assigned_total <= target_entries:
                    break
        if not reduced:
            break

    while assigned_total < target_entries:
        for name, _ in sorted(remainders, key=lambda item: item[1], reverse=True):
            target_entries_by_category[name] = target_entries_by_category.get(name, 0) + 1
            assigned_total += 1
            if assigned_total >= target_entries:
                break

    return {
        "selected_categories": selected_categories,
        "category_weights": {name: round(float(category_weights.get(name, 1.0)), 3) for name in selected_categories},
        "target_entries_by_category": target_entries_by_category,
    }


def _ensure_world_design_complexity_operations(
    operations: List[Dict[str, Any]],
    existing_categories: List[Dict[str, Any]],
    profile: Dict[str, Any],
    distribution_profile: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    normalized_ops = [dict(op) for op in operations if isinstance(op, dict)]
    target_categories = int(profile.get("target_categories") or 0)
    target_entries = int(profile.get("target_entries") or 0)
    if target_categories <= 0 or target_entries <= 0:
        return normalized_ops

    selected_categories = []
    category_weights: Dict[str, float] = {}
    target_entries_by_category: Dict[str, int] = {}
    if isinstance(distribution_profile, dict):
        selected_categories = [
            _canonicalize_category_name(str(name or "").strip())
            for name in (distribution_profile.get("selected_categories") or [])
        ]
        selected_categories = [name for name in selected_categories if name]
        category_weights = {
            _canonicalize_category_name(str(name or "").strip()): float(weight or 1.0)
            for name, weight in (distribution_profile.get("category_weights") or {}).items()
            if _canonicalize_category_name(str(name or "").strip())
        }
        target_entries_by_category = {
            _canonicalize_category_name(str(name or "").strip()): int(count or 0)
            for name, count in (distribution_profile.get("target_entries_by_category") or {}).items()
            if _canonicalize_category_name(str(name or "").strip())
        }
    if not selected_categories:
        selected_categories = WORLD_COMPLEXITY_CATEGORY_ORDER[:target_categories]
    selected_categories = selected_categories[:target_categories] or ["规则法则"]

    existing_entry_count_by_category: Dict[str, int] = {}
    existing_category_names = set()
    for category in existing_categories:
        name = _canonicalize_category_name(str((category or {}).get("name") or "").strip())
        if not name:
            continue
        existing_category_names.add(name)
        existing_entry_count_by_category[name] = int((category or {}).get("entry_count") or 0)

    for category_name in selected_categories:
        if category_name not in existing_category_names:
            normalized_ops.append({
                "action": "ensure_category",
                "category_name": category_name,
            })
            existing_category_names.add(category_name)

    existing_entry_names = set()
    planned_entry_count_by_category: Dict[str, int] = {}
    planned_add_like_count = 0
    for op in normalized_ops:
        action = str(op.get("action") or "").strip().lower()
        if action in {"upsert_entry", "create_entry", "update_entry"}:
            category_name = _canonicalize_category_name(
                str(op.get("category_name") or op.get("category") or "").strip()
            )
            if category_name:
                planned_entry_count_by_category[category_name] = planned_entry_count_by_category.get(category_name, 0) + 1
            entry_name = str(op.get("entry_name") or op.get("name") or "").strip().lower()
            if entry_name:
                existing_entry_names.add(entry_name)
            if action in {"upsert_entry", "create_entry"}:
                planned_add_like_count += 1

    current_total_entries = sum(existing_entry_count_by_category.values()) + planned_add_like_count
    missing_entry_count = max(0, target_entries - current_total_entries)
    if missing_entry_count <= 0:
        return normalized_ops

    level = str(profile.get("level") or "长篇")
    current_entry_by_category: Dict[str, int] = {}
    for category_name in selected_categories:
        current_entry_by_category[category_name] = (
            existing_entry_count_by_category.get(category_name, 0)
            + planned_entry_count_by_category.get(category_name, 0)
        )

    def pick_next_category() -> str:
        ranked = []
        for category_name in selected_categories:
            target_for_cat = target_entries_by_category.get(category_name, 1)
            current_for_cat = current_entry_by_category.get(category_name, 0)
            deficit = target_for_cat - current_for_cat
            weight = float(category_weights.get(category_name, 1.0))
            ranked.append((category_name, deficit, weight))
        ranked.sort(key=lambda item: (item[1], item[2]), reverse=True)
        if ranked and ranked[0][1] > 0:
            return ranked[0][0]
        ranked.sort(key=lambda item: item[2], reverse=True)
        return ranked[0][0] if ranked else "规则法则"

    for idx in range(missing_entry_count):
        category_name = pick_next_category()
        current_entry_by_category[category_name] = current_entry_by_category.get(category_name, 0) + 1
        base_entry_name = f"{category_name}扩展设定{idx + 1}"
        entry_name = base_entry_name
        suffix = 2
        while entry_name.lower() in existing_entry_names:
            entry_name = f"{base_entry_name}-{suffix}"
            suffix += 1
        existing_entry_names.add(entry_name.lower())

        normalized_ops.append({
            "action": "upsert_entry",
            "category_name": category_name,
            "entry_name": entry_name,
            "description": f"面向{level}体量创作补充的关键设定，要求可直接驱动冲突升级与长线伏笔回收。",
            "tags": ["复杂度扩展", "剧情驱动", "长线伏笔"],
        })

    return normalized_ops


def _serialize_character_context(db: Session, novel_id: str) -> Dict[str, Any]:
    characters, total = character_service.get_characters_by_novel(db, novel_id, skip=0, limit=500)
    allowed_factions = character_service.get_allowed_factions(db, novel_id)
    char_ids = [item.id for item in characters]
    char_name_map = {item.id: item.name for item in characters}

    relationships: List[RelationshipModel] = []
    if char_ids:
        relationships = db.query(RelationshipModel).filter(
            RelationshipModel.source_character_id.in_(char_ids),
            RelationshipModel.target_character_id.in_(char_ids),
        ).all()

    world_entries = world_service.get_entries_by_novel(db, novel_id)
    world_association_count: Dict[str, int] = {char_id: 0 for char_id in char_ids}
    world_associations: List[Dict[str, Any]] = []
    for entry in world_entries:
        related_items = entry.related_characters if isinstance(entry.related_characters, list) else []
        for item in related_items:
            if isinstance(item, dict):
                related_char_id = str(item.get("id") or "").strip()
                related_name = str(item.get("name") or "").strip()
                relation_text = str(item.get("relation") or item.get("type") or "").strip()
            else:
                related_char_id = ""
                related_name = str(item or "").strip()
                relation_text = ""

            matched_id = None
            if related_char_id and related_char_id in world_association_count:
                matched_id = related_char_id
            elif related_name:
                for char in characters:
                    if str(char.name or "").strip() == related_name:
                        matched_id = char.id
                        break

            if not matched_id:
                continue
            world_association_count[matched_id] = world_association_count.get(matched_id, 0) + 1
            world_associations.append({
                "character_id": matched_id,
                "character_name": char_name_map.get(matched_id, ""),
                "entry_id": entry.id,
                "entry_name": entry.name,
                "relation": relation_text,
            })

    serialized_characters = []
    for char in characters:
        serialized_characters.append({
            "id": char.id,
            "name": char.name,
            "aliases": char.aliases or [],
            "gender": char.gender,
            "initial_age": char.initial_age,
            "current_age": char.current_age,
            "role": char.role,
            "faction": char.faction,
            "description": char.description,
            "avatar": char.avatar,
            "world_association_count": world_association_count.get(char.id, 0),
        })

    serialized_relationships = []
    for rel in relationships:
        serialized_relationships.append({
            "id": rel.id,
            "source_character_id": rel.source_character_id,
            "source_name": char_name_map.get(rel.source_character_id, ""),
            "target_character_id": rel.target_character_id,
            "target_name": char_name_map.get(rel.target_character_id, ""),
            "relation_type": rel.relation_type,
            "description": rel.description,
        })

    return {
        "total": total,
        "allowed_factions": allowed_factions,
        "characters": serialized_characters,
        "relationships": serialized_relationships,
        "relationship_total": len(serialized_relationships),
        "world_associations": world_associations[:200],
    }


def _normalize_optional_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _resolve_character_ref(
    character_id: Optional[str],
    character_name: Optional[str],
    chars_by_id: Dict[str, Any],
    chars_by_name: Dict[str, Any],
):
    if character_id and character_id in chars_by_id:
        return chars_by_id[character_id]
    if character_name:
        return chars_by_name.get(character_name.strip().lower())
    return None


def _normalize_aliases(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [seg.strip() for seg in re.split(r"[，,、;；/]", value) if seg.strip()]
    return []


def _query_requests_avatar_design(query: str) -> bool:
    text = str(query or "").strip().lower()
    if not text:
        return False

    negative_hints = [
        "不需要头像",
        "不要头像",
        "不用头像",
        "无需头像",
        "不设计头像",
        "暂不生成头像",
        "不生成头像",
        "不用生成头像",
        "without avatar",
        "no avatar",
        "don't generate avatar",
        "do not generate avatar",
    ]
    if any(hint in text for hint in negative_hints):
        return False

    avatar_hints = [
        "头像",
        "立绘",
        "人设图",
        "形象图",
        "肖像",
        "头像设计",
        "生成头像",
        "avatar",
        "portrait",
        "profile picture",
    ]
    return any(hint in text for hint in avatar_hints)


def _character_tools_for_request(allow_avatar_generation: bool) -> List[str]:
    if allow_avatar_generation:
        return CHARACTER_EXPERT_TOOL_NAMES
    return [item for item in CHARACTER_EXPERT_TOOL_NAMES if item != "generate_character_avatar_tool"]


async def _generate_character_avatar(
    db: Session,
    *,
    user_id: str,
    character: Any,
    avatar_prompt: Optional[str] = None,
) -> Dict[str, Any]:
    char_name = str(getattr(character, "name", "") or "").strip()
    char_desc = str(getattr(character, "description", "") or "").strip()
    char_role = str(getattr(character, "role", "") or "角色").strip() or "角色"
    if not char_name or not char_desc:
        raise ValueError("角色缺少名称或描述，无法生成头像。")

    prompt = (avatar_prompt or "").strip()
    if not prompt:
        prompt_name = "generate_avatar_prompt"
        template = prompt_service.get_prompt_by_name(db, prompt_name)
        prompt_template_str = ""
        if template:
            prompt_template_str = template.content or template.zh_content or ""
        if not prompt_template_str:
            prompt_template_str = (
                "Name: {name}\nRole: {role}\nDescription: {description}\n"
                "Create a high-quality character avatar image prompt, focusing on facial features and style."
            )
        full_prompt = prompt_template_str.format(name=char_name, role=char_role, description=char_desc)
        system_prompt = (
            "You are a professional prompt engineer for AI image generation. "
            "Your task is to convert character descriptions into detailed English image prompts. "
            "Output ONLY the prompt text, no explanations."
        )
        prompt = await llm_service.generate_response(
            user_input=full_prompt,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id,
        )
        prompt = str(prompt or "").strip().strip('"').strip("'")
        if prompt.lower().startswith("prompt:"):
            prompt = prompt[7:].strip()
    if not prompt:
        raise ValueError("头像提示词为空，无法生成头像。")

    image_url = await image_service.generate_image(prompt, db, user_id=user_id)
    character.avatar = image_url
    db.commit()
    db.refresh(character)
    return {
        "character_id": character.id,
        "name": char_name,
        "avatar": image_url,
        "image_prompt": prompt,
    }


async def _apply_character_operations(
    db: Session,
    novel_id: str,
    operations: List[Dict[str, Any]],
    *,
    max_ops: int = 20,
    user_id: Optional[str] = None,
    allow_avatar_generation: bool = False,
) -> List[Dict[str, Any]]:
    characters, _ = character_service.get_characters_by_novel(db, novel_id, skip=0, limit=500)
    chars_by_id = {item.id: item for item in characters}
    chars_by_name = {str(item.name or "").strip().lower(): item for item in characters if str(item.name or "").strip()}
    char_ids = list(chars_by_id.keys())

    if char_ids:
        relationships = db.query(RelationshipModel).filter(
            RelationshipModel.source_character_id.in_(char_ids),
            RelationshipModel.target_character_id.in_(char_ids),
        ).all()
    else:
        relationships = []
    rel_by_id = {item.id: item for item in relationships}
    rel_by_tuple = {(item.source_character_id, item.target_character_id, item.relation_type): item for item in relationships}

    applied_ops: List[Dict[str, Any]] = []
    for op in operations[:max_ops]:
        if not isinstance(op, dict):
            continue
        action = str(op.get("action") or "").strip().lower()

        if action in {"create_character", "upsert_character", "update_character"}:
            character_id = _normalize_optional_str(op.get("character_id") or op.get("id"))
            name = _normalize_optional_str(op.get("name") or op.get("character_name"))
            description = _normalize_optional_str(op.get("description"))
            role = _normalize_optional_str(op.get("role"))
            faction = _normalize_optional_str(op.get("faction"))
            gender = _normalize_optional_str(op.get("gender"))
            initial_age = _normalize_optional_str(op.get("initial_age"))
            current_age = _normalize_optional_str(op.get("current_age"))
            aliases = _normalize_aliases(op.get("aliases"))
            avatar = _normalize_optional_str(op.get("avatar"))
            avatar_prompt = _normalize_optional_str(op.get("avatar_prompt"))
            generate_avatar = bool(op.get("generate_avatar")) and allow_avatar_generation
            overwrite_avatar = bool(op.get("overwrite_avatar"))

            target = _resolve_character_ref(character_id, name, chars_by_id, chars_by_name)
            if not target and action in {"create_character", "upsert_character"} and name:
                try:
                    normalized_faction = character_service.normalize_faction_for_novel(db, novel_id, faction)
                except ValueError as error:
                    applied_ops.append({
                        "action": "skip_character_op",
                        "reason": str(error),
                        "name": name,
                        "op": action,
                    })
                    continue
                char_in = {
                    "novel_id": novel_id,
                    "name": name,
                    "description": description or "",
                    "role": role or "配角",
                    "faction": normalized_faction,
                    "gender": gender,
                    "initial_age": initial_age,
                    "current_age": current_age,
                    "aliases": aliases,
                    "avatar": avatar,
                }
                created = character_service.create_character(db, CharacterCreate(**char_in))
                chars_by_id[created.id] = created
                chars_by_name[str(created.name or "").strip().lower()] = created
                applied_ops.append({"action": "create_character", "character_id": created.id, "name": created.name})
                if generate_avatar:
                    if not user_id:
                        applied_ops.append({
                            "action": "skip_generate_avatar",
                            "character_id": created.id,
                            "name": created.name,
                            "reason": "missing_user_id",
                        })
                    elif created.avatar and not overwrite_avatar:
                        applied_ops.append({
                            "action": "skip_generate_avatar",
                            "character_id": created.id,
                            "name": created.name,
                            "reason": "avatar_exists",
                        })
                    else:
                        try:
                            generated = await _generate_character_avatar(
                                db,
                                user_id=user_id,
                                character=created,
                                avatar_prompt=avatar_prompt,
                            )
                            applied_ops.append({
                                "action": "generate_avatar",
                                "character_id": generated["character_id"],
                                "name": generated["name"],
                                "avatar": generated["avatar"],
                            })
                        except Exception as avatar_error:
                            applied_ops.append({
                                "action": "generate_avatar_failed",
                                "character_id": created.id,
                                "name": created.name,
                                "error": str(avatar_error),
                            })
                continue

            if not target:
                continue

            if name is not None:
                target.name = name
            if description is not None:
                target.description = description
            if role is not None:
                target.role = role
            if faction is not None:
                try:
                    target.faction = character_service.normalize_faction_for_novel(db, novel_id, faction)
                except ValueError as error:
                    applied_ops.append({
                        "action": "skip_character_op",
                        "reason": str(error),
                        "character_id": target.id,
                        "name": target.name,
                        "op": action,
                    })
                    continue
            if gender is not None:
                target.gender = gender
            if initial_age is not None:
                target.initial_age = initial_age
            if current_age is not None:
                target.current_age = current_age
            if op.get("aliases") is not None:
                target.aliases = aliases
            if avatar is not None:
                target.avatar = avatar
            db.commit()
            db.refresh(target)
            chars_by_id[target.id] = target
            chars_by_name[str(target.name or "").strip().lower()] = target
            applied_ops.append({"action": "update_character", "character_id": target.id, "name": target.name})
            if generate_avatar:
                if not user_id:
                    applied_ops.append({
                        "action": "skip_generate_avatar",
                        "character_id": target.id,
                        "name": target.name,
                        "reason": "missing_user_id",
                    })
                elif target.avatar and not overwrite_avatar:
                    applied_ops.append({
                        "action": "skip_generate_avatar",
                        "character_id": target.id,
                        "name": target.name,
                        "reason": "avatar_exists",
                    })
                else:
                    try:
                        generated = await _generate_character_avatar(
                            db,
                            user_id=user_id,
                            character=target,
                            avatar_prompt=avatar_prompt,
                        )
                        applied_ops.append({
                            "action": "generate_avatar",
                            "character_id": generated["character_id"],
                            "name": generated["name"],
                            "avatar": generated["avatar"],
                        })
                    except Exception as avatar_error:
                        applied_ops.append({
                            "action": "generate_avatar_failed",
                            "character_id": target.id,
                            "name": target.name,
                            "error": str(avatar_error),
                        })
            continue

        if action in {"generate_avatar", "generate_character_avatar", "generate_avatar_if_missing"}:
            if not allow_avatar_generation:
                applied_ops.append({
                    "action": "skip_generate_avatar",
                    "reason": "avatar_design_not_requested",
                })
                continue
            character_id = _normalize_optional_str(op.get("character_id") or op.get("id"))
            name = _normalize_optional_str(op.get("name") or op.get("character_name"))
            avatar_prompt = _normalize_optional_str(op.get("avatar_prompt"))
            overwrite_avatar = bool(op.get("overwrite_avatar"))
            target = _resolve_character_ref(character_id, name, chars_by_id, chars_by_name)
            if not target:
                continue
            if not user_id:
                applied_ops.append({
                    "action": "skip_generate_avatar",
                    "character_id": target.id,
                    "name": target.name,
                    "reason": "missing_user_id",
                })
                continue
            if action == "generate_avatar_if_missing" and target.avatar and not overwrite_avatar:
                applied_ops.append({
                    "action": "skip_generate_avatar",
                    "character_id": target.id,
                    "name": target.name,
                    "reason": "avatar_exists",
                })
                continue
            if target.avatar and not overwrite_avatar and action != "generate_avatar_if_missing":
                applied_ops.append({
                    "action": "skip_generate_avatar",
                    "character_id": target.id,
                    "name": target.name,
                    "reason": "avatar_exists",
                })
                continue
            try:
                generated = await _generate_character_avatar(
                    db,
                    user_id=user_id,
                    character=target,
                    avatar_prompt=avatar_prompt,
                )
                applied_ops.append({
                    "action": "generate_avatar",
                    "character_id": generated["character_id"],
                    "name": generated["name"],
                    "avatar": generated["avatar"],
                })
            except Exception as avatar_error:
                applied_ops.append({
                    "action": "generate_avatar_failed",
                    "character_id": target.id,
                    "name": target.name,
                    "error": str(avatar_error),
                })
            continue

        if action == "delete_character":
            character_id = _normalize_optional_str(op.get("character_id") or op.get("id"))
            name = _normalize_optional_str(op.get("name") or op.get("character_name"))
            target = _resolve_character_ref(character_id, name, chars_by_id, chars_by_name)
            if not target:
                continue
            deleted_name = target.name
            deleted_char_id = target.id
            character_service.delete_character(db, target.id)
            chars_by_id.pop(target.id, None)
            chars_by_name.pop(str(deleted_name or "").strip().lower(), None)
            rel_by_id = {
                rel_id: rel
                for rel_id, rel in rel_by_id.items()
                if rel.source_character_id != deleted_char_id and rel.target_character_id != deleted_char_id
            }
            rel_by_tuple = {
                key: rel
                for key, rel in rel_by_tuple.items()
                if rel.source_character_id != deleted_char_id and rel.target_character_id != deleted_char_id
            }
            applied_ops.append({"action": "delete_character", "character_id": target.id, "name": deleted_name})
            continue

        if action in {"create_relationship", "upsert_relationship"}:
            source = _resolve_character_ref(
                _normalize_optional_str(op.get("source_character_id") or op.get("source_id")),
                _normalize_optional_str(op.get("source_name")),
                chars_by_id,
                chars_by_name,
            )
            target = _resolve_character_ref(
                _normalize_optional_str(op.get("target_character_id") or op.get("target_id")),
                _normalize_optional_str(op.get("target_name")),
                chars_by_id,
                chars_by_name,
            )
            if not source or not target or source.id == target.id:
                continue

            relation_type = _normalize_optional_str(op.get("relation_type")) or "关联"
            description = _normalize_optional_str(op.get("description"))
            existing = rel_by_tuple.get((source.id, target.id, relation_type))
            if existing:
                if description is not None:
                    existing.description = description
                    db.commit()
                    db.refresh(existing)
                applied_ops.append({
                    "action": "update_relationship",
                    "relationship_id": existing.id,
                    "source_name": source.name,
                    "target_name": target.name,
                    "relation_type": relation_type,
                })
                continue

            rel = RelationshipModel(
                source_character_id=source.id,
                target_character_id=target.id,
                relation_type=relation_type,
                description=description,
            )
            db.add(rel)
            db.commit()
            db.refresh(rel)
            rel_by_id[rel.id] = rel
            rel_by_tuple[(source.id, target.id, relation_type)] = rel
            applied_ops.append({
                "action": "create_relationship",
                "relationship_id": rel.id,
                "source_name": source.name,
                "target_name": target.name,
                "relation_type": relation_type,
            })
            continue

        if action == "update_relationship":
            relationship_id = _normalize_optional_str(op.get("relationship_id") or op.get("id"))
            rel = rel_by_id.get(relationship_id) if relationship_id else None

            if not rel:
                source = _resolve_character_ref(
                    _normalize_optional_str(op.get("source_character_id") or op.get("source_id")),
                    _normalize_optional_str(op.get("source_name")),
                    chars_by_id,
                    chars_by_name,
                )
                target = _resolve_character_ref(
                    _normalize_optional_str(op.get("target_character_id") or op.get("target_id")),
                    _normalize_optional_str(op.get("target_name")),
                    chars_by_id,
                    chars_by_name,
                )
                relation_type = _normalize_optional_str(op.get("relation_type")) or "关联"
                if source and target:
                    rel = rel_by_tuple.get((source.id, target.id, relation_type))
            if not rel:
                continue

            new_relation_type = _normalize_optional_str(op.get("relation_type"))
            if new_relation_type is not None:
                rel.relation_type = new_relation_type
            if op.get("description") is not None:
                rel.description = _normalize_optional_str(op.get("description"))
            db.commit()
            db.refresh(rel)
            rel_by_id[rel.id] = rel
            rel_by_tuple[(rel.source_character_id, rel.target_character_id, rel.relation_type)] = rel
            applied_ops.append({"action": "update_relationship", "relationship_id": rel.id, "relation_type": rel.relation_type})
            continue

        if action == "delete_relationship":
            relationship_id = _normalize_optional_str(op.get("relationship_id") or op.get("id"))
            rel = rel_by_id.get(relationship_id) if relationship_id else None
            if not rel:
                source = _resolve_character_ref(
                    _normalize_optional_str(op.get("source_character_id") or op.get("source_id")),
                    _normalize_optional_str(op.get("source_name")),
                    chars_by_id,
                    chars_by_name,
                )
                target = _resolve_character_ref(
                    _normalize_optional_str(op.get("target_character_id") or op.get("target_id")),
                    _normalize_optional_str(op.get("target_name")),
                    chars_by_id,
                    chars_by_name,
                )
                relation_type = _normalize_optional_str(op.get("relation_type")) or "关联"
                if source and target:
                    rel = rel_by_tuple.get((source.id, target.id, relation_type))
            if not rel:
                continue

            rel_id = rel.id
            db.delete(rel)
            db.commit()
            rel_by_id.pop(rel_id, None)
            rel_by_tuple = {
                key: value
                for key, value in rel_by_tuple.items()
                if value.id != rel_id
            }
            applied_ops.append({"action": "delete_relationship", "relationship_id": rel_id})

    return applied_ops


def _build_character_complexity_profile(expected_word_count: Any, faction_count: int = 0) -> Dict[str, Any]:
    words = _normalize_positive_int(expected_word_count, 0) or 0
    if words >= 1_000_000:
        level = "史诗级"
        target_characters = 28
        target_relationships = 40
    elif words >= 600_000:
        level = "超长篇"
        target_characters = 20
        target_relationships = 28
    elif words >= 300_000:
        level = "长篇"
        target_characters = 14
        target_relationships = 18
    elif words >= 150_000:
        level = "中长篇"
        target_characters = 9
        target_relationships = 12
    else:
        level = "中短篇"
        target_characters = 6
        target_relationships = 6

    # 至少保证“每个阵营一个代表角色”可实现，并预留主角/反派空间
    if faction_count > 0:
        target_characters = max(target_characters, faction_count + 2)

    protagonist_target = max(1, round(target_characters * 0.18))
    antagonist_target = max(1, round(target_characters * 0.22))
    support_target = max(1, target_characters - protagonist_target - antagonist_target)

    return {
        "expected_word_count": words,
        "level": level,
        "target_characters": target_characters,
        "target_relationships": target_relationships,
        "target_roles": {
            "主角": protagonist_target,
            "反派": antagonist_target,
            "配角": support_target,
        },
    }


def _build_character_distribution_profile(
    novel_basic: Dict[str, Any],
    query: str,
    character_context: Dict[str, Any],
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    allowed_factions = [
        str(item).strip()
        for item in (character_context.get("allowed_factions") if isinstance(character_context, dict) else [])
        if str(item).strip()
    ]
    existing_chars = character_context.get("characters") if isinstance(character_context, dict) else []
    existing_chars = existing_chars if isinstance(existing_chars, list) else []

    # 默认权重：阵营分布非均匀，避免机械平均
    faction_weights: Dict[str, float] = {name: 1.0 for name in allowed_factions}
    query_text = str(query or "").lower()
    genre_text = " ".join([str(item) for item in (novel_basic.get("genres") or []) if str(item).strip()]).lower()
    combined = f"{genre_text} {query_text}"

    # 题材与用户指令驱动权重
    for faction in allowed_factions:
        fkey = faction.lower()
        if fkey and fkey in query_text:
            faction_weights[faction] = faction_weights.get(faction, 1.0) + 1.2
    if _contains_any(combined, ["权谋", "朝堂", "争霸", "宗门", "家族", "帮派", "帝国", "联盟", "商战"]):
        for faction in allowed_factions:
            faction_weights[faction] = faction_weights.get(faction, 1.0) + 0.35

    # 现有角色越少的阵营，补齐优先级越高
    existing_count_by_faction: Dict[str, int] = {name: 0 for name in allowed_factions}
    for char in existing_chars:
        faction = str((char or {}).get("faction") or "").strip()
        if faction in existing_count_by_faction:
            existing_count_by_faction[faction] += 1
    for faction, count in existing_count_by_faction.items():
        if count <= 0:
            faction_weights[faction] = faction_weights.get(faction, 1.0) + 1.2
        elif count == 1:
            faction_weights[faction] = faction_weights.get(faction, 1.0) + 0.4

    target_characters = max(1, int(profile.get("target_characters") or 1))
    base_roles = profile.get("target_roles") if isinstance(profile.get("target_roles"), dict) else {"主角": 1, "反派": 1, "配角": max(1, target_characters - 2)}
    role_weights: Dict[str, float] = {
        "主角": float(base_roles.get("主角") or 1),
        "反派": float(base_roles.get("反派") or 1),
        "配角": float(base_roles.get("配角") or max(1, target_characters - 2)),
    }
    if _contains_any(combined, ["群像", "多线", "多主角", "团队", "阵营", "联盟", "宗门", "家族"]):
        role_weights["配角"] += max(2.0, target_characters * 0.2)
        role_weights["反派"] += max(1.0, target_characters * 0.1)
    if _contains_any(combined, ["悬疑", "推理", "谍战", "阴谋", "权谋", "博弈"]):
        role_weights["反派"] += max(1.0, target_characters * 0.12)
    if _contains_any(combined, ["言情", "情感", "爱情"]):
        role_weights["主角"] += max(1.0, target_characters * 0.08)

    role_sum = sum(role_weights.values()) or 1.0
    target_roles: Dict[str, int] = {}
    remainders: List[Tuple[str, float]] = []
    allocated = 0
    for role in ["主角", "反派", "配角"]:
        raw = target_characters * role_weights.get(role, 1.0) / role_sum
        value = int(raw)
        target_roles[role] = value
        allocated += value
        remainders.append((role, raw - value))
    while allocated < target_characters:
        for role, _ in sorted(remainders, key=lambda item: item[1], reverse=True):
            target_roles[role] = target_roles.get(role, 0) + 1
            allocated += 1
            if allocated >= target_characters:
                break
    target_roles["主角"] = max(1, int(target_roles.get("主角") or 0))
    target_roles["反派"] = max(1, int(target_roles.get("反派") or 0))
    if target_roles["主角"] + target_roles["反派"] > target_characters:
        target_roles["配角"] = 0
    else:
        target_roles["配角"] = max(1, target_characters - target_roles["主角"] - target_roles["反派"])

    target_by_faction: Dict[str, int] = {}
    if allowed_factions:
        # 先保证每个阵营至少1个代表角色
        target_by_faction = {name: 1 for name in allowed_factions}
        remaining = max(0, target_characters - len(allowed_factions))
        if remaining > 0:
            weight_sum = sum(float(faction_weights.get(name, 1.0)) for name in allowed_factions) or 1.0
            remainders: List[Tuple[str, float]] = []
            assigned = 0
            for faction in allowed_factions:
                raw = remaining * float(faction_weights.get(faction, 1.0)) / weight_sum
                add = int(raw)
                target_by_faction[faction] += add
                assigned += add
                remainders.append((faction, raw - add))
            while assigned < remaining:
                for faction, _ in sorted(remainders, key=lambda item: item[1], reverse=True):
                    target_by_faction[faction] += 1
                    assigned += 1
                    if assigned >= remaining:
                        break

    return {
        "allowed_factions": allowed_factions,
        "faction_weights": {k: round(v, 3) for k, v in faction_weights.items()},
        "target_characters_by_faction": target_by_faction,
        "target_roles": target_roles,
    }


def _unique_character_name(existing_names: set, base_name: str) -> str:
    name = str(base_name or "").strip() or "关键角色"
    if name.lower() not in existing_names:
        existing_names.add(name.lower())
        return name
    index = 2
    while True:
        candidate = f"{name}{index}"
        if candidate.lower() not in existing_names:
            existing_names.add(candidate.lower())
            return candidate
        index += 1


def _pick_role_by_deficit(role_targets: Dict[str, int], role_counts: Dict[str, int]) -> str:
    ranked = []
    for role in ["主角", "反派", "配角"]:
        target = int(role_targets.get(role) or 0)
        current = int(role_counts.get(role) or 0)
        ranked.append((role, target - current))
    ranked.sort(key=lambda item: item[1], reverse=True)
    if ranked and ranked[0][1] > 0:
        return ranked[0][0]
    return "配角"


def _build_character_description_template(role: str, faction: Optional[str]) -> str:
    faction_text = faction or "世界核心冲突相关势力"
    return (
        f"【角色定位】{role}；"
        f"【外在目标】围绕主线取得阶段性优势并推动剧情进展；"
        f"【内在需求】回应其核心恐惧、误信与价值观缺口；"
        f"【核心冲突】在关键抉择中与他人形成可持续对抗/协作；"
        f"【心理伤口】说明其长期执念或回避机制；"
        f"【成长方向】从当前局限走向更高代价的成熟选择；"
        f"【识别特征】保留可区分的行为习惯/语言特征，避免角色同质化；"
        f"【世界观关联】深度绑定阵营“{faction_text}”的资源、规则与历史因果。"
    )


def _augment_character_operations_for_complexity(
    operations: List[Dict[str, Any]],
    character_context: Dict[str, Any],
    profile: Dict[str, Any],
    distribution_profile: Dict[str, Any],
) -> List[Dict[str, Any]]:
    normalized_ops = [dict(op) for op in operations if isinstance(op, dict)]
    existing_chars = character_context.get("characters") if isinstance(character_context, dict) else []
    existing_chars = existing_chars if isinstance(existing_chars, list) else []
    target_total = max(1, int(profile.get("target_characters") or 1))
    target_relationships = max(0, int(profile.get("target_relationships") or 0))
    target_roles = (
        distribution_profile.get("target_roles")
        if isinstance(distribution_profile.get("target_roles"), dict)
        else profile.get("target_roles")
    )
    if not isinstance(target_roles, dict):
        target_roles = {"主角": 1, "反派": 1, "配角": max(1, target_total - 2)}

    allowed_factions = distribution_profile.get("allowed_factions") if isinstance(distribution_profile, dict) else []
    allowed_factions = [str(item).strip() for item in (allowed_factions or []) if str(item).strip()]
    target_by_faction = distribution_profile.get("target_characters_by_faction") if isinstance(distribution_profile, dict) else {}
    target_by_faction = target_by_faction if isinstance(target_by_faction, dict) else {}

    existing_names = {str((char or {}).get("name") or "").strip().lower() for char in existing_chars if str((char or {}).get("name") or "").strip()}
    existing_by_id = {str((char or {}).get("id") or "").strip(): char for char in existing_chars if str((char or {}).get("id") or "").strip()}
    existing_by_name = {str((char or {}).get("name") or "").strip().lower(): char for char in existing_chars if str((char or {}).get("name") or "").strip()}

    estimated_total = len(existing_chars)
    role_counts: Dict[str, int] = {"主角": 0, "反派": 0, "配角": 0}
    faction_counts: Dict[str, int] = {name: 0 for name in allowed_factions}
    for char in existing_chars:
        role = str((char or {}).get("role") or "配角").strip() or "配角"
        if role not in role_counts:
            role = "配角"
        role_counts[role] = role_counts.get(role, 0) + 1
        faction = str((char or {}).get("faction") or "").strip()
        if faction and faction in faction_counts:
            faction_counts[faction] = faction_counts.get(faction, 0) + 1

    # 估算操作影响（尽可能）
    for op in normalized_ops:
        action = str(op.get("action") or "").strip().lower()
        if action in {"create_character", "upsert_character"}:
            name = str(op.get("name") or op.get("character_name") or "").strip()
            role = str(op.get("role") or "配角").strip() or "配角"
            faction = str(op.get("faction") or "").strip()
            if name and name.lower() not in existing_names:
                estimated_total += 1
                existing_names.add(name.lower())
                if role not in role_counts:
                    role = "配角"
                role_counts[role] = role_counts.get(role, 0) + 1
                if faction in faction_counts:
                    faction_counts[faction] = faction_counts.get(faction, 0) + 1
        elif action == "delete_character":
            character_id = str(op.get("character_id") or op.get("id") or "").strip()
            character_name = str(op.get("name") or op.get("character_name") or "").strip().lower()
            target = existing_by_id.get(character_id) if character_id else None
            if not target and character_name:
                target = existing_by_name.get(character_name)
            if target:
                estimated_total = max(0, estimated_total - 1)
                role = str((target or {}).get("role") or "配角").strip() or "配角"
                if role not in role_counts:
                    role = "配角"
                role_counts[role] = max(0, role_counts.get(role, 0) - 1)
                faction = str((target or {}).get("faction") or "").strip()
                if faction in faction_counts:
                    faction_counts[faction] = max(0, faction_counts.get(faction, 0) - 1)

    # 1) 阵营覆盖：每个阵营至少有代表角色（按目标分配补齐）
    for faction in allowed_factions:
        target_for_faction = max(1, int(target_by_faction.get(faction) or 1))
        while faction_counts.get(faction, 0) < target_for_faction:
            role = _pick_role_by_deficit(target_roles, role_counts)
            name = _unique_character_name(existing_names, f"{faction}代表{role}")
            normalized_ops.append({
                "action": "create_character",
                "name": name,
                "role": role,
                "faction": faction,
                "description": _build_character_description_template(role, faction),
            })
            estimated_total += 1
            role_counts[role] = role_counts.get(role, 0) + 1
            faction_counts[faction] = faction_counts.get(faction, 0) + 1

    # 2) 体量补齐：按目标角色规模补齐角色（优先补低覆盖阵营）
    while estimated_total < target_total:
        role = _pick_role_by_deficit(target_roles, role_counts)
        if allowed_factions:
            ranked_factions = sorted(
                allowed_factions,
                key=lambda name: (
                    int(target_by_faction.get(name, 1)) - int(faction_counts.get(name, 0)),
                    -int(faction_counts.get(name, 0)),
                ),
                reverse=True,
            )
            chosen_faction = ranked_factions[0] if ranked_factions else allowed_factions[0]
        else:
            chosen_faction = ""
        base_name = f"{chosen_faction or '关键'}{role}"
        name = _unique_character_name(existing_names, base_name)
        normalized_ops.append({
            "action": "create_character",
            "name": name,
            "role": role,
            "faction": chosen_faction or None,
            "description": _build_character_description_template(role, chosen_faction or None),
        })
        estimated_total += 1
        role_counts[role] = role_counts.get(role, 0) + 1
        if chosen_faction:
            faction_counts[chosen_faction] = faction_counts.get(chosen_faction, 0) + 1

    # 3) 关系网补齐：按目标关系规模，补充关键关系，避免“角色有了但关系网过稀”
    existing_relationships = character_context.get("relationships") if isinstance(character_context, dict) else []
    existing_relationships = existing_relationships if isinstance(existing_relationships, list) else []
    cross_faction_relation_types = ["宿敌", "竞争", "同盟", "盟友"]
    same_faction_relation_types = ["同门", "上下级", "师徒", "亲属"]
    relation_set: set = set()
    degree: Dict[str, int] = {}
    faction_by_name: Dict[str, str] = {}
    character_name_pool: List[str] = []
    for char in existing_chars:
        cname = str((char or {}).get("name") or "").strip()
        if cname:
            character_name_pool.append(cname)
            degree[cname] = int(degree.get(cname, 0))
            cfaction = str((char or {}).get("faction") or "").strip()
            if cfaction:
                faction_by_name[cname] = cfaction
    for op in normalized_ops:
        if str(op.get("action") or "").strip().lower() in {"create_character", "upsert_character"}:
            cname = str(op.get("name") or op.get("character_name") or "").strip()
            if cname and cname not in character_name_pool:
                character_name_pool.append(cname)
                degree[cname] = int(degree.get(cname, 0))
            cfaction = str(op.get("faction") or "").strip()
            if cname and cfaction:
                faction_by_name[cname] = cfaction

    estimated_relationship_total = len(existing_relationships)
    for rel in existing_relationships:
        source_name = str((rel or {}).get("source_name") or "").strip()
        target_name = str((rel or {}).get("target_name") or "").strip()
        relation_type = str((rel or {}).get("relation_type") or "关联").strip() or "关联"
        if source_name and target_name and source_name != target_name:
            relation_set.add((source_name, target_name, relation_type))
            degree[source_name] = int(degree.get(source_name, 0)) + 1
            degree[target_name] = int(degree.get(target_name, 0)) + 1

    for op in normalized_ops:
        action = str(op.get("action") or "").strip().lower()
        source_name = str(op.get("source_name") or "").strip()
        target_name = str(op.get("target_name") or "").strip()
        relation_type = str(op.get("relation_type") or "关联").strip() or "关联"
        if action in {"create_relationship", "upsert_relationship"}:
            if source_name and target_name and source_name != target_name and (source_name, target_name, relation_type) not in relation_set:
                relation_set.add((source_name, target_name, relation_type))
                estimated_relationship_total += 1
                degree[source_name] = int(degree.get(source_name, 0)) + 1
                degree[target_name] = int(degree.get(target_name, 0)) + 1
        elif action == "delete_relationship":
            if source_name and target_name:
                removed = False
                for key in list(relation_set):
                    if key[0] == source_name and key[1] == target_name:
                        relation_set.remove(key)
                        removed = True
                if removed:
                    estimated_relationship_total = max(0, estimated_relationship_total - 1)
                    degree[source_name] = max(0, int(degree.get(source_name, 0)) - 1)
                    degree[target_name] = max(0, int(degree.get(target_name, 0)) - 1)

    relation_cursor = 0
    while estimated_relationship_total < target_relationships and len(character_name_pool) >= 2:
        ranked_names = sorted(character_name_pool, key=lambda name: (int(degree.get(name, 0)), name))
        source_name = ranked_names[0]
        source_faction = faction_by_name.get(source_name, "")
        candidate_targets = [name for name in ranked_names[1:] if name != source_name]
        if not candidate_targets:
            break

        if source_faction:
            cross_candidates = [name for name in candidate_targets if faction_by_name.get(name, "") and faction_by_name.get(name, "") != source_faction]
            same_candidates = [name for name in candidate_targets if name not in cross_candidates]
            ordered_candidates = cross_candidates + same_candidates
        else:
            ordered_candidates = candidate_targets

        target_name = None
        target_faction = ""
        relation_types = cross_faction_relation_types
        if ordered_candidates:
            target_faction = faction_by_name.get(ordered_candidates[0], "")
            if source_faction and source_faction == target_faction:
                relation_types = same_faction_relation_types
        relation_type = relation_types[relation_cursor % len(relation_types)]
        relation_cursor += 1
        for candidate in ordered_candidates:
            if (source_name, candidate, relation_type) not in relation_set:
                target_name = candidate
                break
        if not target_name:
            break

        normalized_ops.append({
            "action": "create_relationship",
            "source_name": source_name,
            "target_name": target_name,
            "relation_type": relation_type,
            "description": "围绕阵营资源与世界规则形成稳定冲突/协作关系，用于持续驱动剧情。",
        })
        relation_set.add((source_name, target_name, relation_type))
        estimated_relationship_total += 1
        degree[source_name] = int(degree.get(source_name, 0)) + 1
        degree[target_name] = int(degree.get(target_name, 0)) + 1

    return normalized_ops


def _enforce_character_world_alignment(
    db: Session,
    novel_id: str,
    profile: Dict[str, Any],
    distribution_profile: Dict[str, Any],
) -> List[Dict[str, Any]]:
    applied_ops: List[Dict[str, Any]] = []
    context = _serialize_character_context(db, novel_id)
    characters = context.get("characters") if isinstance(context.get("characters"), list) else []
    allowed_factions = [str(item).strip() for item in (context.get("allowed_factions") or []) if str(item).strip()]
    target_total = max(1, int(profile.get("target_characters") or 1))
    target_by_faction = distribution_profile.get("target_characters_by_faction") if isinstance(distribution_profile, dict) else {}
    target_by_faction = target_by_faction if isinstance(target_by_faction, dict) else {}

    if not allowed_factions:
        applied_ops.append({"action": "skip_world_alignment", "reason": "no_allowed_factions"})
        return applied_ops

    chars_by_id: Dict[str, Any] = {}
    faction_counts: Dict[str, int] = {name: 0 for name in allowed_factions}
    existing_names = set()
    for char in characters:
        char_id = str((char or {}).get("id") or "").strip()
        name = str((char or {}).get("name") or "").strip()
        faction = str((char or {}).get("faction") or "").strip()
        if char_id:
            chars_by_id[char_id] = char
        if name:
            existing_names.add(name.lower())
        if faction in faction_counts:
            faction_counts[faction] = faction_counts.get(faction, 0) + 1

    # A) 把无阵营角色补齐阵营（确保每个角色与世界观有连接）
    for char in characters:
        char_id = str((char or {}).get("id") or "").strip()
        if not char_id:
            continue
        current_faction = str((char or {}).get("faction") or "").strip()
        if current_faction:
            continue
        ranked_factions = sorted(
            allowed_factions,
            key=lambda name: (
                int(target_by_faction.get(name, 1)) - int(faction_counts.get(name, 0)),
                -int(faction_counts.get(name, 0)),
            ),
            reverse=True,
        )
        chosen_faction = ranked_factions[0] if ranked_factions else allowed_factions[0]
        db_char = character_service.get_character(db, char_id)
        if not db_char:
            continue
        db_char.faction = character_service.normalize_faction_for_novel(db, novel_id, chosen_faction)
        db.commit()
        db.refresh(db_char)
        faction_counts[chosen_faction] = faction_counts.get(chosen_faction, 0) + 1
        applied_ops.append({
            "action": "assign_faction",
            "character_id": db_char.id,
            "name": db_char.name,
            "faction": db_char.faction,
        })

    # B) 每个阵营至少一个代表角色
    for faction in allowed_factions:
        target_for_faction = max(1, int(target_by_faction.get(faction) or 1))
        while faction_counts.get(faction, 0) < target_for_faction:
            name = _unique_character_name(existing_names, f"{faction}代表角色")
            char = character_service.create_character(
                db,
                CharacterCreate(
                    novel_id=novel_id,
                    name=name,
                    role="配角",
                    faction=faction,
                    description=_build_character_description_template("配角", faction),
                ),
            )
            faction_counts[faction] = faction_counts.get(faction, 0) + 1
            applied_ops.append({
                "action": "ensure_faction_representative",
                "character_id": char.id,
                "name": char.name,
                "faction": faction,
            })

    # C) 体量兜底：若仍低于目标角色数，再补角色（优先补低覆盖阵营）
    refreshed_context = _serialize_character_context(db, novel_id)
    refreshed_total = int(refreshed_context.get("total") or 0)
    while refreshed_total < target_total:
        ranked_factions = sorted(
            allowed_factions,
            key=lambda name: (
                int(target_by_faction.get(name, 1)) - int(faction_counts.get(name, 0)),
                -int(faction_counts.get(name, 0)),
            ),
            reverse=True,
        )
        chosen_faction = ranked_factions[0] if ranked_factions else allowed_factions[0]
        name = _unique_character_name(existing_names, f"{chosen_faction}关键角色")
        char = character_service.create_character(
            db,
            CharacterCreate(
                novel_id=novel_id,
                name=name,
                role="配角",
                faction=chosen_faction,
                description=_build_character_description_template("配角", chosen_faction),
            ),
        )
        faction_counts[chosen_faction] = faction_counts.get(chosen_faction, 0) + 1
        refreshed_total += 1
        applied_ops.append({
            "action": "ensure_character_scale",
            "character_id": char.id,
            "name": char.name,
            "faction": chosen_faction,
        })

    return applied_ops


def _map_character_action_to_tool(action: str) -> str:
    key = str(action or "").strip().lower()
    mapping = {
        "create_character": "create_character_tool",
        "upsert_character": "create_character_tool",
        "ensure_faction_representative": "create_character_tool",
        "ensure_character_scale": "create_character_tool",
        "update_character": "update_character_tool",
        "assign_faction": "update_character_tool",
        "delete_character": "delete_character_tool",
        "create_relationship": "create_character_relationship_tool",
        "upsert_relationship": "create_character_relationship_tool",
        "update_relationship": "update_character_relationship_tool",
        "delete_relationship": "delete_character_relationship_tool",
        "generate_avatar": "generate_character_avatar_tool",
        "skip_generate_avatar": "generate_character_avatar_tool",
        "generate_avatar_failed": "generate_character_avatar_tool",
        "skip_world_alignment": "get_world_setting_tool",
    }
    return mapping.get(key, "list_characters_tool")


def _build_character_agent_summary(agent_name: str, result: Dict[str, Any]) -> str:
    parsed_summary = str(result.get("summary") or "").strip()
    applied_ops = result.get("applied_operations") if isinstance(result.get("applied_operations"), list) else []
    complexity_profile = result.get("complexity_profile") if isinstance(result.get("complexity_profile"), dict) else {}
    distribution_profile = result.get("distribution_profile") if isinstance(result.get("distribution_profile"), dict) else {}
    lines = [f"{agent_name}执行完成。"]
    if complexity_profile:
        lines.append(
            f"复杂度目标：{complexity_profile.get('level', '未知')} "
            f"(角色≥{complexity_profile.get('target_characters', 0)}，关系≥{complexity_profile.get('target_relationships', 0)})。"
        )
    by_faction = distribution_profile.get("target_characters_by_faction") if isinstance(distribution_profile, dict) else {}
    if isinstance(by_faction, dict) and by_faction:
        ranking = sorted(by_faction.items(), key=lambda item: int(item[1] or 0), reverse=True)
        lines.append("阵营角色配比：" + "；".join([f"{name}{count}人" for name, count in ranking[:8]]) + "。")
    if parsed_summary:
        lines.append(f"摘要：{parsed_summary}")
    if applied_ops:
        lines.append("本次执行动作：")
        for op in applied_ops[:12]:
            action = str(op.get("action") or "").strip()
            name = str(op.get("name") or "").strip()
            relation_type = str(op.get("relation_type") or "").strip()
            source_name = str(op.get("source_name") or "").strip()
            target_name = str(op.get("target_name") or "").strip()
            details = " / ".join([part for part in [name, relation_type, source_name, target_name] if part])
            lines.append(f"- {action}{f'（{details}）' if details else ''}")
    character_result = result.get("character_result") if isinstance(result.get("character_result"), dict) else {}
    total = int(character_result.get("total") or 0)
    rel_total = int(character_result.get("relationship_total") or 0)
    characters = character_result.get("characters") if isinstance(character_result.get("characters"), list) else []
    allowed_factions = [str(item).strip() for item in (character_result.get("allowed_factions") or []) if str(item).strip()]
    covered_factions = {str((item or {}).get("faction") or "").strip() for item in characters if str((item or {}).get("faction") or "").strip()}
    linked_by_faction_count = len([item for item in characters if str((item or {}).get("faction") or "").strip()])
    linked_by_entry_count = len([item for item in characters if int((item or {}).get("world_association_count") or 0) > 0])
    missing_factions = [name for name in allowed_factions if name not in covered_factions]
    avatar_total = len([item for item in characters if str(item.get("avatar") or "").strip()])
    generated_avatar_count = len([op for op in applied_ops if str(op.get("action") or "").strip() == "generate_avatar"])
    if generated_avatar_count > 0:
        lines.append(f"本次头像生成：{generated_avatar_count} 个。")
    if allowed_factions:
        lines.append(
            f"阵营覆盖：{len(covered_factions)}/{len(allowed_factions)}，"
            f"已绑定阵营角色 {linked_by_faction_count}/{total}。"
        )
        if missing_factions:
            lines.append("仍待覆盖阵营：" + "、".join(missing_factions[:8]) + "。")
    lines.append(f"世界条目关联角色：{linked_by_entry_count}/{total}。")
    lines.append(f"当前角色库：角色 {total}，关系 {rel_total}，有头像角色 {avatar_total}。")
    return "\n".join(lines)


def _dedupe_valid_intents(intents: Any) -> List[str]:
    raw_items = intents if isinstance(intents, list) else []
    output: List[str] = []
    seen = set()
    for item in raw_items:
        key = str(item or "").strip()
        if key not in INTENT_KEY_TO_META:
            continue
        if key in seen:
            continue
        seen.add(key)
        output.append(key)
    return output


def _extract_requested_intents_by_keywords(query: str) -> List[str]:
    text = (query or "").lower()

    def _contains_any(keywords: List[str]) -> bool:
        return any(keyword in text for keyword in (keywords or []))

    def _is_explicit_chapter_writing_query() -> bool:
        # 仅当出现“写正文/续写/重写/扩写/缩写”等动作时，才视为章节创作意图。
        if _contains_any(CHAPTER_WRITING_ACTION_MARKERS):
            return True
        writing_patterns = [
            r"(写|续写|重写|扩写|缩写|改写|润色|生成).{0,8}(正文|第\s*\d+\s*章|章节)",
            r"(第\s*\d+\s*章).{0,8}(写|续写|重写|扩写|缩写|改写|润色|生成)",
        ]
        return any(re.search(pattern, text) for pattern in writing_patterns)

    def _is_outline_hierarchy_request() -> bool:
        return _contains_any(OUTLINE_HIERARCHY_MARKERS)

    hits: List[str] = []
    for intent_key in INTENT_DEPENDENCY_ORDER:
        keywords = INTENT_MULTI_KEYWORDS.get(intent_key) or []
        if intent_key == "chapter_writing":
            # “章节细纲/章纲”属于大纲体系，不等于章节正文创作。
            if _is_explicit_chapter_writing_query():
                hits.append(intent_key)
            continue
        if intent_key == "outline_pipeline":
            if _contains_any(keywords):
                hits.append(intent_key)
            continue
        if _contains_any(keywords):
            hits.append(intent_key)

    # 冲突消歧：若用户仅在描述大纲层级（总纲/分卷/细纲），不应被识别为章节正文创作。
    if "outline_pipeline" in hits and "chapter_writing" in hits and _is_outline_hierarchy_request():
        if not _is_explicit_chapter_writing_query():
            hits = [item for item in hits if item != "chapter_writing"]

    return _dedupe_valid_intents(hits)


def _sort_intents_by_dependency(intents: List[str]) -> List[str]:
    return sorted(
        _dedupe_valid_intents(intents),
        key=lambda key: INTENT_PRIORITY_INDEX.get(key, 10_000),
    )


def _normalize_requested_intents(parsed: Optional[Dict[str, Any]], query: str) -> List[str]:
    parsed_obj = parsed if isinstance(parsed, dict) else {}
    parsed_classification = str(parsed_obj.get("classification", "")).strip()
    parsed_requested = _dedupe_valid_intents(parsed_obj.get("requested_intents"))
    keyword_requested = _extract_requested_intents_by_keywords(query)

    merged: List[str] = []
    for intent_key in parsed_requested + keyword_requested:
        if intent_key not in merged:
            merged.append(intent_key)

    if parsed_classification in INTENT_KEY_TO_META and parsed_classification != "other" and parsed_classification not in merged:
        merged.append(parsed_classification)

    if not merged:
        if parsed_classification in INTENT_KEY_TO_META:
            merged = [parsed_classification]
        else:
            merged = ["other"]

    merged = _dedupe_valid_intents(merged)
    if len(merged) > 1 and "other" in merged:
        merged = [item for item in merged if item != "other"]

    # 二次消歧：LLM 若把“章节细纲”误归到 chapter_writing，这里统一纠正为 outline_pipeline。
    text = (query or "").lower()
    if "outline_pipeline" in merged and "chapter_writing" in merged:
        has_outline_hierarchy = any(marker in text for marker in OUTLINE_HIERARCHY_MARKERS)
        has_explicit_writing_action = any(marker in text for marker in CHAPTER_WRITING_ACTION_MARKERS) or any(
            re.search(pattern, text) for pattern in [
                r"(写|续写|重写|扩写|缩写|改写|润色|生成).{0,8}(正文|第\s*\d+\s*章|章节)",
                r"(第\s*\d+\s*章).{0,8}(写|续写|重写|扩写|缩写|改写|润色|生成)",
            ]
        )
        if has_outline_hierarchy and not has_explicit_writing_action:
            merged = [item for item in merged if item != "chapter_writing"]

    if not merged:
        merged = ["other"]
    if merged == ["other"]:
        return merged
    return _sort_intents_by_dependency(merged)


def _expand_intent_dependencies(intent_key: str, plan: List[str]) -> None:
    parent = INTENT_PARENT_MAP.get(intent_key)
    if parent:
        _expand_intent_dependencies(parent, plan)
    if intent_key not in plan:
        plan.append(intent_key)


def _build_intent_execution_plan(requested_intents: List[str]) -> List[str]:
    normalized = _sort_intents_by_dependency([item for item in requested_intents if item != "other"])
    if not normalized:
        return ["other"]

    plan: List[str] = []
    for intent_key in normalized:
        _expand_intent_dependencies(intent_key, plan)
    return plan or ["other"]


def _select_primary_intent(parsed_classification: str, requested_intents: List[str]) -> str:
    if parsed_classification in INTENT_KEY_TO_META and parsed_classification != "other":
        return parsed_classification
    ranked = [item for item in requested_intents if item in INTENT_PRIORITY_INDEX]
    if ranked:
        ranked.sort(key=lambda key: INTENT_PRIORITY_INDEX.get(key, -1))
        return ranked[-1]
    return "other"


def _heuristic_intent(query: str) -> Dict[str, Any]:
    requested_intents = _extract_requested_intents_by_keywords(query)
    if not requested_intents:
        requested_intents = ["other"]
    primary_intent = requested_intents[-1] if requested_intents and requested_intents != ["other"] else "other"
    execution_plan = _build_intent_execution_plan(requested_intents)

    return {
        "classification": primary_intent,
        "primary_intent": primary_intent,
        "requested_intents": requested_intents,
        "execution_plan": execution_plan,
        "confidence": 0.55,
        "reasoning": "heuristic_fallback",
        "slots": {
            "novel_title": None,
            "genres": [],
            "selling_points": [],
            "target_word_count": None,
            "novel_id": None,
            "chapter_start": 1,
            "chapter_count": 1,
        },
    }


def _extract_text_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if text:
                    parts.append(str(text))
        return "\n".join(parts).strip()
    return ""


def _get_introducer_tools():
    return [tool for tool in ALL_TOOLS if tool.name in INTRODUCER_ALLOWED_TOOL_NAMES]


async def _run_tvly_inspiration_search(
    query: str,
    max_results: int = 4,
    search_depth: str = "basic",
) -> str:
    cleaned_query = str(query or "").strip()
    if not cleaned_query:
        return ""

    tvly_tool = next((item for item in ALL_TOOLS if item.name == "tvly_web_search_tool"), None)
    if tvly_tool is not None:
        try:
            result = await tvly_tool.ainvoke({
                "query": cleaned_query,
                "max_results": max(1, min(int(max_results or 4), 10)),
                "search_depth": "advanced" if str(search_depth or "").lower() == "advanced" else "basic",
            })
            return str(result or "").strip()
        except Exception:
            return ""

    fallback_tool = next((item for item in ALL_TOOLS if item.name == "web_search_tool"), None)
    if fallback_tool is not None:
        try:
            result = await fallback_tool.ainvoke({
                "query": cleaned_query,
                "search_type": "general",
            })
            return str(result or "").strip()
        except Exception:
            return ""
    return ""


# ================== 创作链路 API ==================

@router.get("/{task_id}/chain", response_model=Dict[str, Any])
async def get_task_creation_chain(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取任务的创作链路日志

    返回创作过程中的所有决策、工具调用、伏笔处理等信息
    """
    from app.models.creation_chain import CreationChainService

    service = CreationChainService(db)
    logs = service.get_task_chain(task_id)

    return {
        "task_id": task_id,
        "logs": [log.to_dict() for log in logs],
        "total": len(logs)
    }


@router.get("/{task_id}/chain/summary", response_model=Dict[str, Any])
async def get_task_chain_summary(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取任务创作链路的统计摘要
    """
    from app.models.creation_chain import CreationChainService, LogType

    service = CreationChainService(db)
    logs = service.get_task_chain(task_id)

    summary = {
        "task_id": task_id,
        "total_logs": len(logs),
        "tool_calls": len([l for l in logs if l.log_type == LogType.TOOL_CALL]),
        "foreshadows": len([l for l in logs if l.log_type == LogType.FORESHADOW]),
        "word_count_checks": len([l for l in logs if l.log_type == LogType.WORD_COUNT]),
        "cool_points": len([l for l in logs if l.log_type == LogType.COOL_POINT]),
        "style_applications": len([l for l in logs if l.log_type == LogType.STYLE]),
        "errors": len([l for l in logs if l.log_type == LogType.ERROR]),
        "foreshadow_actions": {
            "created": len([l for l in logs if l.foreshadow_action == "create"]),
            "strengthened": len([l for l in logs if l.foreshadow_action == "strengthen"]),
            "payoff": len([l for l in logs if l.foreshadow_action == "payoff"]),
            "closed": len([l for l in logs if l.foreshadow_action == "close"])
        },
        "word_count_achievement_rate": 0.0
    }

    # 计算字数达标率
    wc_logs = [l for l in logs if l.log_type == LogType.WORD_COUNT]
    if wc_logs:
        achieved = len([l for l in wc_logs if l.word_count_status == "achieved"])
        summary["word_count_achievement_rate"] = achieved / len(wc_logs)

    # 工具调用统计
    tool_calls = [l for l in logs if l.log_type == LogType.TOOL_CALL]
    tool_stats = {}
    for t in tool_calls:
        name = t.tool_name or "unknown"
        if name not in tool_stats:
            tool_stats[name] = {"total": 0, "success": 0, "failed": 0}
        tool_stats[name]["total"] += 1
        if t.tool_status == "success":
            tool_stats[name]["success"] += 1
        else:
            tool_stats[name]["failed"] += 1
    summary["tool_stats"] = tool_stats

    return summary


@router.get("/novels/{novel_id}/chain", response_model=Dict[str, Any])
async def get_novel_creation_chain(
    novel_id: str,
    limit: int = Query(100, ge=1, le=500),
    log_types: Optional[str] = Query(None, description="Comma-separated log types to filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取小说的创作链路日志

    参数：
    - novel_id: 小说ID
    - limit: 返回数量限制
    - log_types: 过滤的日志类型（逗号分隔）
    """
    from app.models.creation_chain import CreationChainService

    service = CreationChainService(db)

    types_filter = None
    if log_types:
        types_filter = [t.strip() for t in log_types.split(",")]

    logs = service.get_novel_chain(novel_id, limit=limit, log_types=types_filter)

    return {
        "novel_id": novel_id,
        "logs": [log.to_dict() for log in logs],
        "total": len(logs)
    }


@router.get("/novels/{novel_id}/chain/summary", response_model=Dict[str, Any])
async def get_novel_chain_summary(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取小说创作链路的统计摘要
    """
    from app.models.creation_chain import CreationChainService

    service = CreationChainService(db)
    summary = service.get_chain_summary(novel_id)

    return summary


# ================== 原有 API ==================

@router.get("/{task_id}/stream")
async def stream_task_events(task_id: str):
    """
    Server-Sent Events (SSE) endpoint for real-time task updates.
    """
    async def event_generator():
        queue = stream_manager.get_queue(task_id)
        try:
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15.0)
                    
                    event_type = message.get("event")
                    event_data = message.get("data") # Already json dumped string
                    
                    yield f"event: {event_type}\ndata: {event_data}\n\n"
                    
                    if event_type == "workflow_end" or event_type == "error" or event_type == "task_error":
                        break
                        
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    
        except asyncio.CancelledError:
            pass

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/intent-recognize", response_model=Dict[str, Any])
async def recognize_intent(
    request: IntentRecognizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    基于大模型的意图识别与参数抽取
    """
    query = (request.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    history_text = "\n".join(request.conversation_history or [])
    system_prompt = """
你是小说创作工作流的“意图识别器”。
你的任务：根据用户输入识别“主意图 + 多意图列表”，并抽取关键参数。

可选意图：
1) novel_init：立项与初始化（创建新小说：书名/题材/卖点/目标字数）
2) character_mgmt：角色创建与维护
3) world_building：世界观构建与维护
4) outline_pipeline：大纲体系创建与优化
5) chapter_writing：章节创作（新写/续写/重写/扩写/缩写）
6) other：其他意图

依赖优先级链路（前置 -> 后置）：
novel_init -> world_building -> character_mgmt -> outline_pipeline -> chapter_writing

当用户一句话中包含多个意图时：
- `requested_intents` 输出用户显式提到的意图列表（去重）
- `execution_plan` 输出按依赖补齐后的执行顺序（去重、可直接用于串行执行）
- `classification` 表示主意图（通常是用户最终目标意图）

判定细则（必须严格遵守）：
- “总纲 / 分卷大纲 / 章纲 / 细纲 / 章节细纲”全部属于 `outline_pipeline`，不要拆成多个意图。
- 只有当用户明确要求“写正文/续写/重写/扩写/缩写/改写章节内容”时，才标记 `chapter_writing`。
- 若用户只是在描述大纲层级（例如“设计总纲、分卷大纲、章节细纲”），这仍是单一意图：`outline_pipeline`。
- 多意图仅在用户明确提出跨分支任务时输出（例如“先立项，再建世界观，再写章节”）。

严格输出 JSON，不要输出其它文本。结构：
{
  "classification": "novel_init|character_mgmt|world_building|outline_pipeline|chapter_writing|other",
  "primary_intent": "novel_init|character_mgmt|world_building|outline_pipeline|chapter_writing|other",
  "requested_intents": ["novel_init|character_mgmt|world_building|outline_pipeline|chapter_writing|other"],
  "execution_plan": ["novel_init|world_building|character_mgmt|outline_pipeline|chapter_writing|other"],
  "confidence": 0.0-1.0,
  "reasoning": "简短理由",
  "slots": {
    "novel_title": "string|null",
    "genres": ["string"],
    "selling_points": ["string"],
    "target_word_count": 0,
    "novel_id": "string|null",
    "chapter_start": 1,
    "chapter_count": 1
  }
}
""".strip()

    user_input = f"history:\n{history_text}\n\nquery:\n{query}"

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    if not parsed:
        parsed = _heuristic_intent(query)

    requested_intents = _normalize_requested_intents(parsed, query)
    execution_plan = _build_intent_execution_plan(requested_intents)
    raw_classification = str(parsed.get("classification", "other")).strip()
    classification = _select_primary_intent(raw_classification, requested_intents)
    if classification not in INTENT_KEY_TO_META:
        classification = "other"

    confidence = parsed.get("confidence", 0.0)
    try:
        confidence = float(confidence)
    except Exception:
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    slots = parsed.get("slots") if isinstance(parsed.get("slots"), dict) else {}
    genres = slots.get("genres") if isinstance(slots.get("genres"), list) else []
    selling_points = slots.get("selling_points") if isinstance(slots.get("selling_points"), list) else []

    target_word_count = slots.get("target_word_count")
    try:
        target_word_count = int(target_word_count) if target_word_count is not None else None
    except Exception:
        target_word_count = None

    chapter_start = slots.get("chapter_start", 1)
    chapter_count = slots.get("chapter_count", 1)
    try:
        chapter_start = max(1, int(chapter_start))
    except Exception:
        chapter_start = 1
    try:
        chapter_count = max(1, int(chapter_count))
    except Exception:
        chapter_count = 1

    meta = INTENT_KEY_TO_META[classification]
    return {
        "classificationId": meta["id"],
        "classification": classification,
        "primary_intent": classification,
        "classificationName": meta["name"],
        "requested_intents": requested_intents,
        "execution_plan": execution_plan,
        "confidence": confidence,
        "reasoning": parsed.get("reasoning", ""),
        "slots": {
            "novel_title": slots.get("novel_title"),
            "genres": genres,
            "selling_points": selling_points,
            "target_word_count": target_word_count,
            "novel_id": slots.get("novel_id"),
            "chapter_start": chapter_start,
            "chapter_count": chapter_count
        }
    }


@router.post("/novel-init-completeness", response_model=Dict[str, Any])
async def check_novel_init_completeness(
    request: NovelInitCompletenessRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = (request.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    history_text = "\n".join(request.conversation_history or [])
    base_slots = _normalize_novel_init_slots(request.slots)

    system_prompt = """
你是“小说立项信息完整性判断器”。
请判断用户当前信息是否足以创建一部新小说。

创建所需关键字段：
1) novel_title（书名）
2) synopsis（小说简介，80-260字）
3) genres（题材，数组）
4) selling_points（卖点，数组）
5) target_word_count（目标字数，正整数）

输出必须是严格 JSON，不要输出其他文本，结构：
{
  "is_enough": true/false,
  "reasoning": "简短理由",
  "normalized_slots": {
    "novel_title": "string",
    "genres": ["string"],
    "selling_points": ["string"],
    "target_word_count": 120000,
    "status": "连载中",
    "synopsis": "string"
  },
  "missing_keys": ["novel_title", "genres"],
  "required_fields": [
    {
      "key": "novel_title",
      "label": "书名",
      "required": true,
      "type": "text",
      "placeholder": "请输入小说书名",
      "value": ""
    }
  ]
}
""".strip()

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"query:\n{query}\n\n"
        f"current_slots:\n{json.dumps(base_slots, ensure_ascii=False)}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    parsed_slots = parsed.get("normalized_slots") if isinstance(parsed, dict) and isinstance(parsed.get("normalized_slots"), dict) else {}
    normalized_slots = _normalize_novel_init_slots({**base_slots, **parsed_slots})

    missing_keys = []
    for key in NOVEL_INIT_REQUIRED_KEYS:
        value = normalized_slots.get(key)
        if key in ("genres", "selling_points"):
            if not isinstance(value, list) or len(value) == 0:
                missing_keys.append(key)
        elif key == "target_word_count":
            if not isinstance(value, int) or value <= 0:
                missing_keys.append(key)
        else:
            if not value:
                missing_keys.append(key)

    llm_missing = parsed.get("missing_keys") if isinstance(parsed, dict) and isinstance(parsed.get("missing_keys"), list) else []
    for key in llm_missing:
        if isinstance(key, str) and key in NOVEL_INIT_REQUIRED_KEYS and key not in missing_keys:
            missing_keys.append(key)

    llm_required_fields = parsed.get("required_fields") if isinstance(parsed, dict) and isinstance(parsed.get("required_fields"), list) else []
    required_fields = []
    for item in llm_required_fields:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        if key not in NOVEL_INIT_REQUIRED_KEYS:
            continue
        required_fields.append({
            "key": key,
            "label": str(item.get("label") or ""),
            "required": bool(item.get("required", True)),
            "type": str(item.get("type") or "text"),
            "placeholder": str(item.get("placeholder") or "请输入"),
            "value": str(item.get("value") or ""),
        })
    if not required_fields:
        required_fields = _build_required_fields_from_slots(normalized_slots, missing_keys)

    is_enough = len(missing_keys) == 0
    return {
        "is_enough": is_enough,
        "reasoning": parsed.get("reasoning", "") if isinstance(parsed, dict) else "",
        "normalized_slots": normalized_slots,
        "missing_keys": missing_keys,
        "required_fields": required_fields,
    }


@router.post("/novel-init-autofill", response_model=Dict[str, Any])
async def autofill_novel_init_info(
    request: NovelInitAutofillRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = (request.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    history_text = "\n".join(request.conversation_history or [])
    base_slots = _normalize_novel_init_slots(request.slots)
    required_keys = []
    if isinstance(request.required_fields, list):
        for field in request.required_fields:
            if isinstance(field, dict):
                key = str(field.get("key") or "").strip()
                if key in NOVEL_INIT_REQUIRED_KEYS and key not in required_keys:
                    required_keys.append(key)
    if not required_keys:
        required_keys = NOVEL_INIT_REQUIRED_KEYS[:]

    system_prompt = """
你是“小说初始化信息补全器”。
请基于用户输入和已有槽位，补全缺失信息，保证可直接用于新小说创建。

约束：
1) novel_title 必须是可读书名；
2) genres 必须是非空数组；
3) selling_points 必须是非空数组；
4) target_word_count 必须是正整数；
5) status 默认“连载中”；
6) synopsis 生成 80-220 字简要简介。

只输出严格 JSON：
{
  "reasoning": "简短说明",
  "normalized_slots": {
    "novel_title": "string",
    "genres": ["string"],
    "selling_points": ["string"],
    "target_word_count": 120000,
    "status": "连载中",
    "synopsis": "string",
    "cover_prompt": "string"
  }
}
""".strip()

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"query:\n{query}\n\n"
        f"required_keys:\n{json.dumps(required_keys, ensure_ascii=False)}\n\n"
        f"current_slots:\n{json.dumps(base_slots, ensure_ascii=False)}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    parsed_slots = parsed.get("normalized_slots") if isinstance(parsed, dict) and isinstance(parsed.get("normalized_slots"), dict) else {}
    merged = _normalize_novel_init_slots({**base_slots, **parsed_slots})

    if not merged.get("novel_title"):
        merged["novel_title"] = "未命名小说"
    if not merged.get("genres"):
        merged["genres"] = ["现代言情"]
    if not merged.get("selling_points"):
        merged["selling_points"] = ["高概念冲突", "情感成长线"]
    if not isinstance(merged.get("target_word_count"), int) or merged["target_word_count"] <= 0:
        merged["target_word_count"] = 120000
    if not merged.get("status"):
        merged["status"] = "连载中"
    if not merged.get("synopsis"):
        merged["synopsis"] = f"《{merged['novel_title']}》围绕“{'、'.join(merged['selling_points'][:2])}”展开，在{('、'.join(merged['genres'][:2]))}题材下推进人物命运与核心冲突。"

    filled_keys = []
    for key in NOVEL_INIT_REQUIRED_KEYS:
        value = merged.get(key)
        if key in ("genres", "selling_points"):
            if isinstance(value, list) and len(value) > 0:
                filled_keys.append(key)
        elif key == "target_word_count":
            if isinstance(value, int) and value > 0:
                filled_keys.append(key)
        else:
            if value:
                filled_keys.append(key)

    return {
        "reasoning": parsed.get("reasoning", "") if isinstance(parsed, dict) else "",
        "normalized_slots": merged,
        "filled_keys": filled_keys,
    }


@router.post("/novel-init-execute", response_model=Dict[str, Any])
async def execute_novel_init(
    request: NovelInitExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = (request.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    history_text = "\n".join(request.conversation_history or [])
    base_slots = _normalize_novel_init_slots(request.slots)

    system_prompt = """
你是“小说初始化智能体参数整理器”。
请根据用户输入和当前槽位，产出可直接用于小说初始化创建的最终参数。
输出严格 JSON：
{
  "title": "string",
  "synopsis": "80-260字简介",
  "genres": ["string"],
  "selling_points": ["string"],
  "target_word_count": 120000,
  "status": "连载中|已完结",
  "cover_prompt": "用于生成封面的图像提示词（可选）"
}
""".strip()

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"query:\n{query}\n\n"
        f"slots:\n{json.dumps(base_slots, ensure_ascii=False)}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    merged_slots = _normalize_novel_init_slots({
        **base_slots,
        **(parsed if isinstance(parsed, dict) else {}),
    })

    title = merged_slots.get("novel_title") or str((parsed or {}).get("title") or "").strip() or "未命名小说"
    genres = _normalize_string_list((parsed or {}).get("genres")) or merged_slots.get("genres") or ["现代言情"]
    selling_points = _normalize_string_list((parsed or {}).get("selling_points")) or merged_slots.get("selling_points") or ["高概念冲突", "人物成长"]
    target_word_count = _normalize_positive_int((parsed or {}).get("target_word_count"), merged_slots.get("target_word_count")) or 120000
    status = str((parsed or {}).get("status") or merged_slots.get("status") or "连载中").strip() or "连载中"
    synopsis = str((parsed or {}).get("synopsis") or merged_slots.get("synopsis") or "").strip()
    if not synopsis:
        synopsis = f"《{title}》聚焦{'、'.join(selling_points[:2])}，以{'、'.join(genres[:2])}题材推进主线冲突与人物成长。"

    created_novel = novel_service.create_novel(
        db=db,
        title=title,
        synopsis=synopsis,
        expected_word_count=target_word_count,
        genres=genres,
        status=status,
        user_id=current_user.id,
    )

    cover_url = ""
    cover_error = ""
    if request.generate_cover:
        try:
            cover_url = await image_service.generate_novel_cover(title, synopsis, db, user_id=current_user.id)
            if cover_url:
                created_novel.cover_image = cover_url
                db.commit()
                db.refresh(created_novel)
        except Exception as error:
            cover_error = str(error)

    return {
        "novel_init_result": {
            "novel_id": created_novel.id,
            "title": created_novel.title,
            "synopsis": created_novel.synopsis,
            "genres": created_novel.genres or [],
            "selling_points": selling_points,
            "target_word_count": created_novel.expected_word_count,
            "status": created_novel.status,
            "cover_image": created_novel.cover_image or cover_url or None,
            "cover_generation_error": cover_error or None,
            "created_novel": _serialize_novel(created_novel),
        }
    }


@router.post("/world-design", response_model=Dict[str, Any])
async def run_world_designer(
    request: WorldDesignerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")

    categories = world_service.get_categories_by_novel(db, novel_id)
    if not categories:
        categories = world_service.init_preset_categories(db, novel_id)

    history_text = "\n".join(request.conversation_history or [])
    world_context = _serialize_world_context(db, novel_id)
    novel_basic = _serialize_novel(novel)
    complexity_profile = _build_world_complexity_profile(novel_basic.get("expected_word_count"))
    character_names = _get_novel_character_names(db, novel_id)
    entry_count_by_category: Dict[str, int] = {}
    for item in world_context.get("entries", []):
        category_id = str(item.get("category_id") or "")
        if category_id:
            entry_count_by_category[category_id] = entry_count_by_category.get(category_id, 0) + 1
    existing_categories = [
        {
            "id": str(cat.get("id") or ""),
            "name": str(cat.get("name") or ""),
            "is_preset": bool(cat.get("is_preset")),
            "entry_count": entry_count_by_category.get(str(cat.get("id") or ""), 0),
        }
        for cat in world_context.get("categories", [])
    ]
    distribution_profile = _build_world_design_distribution_profile(
        novel_basic=novel_basic,
        query=query,
        existing_categories=existing_categories,
        profile=complexity_profile,
    )
    distribution_plan = distribution_profile.get("target_entries_by_category") if isinstance(distribution_profile, dict) else {}
    distribution_text = "；".join(
        [f"{name}≈{count}条" for name, count in distribution_plan.items()]
    ) or "按题材与冲突重点动态分配"
    complexity_instruction = (
        f"- 当前目标字数：{complexity_profile['expected_word_count']} 字\n"
        f"- 复杂度等级：{complexity_profile['level']}\n"
        f"- 分类目标下限：{complexity_profile['target_categories']} 个有效分类\n"
        f"- 条目目标下限：{complexity_profile['target_entries']} 条有效设定条目\n"
        f"- 重点配比建议（非均匀）：{distribution_text}"
    )

    system_prompt = """
你是“世界观设计师智能体”，目标是产出“完整 + 新颖 + 可执行落库”的世界观方案。

你需要以“资深世界观架构专家”的方式工作，确保设定既可读、可用，又能长期支撑连载体量。

完整性标准（必须覆盖）：
1) 宏观环境：时代/地理/生态；
2) 权力与资源：政治势力、组织关系、经济资源流；
3) 规则系统：力量/科技/法则及其限制、代价、边界；
4) 社会文化：价值观、风俗、语言、制度；
5) 历史与因果：关键历史事件、当下冲突来源；
6) 角色可用性：至少包含能直接驱动剧情的设定钩子。

创新要求：
- 至少提出 2 个“区别于常规套路”的机制或反转点；
- 不能只堆名词，必须说明该设定如何影响冲突推进。

命名约束（必须遵守）：
- 世界观条目中禁止出现具体角色姓名；
- 若涉及人物，只能使用“主角/关键角色/某势力成员”等角色类型称呼；
- 分类项是“维度”，条目项是“具体设定”，二者不可混用。

分类治理要求：
- 必须先审阅 existing_categories（当前已有分类清单）；
- 先判断“保留/新增/删除”的分类计划，再输出 operations；
- 不得创建与现有分类语义重复的分类；
- 如发现冗余分类，可使用 delete_category 删除。

动态复杂度要求（必须遵守）：
{complexity_instruction}
- 目标条目数是最低要求，不是上限；若用户指令要求更丰富，可继续增加。
- 长篇/超长篇/史诗级小说，必须覆盖更多分类维度，避免“少分类+少条目”的简化方案。
- 条目数禁止在各分类机械平均分配，必须体现“主冲突相关分类更高密度、背景支撑分类更轻量”的差异化结构。

专家方法论（请融入设计过程）：
1) 约束优先：规则/能力必须写清边界、代价与反制路径，避免“无成本设定”削弱冲突。
2) 资源冲突化：将关键资源（权力、技术、能源、信息、血脉/天赋）与阵营利益绑定，形成可持续博弈。
3) 历史分层：至少包含“远因历史 + 近因事件 + 当前导火索”三层因果链。
4) 文化摩擦：通过价值观/制度/习俗差异制造真实摩擦，而不是只靠外部战斗冲突。
5) 连续性可追踪：设定应可被章节持续引用与回收，避免一次性装饰条目。

工具约束（非常重要）：
- 只能输出以下操作：create_category / ensure_category / delete_category / upsert_entry / update_entry / delete_entry
- 优先复用已有分类，不要创建语义重复分类；
- 分类命名尽量使用系统既有分类（时代背景、力量体系、势力组织、种族物种、规则法则、历史事件、地理位置、文化习俗）。
- 允许在灵感不足时调用 tvly_web_search_tool（或 web_search_tool）进行联网检索后再输出 operations。

只输出严格 JSON：
{
  "summary": "设计摘要",
  "category_plan": {
    "keep": ["规则法则"],
    "add": ["势力组织"],
    "delete": ["重复旧分类"]
  },
  "operations": [
    {"action":"ensure_category","category_name":"规则法则","icon":"rule"},
    {"action":"delete_category","category_name":"旧规则体系"},
    {"action":"upsert_entry","category_name":"规则法则","entry_name":"灵力衰减律","description":"...","tags":["限制","代价"]},
    {"action":"upsert_entry","category_name":"势力组织","entry_name":"灰烬议会","description":"...","tags":["政治","冲突"]},
    {"action":"update_entry","entry_name":"旧条目名","description":"优化后的描述","tags":["优化"]},
    {"action":"delete_entry","entry_name":"重复条目名"}
  ]
}
""".replace("{complexity_instruction}", complexity_instruction).strip()

    external_inspiration = await _run_tvly_inspiration_search(
        query=f"小说世界观设定灵感：{query}",
        max_results=4,
        search_depth="advanced",
    )

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"user_query:\n{query}\n\n"
        f"novel_basic:\n{json.dumps(novel_basic, ensure_ascii=False)}\n\n"
        f"complexity_profile:\n{json.dumps(complexity_profile, ensure_ascii=False)}\n\n"
        f"distribution_profile:\n{json.dumps(distribution_profile, ensure_ascii=False)}\n\n"
        f"existing_categories:\n{json.dumps(existing_categories, ensure_ascii=False)}\n\n"
        f"world_context:\n{json.dumps(world_context, ensure_ascii=False)}\n\n"
        f"external_inspiration:\n{external_inspiration or '（无）'}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    operations = parsed.get("operations") if isinstance(parsed, dict) and isinstance(parsed.get("operations"), list) else []
    if not operations:
        operations = [
            {"action": "ensure_category", "category_name": "规则法则", "icon": "rule"},
            {
                "action": "upsert_entry",
                "category_name": "规则法则",
                "entry_name": f"{novel.title}核心规则约束",
                "description": "定义主角能力与代价边界，确保冲突可持续升级。",
                "tags": ["规则", "限制", "主线冲突"],
            },
            {
                "action": "upsert_entry",
                "category_name": "历史事件",
                "entry_name": "裂界战争遗产",
                "description": "上一代战争遗留制度与资源分配问题，作为当前冲突根源。",
                "tags": ["历史", "冲突源"],
            },
        ]
    operations = _sanitize_world_operations_without_character_names(operations, character_names)
    operations = _ensure_world_design_complexity_operations(
        operations=operations,
        existing_categories=existing_categories,
        profile=complexity_profile,
        distribution_profile=distribution_profile,
    )

    max_ops = max(20, int(complexity_profile.get("target_entries") or 0) + 12)
    applied_ops = _apply_world_operations(db, novel_id, operations, max_ops=max_ops)
    refreshed_world = _serialize_world_context(db, novel_id)
    return {
        "world_result": refreshed_world,
        "summary": parsed.get("summary", "") if isinstance(parsed, dict) else "",
        "applied_operations": applied_ops,
        "complexity_profile": complexity_profile,
        "distribution_profile": distribution_profile,
        "external_inspiration": external_inspiration or "",
        "available_tools": WORLD_EXPERT_TOOL_NAMES,
    }


@router.post("/world-optimize", response_model=Dict[str, Any])
async def run_world_optimizer(
    request: WorldOptimizerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")

    history_text = "\n".join(request.conversation_history or [])
    world_context = _serialize_world_context(db, novel_id)
    novel_basic = _serialize_novel(novel)
    character_names = _get_novel_character_names(db, novel_id)
    entry_count_by_category: Dict[str, int] = {}
    for item in world_context.get("entries", []):
        category_id = str(item.get("category_id") or "")
        if category_id:
            entry_count_by_category[category_id] = entry_count_by_category.get(category_id, 0) + 1
    existing_categories = [
        {
            "id": str(cat.get("id") or ""),
            "name": str(cat.get("name") or ""),
            "is_preset": bool(cat.get("is_preset")),
            "entry_count": entry_count_by_category.get(str(cat.get("id") or ""), 0),
        }
        for cat in world_context.get("categories", [])
    ]

    system_prompt = """
你是“世界观优化专家智能体”。
任务：在不破坏主线的前提下，修复世界观漏洞、去重、增强冲突驱动能力。

优化检查点：
1) 一致性：规则是否自洽，有无前后冲突；
2) 冗余度：分类或条目是否重复、可合并；
3) 剧情驱动：每个关键设定是否服务冲突与人物选择；
4) 创新度：是否具备新颖机制，而非模板化陈词。

分类治理要求：
- 必须先执行“分类盘点”（等价于调用 list_world_categories_tool）并审阅 existing_categories；
- 优先合并/删除冗余分类，不要盲目新增分类；
- 可删除冗余分类。

命名约束（必须遵守）：
- 世界观条目中禁止出现具体角色姓名；
- 若涉及人物，只能使用“主角/关键角色/某势力成员”等角色类型称呼；
- 分类项与条目项严格区分，禁止把条目名当分类名去删除。

工具约束：
- 只能输出 create_category / ensure_category / delete_category / upsert_entry / update_entry / delete_entry
- 优先 update/delete，避免无意义新增；
- 禁止创建语义重复分类，优先复用系统既有分类名。
- 允许先调用 tvly_web_search_tool（或 web_search_tool）补充外部资料再优化。
- 参考可用工具名：list_world_categories_tool、delete_world_category_tool、create_world_category_tool、get_world_setting_tool、create_world_entry_tool、update_world_entry_tool、delete_world_entry_tool、search_world_entries_tool、tvly_web_search_tool

只输出严格 JSON：
{
  "summary": "优化摘要",
  "operations": [
    {"action":"delete_category","category_name":"冗余分类"},
    {"action":"update_entry","entry_name":"旧条目名","description":"修复后的版本","tags":["一致性修复"]},
    {"action":"delete_entry","entry_name":"重复条目名"},
    {"action":"upsert_entry","category_name":"规则法则","entry_name":"新约束机制","description":"...","tags":["创新点"]}
  ]
}
""".strip()

    external_inspiration = await _run_tvly_inspiration_search(
        query=f"小说世界观优化参考：{query}",
        max_results=4,
        search_depth="advanced",
    )

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"user_query:\n{query}\n\n"
        f"novel_basic:\n{json.dumps(novel_basic, ensure_ascii=False)}\n\n"
        f"existing_categories:\n{json.dumps(existing_categories, ensure_ascii=False)}\n\n"
        f"world_context:\n{json.dumps(world_context, ensure_ascii=False)}\n\n"
        f"external_inspiration:\n{external_inspiration or '（无）'}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    operations = parsed.get("operations") if isinstance(parsed, dict) and isinstance(parsed.get("operations"), list) else []
    if not operations:
        operations = [
            {
                "action": "upsert_entry",
                "category_name": "规则法则",
                "entry_name": "补充世界规则",
                "description": "根据当前指令自动补充并修复一致性的基础规则条目。",
                "tags": ["一致性修复", "自动补全"],
            }
        ]
    operations = _sanitize_world_operations_without_character_names(operations, character_names)

    applied_ops = _apply_world_operations(db, novel_id, operations, max_ops=16)
    refreshed_world = _serialize_world_context(db, novel_id)
    return {
        "world_result": refreshed_world,
        "summary": parsed.get("summary", "") if isinstance(parsed, dict) else "",
        "applied_operations": applied_ops,
        "external_inspiration": external_inspiration or "",
        "available_tools": WORLD_EXPERT_TOOL_NAMES,
    }


@router.post("/world-design/stream")
async def stream_world_designer(
    request: WorldDesignerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    async def event_generator():
        try:
            yield f"event: tool\ndata: {json.dumps({'tool': 'list_world_categories_tool', 'status': 'start', 'detail': '开始盘点当前分类'}, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.01)
            result = await run_world_designer(request, db, current_user)

            inspiration_text = str(result.get("external_inspiration") or "").strip()
            if inspiration_text:
                inspiration_preview = inspiration_text[:260] + ("..." if len(inspiration_text) > 260 else "")
                yield f"event: tool\ndata: {json.dumps({'tool': 'tvly_web_search_tool', 'status': 'done', 'detail': inspiration_preview}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            applied_ops = result.get("applied_operations") if isinstance(result.get("applied_operations"), list) else []
            if applied_ops:
                for op in applied_ops:
                    action = str(op.get("action") or "").strip()
                    tool_name = _map_world_action_to_tool(action)
                    yield f"event: tool\ndata: {json.dumps({'tool': tool_name, 'status': 'done', 'action': action, 'detail': op}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.01)
            else:
                yield f"event: tool\ndata: {json.dumps({'tool': 'get_world_setting_tool', 'status': 'done', 'detail': '无结构变更，仅完成上下文分析'}, ensure_ascii=False)}\n\n"

            summary_text = _build_world_agent_summary("世界观设计师智能体", result)
            for chunk in _chunk_text(summary_text):
                yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            yield f"event: result\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as error:
            yield f"event: error\ndata: {json.dumps({'message': str(error)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/world-optimize/stream")
async def stream_world_optimizer(
    request: WorldOptimizerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    async def event_generator():
        try:
            yield f"event: tool\ndata: {json.dumps({'tool': 'list_world_categories_tool', 'status': 'start', 'detail': '开始分类盘点与重复项检测'}, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.01)
            result = await run_world_optimizer(request, db, current_user)

            inspiration_text = str(result.get("external_inspiration") or "").strip()
            if inspiration_text:
                inspiration_preview = inspiration_text[:260] + ("..." if len(inspiration_text) > 260 else "")
                yield f"event: tool\ndata: {json.dumps({'tool': 'tvly_web_search_tool', 'status': 'done', 'detail': inspiration_preview}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            applied_ops = result.get("applied_operations") if isinstance(result.get("applied_operations"), list) else []
            if applied_ops:
                for op in applied_ops:
                    action = str(op.get("action") or "").strip()
                    tool_name = _map_world_action_to_tool(action)
                    yield f"event: tool\ndata: {json.dumps({'tool': tool_name, 'status': 'done', 'action': action, 'detail': op}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.01)
            else:
                yield f"event: tool\ndata: {json.dumps({'tool': 'get_world_setting_tool', 'status': 'done', 'detail': '无结构变更，仅完成一致性检查'}, ensure_ascii=False)}\n\n"

            summary_text = _build_world_agent_summary("世界观优化专家智能体", result)
            for chunk in _chunk_text(summary_text):
                yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            yield f"event: result\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as error:
            yield f"event: error\ndata: {json.dumps({'message': str(error)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/character-design", response_model=Dict[str, Any])
async def run_character_designer(
    request: CharacterDesignerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")

    history_text = "\n".join(request.conversation_history or [])
    novel_basic = _serialize_novel(novel)
    world_context = _serialize_world_context(db, novel_id)
    character_context = _serialize_character_context(db, novel_id)
    allowed_factions = [str(item).strip() for item in (character_context.get("allowed_factions") or []) if str(item).strip()]
    complexity_profile = _build_character_complexity_profile(
        novel_basic.get("expected_word_count"),
        faction_count=len(allowed_factions),
    )
    distribution_profile = _build_character_distribution_profile(
        novel_basic=novel_basic,
        query=query,
        character_context=character_context,
        profile=complexity_profile,
    )
    allow_avatar_generation = _query_requests_avatar_design(query)
    character_tools = _character_tools_for_request(allow_avatar_generation)
    target_roles = distribution_profile.get("target_roles") if isinstance(distribution_profile.get("target_roles"), dict) else complexity_profile.get("target_roles", {})
    role_plan_text = "；".join([f"{role}≈{count}名" for role, count in target_roles.items()]) or "按剧情自动分配"
    faction_plan = distribution_profile.get("target_characters_by_faction") if isinstance(distribution_profile.get("target_characters_by_faction"), dict) else {}
    faction_plan_text = "；".join([f"{name}≈{count}名" for name, count in faction_plan.items()]) or "根据已有世界观动态补齐"
    complexity_instruction = (
        f"- 当前目标字数：{complexity_profile['expected_word_count']} 字\n"
        f"- 复杂度等级：{complexity_profile['level']}\n"
        f"- 角色目标下限：{complexity_profile['target_characters']} 名\n"
        f"- 关系目标下限：{complexity_profile['target_relationships']} 条\n"
        f"- 角色结构建议：{role_plan_text}\n"
        f"- 阵营配比建议（非均匀）：{faction_plan_text}"
    )

    if allow_avatar_generation:
        avatar_policy = (
            "头像策略：用户已明确要求头像设计，可以使用头像相关动作。\n"
            "- 头像相关动作：generate_avatar / generate_avatar_if_missing\n"
            "- 或在 create_character / update_character 中设置 \"generate_avatar\": true（可选 avatar_prompt）。"
        )
        avatar_example = """,
    {
      "action": "generate_avatar_if_missing",
      "character_name": "角色A",
      "avatar_prompt": "可选，自定义头像提示词"
    }"""
    else:
        avatar_policy = (
            "头像策略：默认禁止头像生成。\n"
            "- 禁止输出 generate_avatar / generate_avatar_if_missing 动作；\n"
            "- 禁止在 create_character / update_character 中设置 \"generate_avatar\": true。\n"
            "- 仅当用户明确要求“设计头像/立绘”时才允许。"
        )
        avatar_example = ""

    system_prompt = """
你是“角色设计师智能体”。
任务：在给定小说基础信息和世界观上下文下，创建可直接落库的“高可用角色体系与关系网”。

你要以“角色架构专家”方式工作，确保角色既能撑起长线连载，也能与世界观强关联。

设计要求：
1) 字数驱动复杂度：必须遵守以下规模目标  
{complexity_instruction}
2) 角色结构：至少覆盖主角、核心反派、关键配角，且数量随体量动态变化；
3) 世界观强关联：每个角色都要绑定世界观（阵营/规则/势力/历史事件）中的至少一个锚点；
4) 阵营覆盖：若存在 allowed_factions，至少每个阵营有代表角色；
5) 关系网络：关系必须能驱动剧情冲突，不要只写“认识/朋友”这类弱关系。

专家方法论（必须融入）：
1) 角色四元：外在目标（Want）+内在需求（Need）+心理伤口（Wound）+核心矛盾（Contradiction）。
2) 冲突引擎：每个核心角色都要说明“其选择如何制造或放大冲突”。
3) 阵营映射：角色的资源来源、行动边界、利益冲突要能映射到具体阵营。
4) 非均匀分布：角色数量不要在阵营间平均分配，应按主冲突重心倾斜。
5) 角色去同质化：禁止批量同模板角色，必须给出可区分的人格驱动力和行为特征。
6) 情境压强：通过制度、地理、时代环境对角色施压，让角色在高代价选择中暴露真实人格。
7) 互构弧线：核心角色之间要形成互相影响的成长链路，避免孤立角色线。

工具约束：
- 只输出以下动作：
  create_character / upsert_character / update_character / delete_character
  create_relationship / upsert_relationship / update_relationship / delete_relationship
- 允许先调用 tvly_web_search_tool（或 web_search_tool）获取外部灵感，再生成角色与关系操作。
- [AVATAR_POLICY]
- 不要输出任何 markdown 或解释文本，只输出 JSON。

输出格式（严格 JSON）：
{
  "summary": "设计摘要",
  "operations": [
    {
      "action": "create_character",
      "name": "角色名",
      "role": "主角|配角|反派",
      "description": "必须包含：角色定位、外在目标、内在需求、心理伤口、核心冲突、成长方向、世界观关联",
      "faction": "阵营",
      "gender": "性别",
      "initial_age": "初始年龄",
      "current_age": "当前年龄",
      "aliases": ["别名1", "别名2"]
    },
    {
      "action": "create_relationship",
      "source_name": "角色A",
      "target_name": "角色B",
      "relation_type": "师徒|盟友|宿敌|亲属",
      "description": "关系如何影响主线冲突与世界观势力博弈"
    }[AVATAR_EXAMPLE]
  ]
}
""".replace("[AVATAR_POLICY]", avatar_policy).replace("[AVATAR_EXAMPLE]", avatar_example).replace("{complexity_instruction}", complexity_instruction).strip()

    external_inspiration = await _run_tvly_inspiration_search(
        query=f"小说角色设计灵感：{query}",
        max_results=4,
        search_depth="advanced",
    )

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"user_query:\n{query}\n\n"
        f"novel_basic:\n{json.dumps(novel_basic, ensure_ascii=False)}\n\n"
        f"complexity_profile:\n{json.dumps(complexity_profile, ensure_ascii=False)}\n\n"
        f"distribution_profile:\n{json.dumps(distribution_profile, ensure_ascii=False)}\n\n"
        f"world_context:\n{json.dumps(world_context, ensure_ascii=False)}\n\n"
        f"existing_character_context:\n{json.dumps(character_context, ensure_ascii=False)}\n\n"
        f"external_inspiration:\n{external_inspiration or '（无）'}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    operations = parsed.get("operations") if isinstance(parsed, dict) and isinstance(parsed.get("operations"), list) else []
    if not operations:
        fallback_name = f"{novel.title}核心角色"
        operations = [
            {
                "action": "create_character",
                "name": fallback_name,
                "role": "主角",
                "description": _build_character_description_template("主角", allowed_factions[0] if allowed_factions else None),
                "faction": allowed_factions[0] if allowed_factions else None,
            }
        ]
    operations = _augment_character_operations_for_complexity(
        operations=operations,
        character_context=character_context,
        profile=complexity_profile,
        distribution_profile=distribution_profile,
    )

    applied_ops = await _apply_character_operations(
        db,
        novel_id,
        operations,
        max_ops=max(24, int(complexity_profile.get("target_characters") or 0) * 3),
        user_id=current_user.id,
        allow_avatar_generation=allow_avatar_generation,
    )
    alignment_ops = _enforce_character_world_alignment(
        db,
        novel_id=novel_id,
        profile=complexity_profile,
        distribution_profile=distribution_profile,
    )
    if alignment_ops:
        applied_ops.extend(alignment_ops)
    refreshed_character = _serialize_character_context(db, novel_id)
    return {
        "character_result": refreshed_character,
        "summary": parsed.get("summary", "") if isinstance(parsed, dict) else "",
        "applied_operations": applied_ops,
        "complexity_profile": complexity_profile,
        "distribution_profile": distribution_profile,
        "avatar_generation_enabled": allow_avatar_generation,
        "external_inspiration": external_inspiration or "",
        "available_tools": character_tools,
    }


@router.post("/character-optimize", response_model=Dict[str, Any])
async def run_character_optimizer(
    request: CharacterOptimizerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")

    history_text = "\n".join(request.conversation_history or [])
    novel_basic = _serialize_novel(novel)
    world_context = _serialize_world_context(db, novel_id)
    character_context = _serialize_character_context(db, novel_id)
    allowed_factions = [str(item).strip() for item in (character_context.get("allowed_factions") or []) if str(item).strip()]
    complexity_profile = _build_character_complexity_profile(
        novel_basic.get("expected_word_count"),
        faction_count=len(allowed_factions),
    )
    distribution_profile = _build_character_distribution_profile(
        novel_basic=novel_basic,
        query=query,
        character_context=character_context,
        profile=complexity_profile,
    )
    allow_avatar_generation = _query_requests_avatar_design(query)
    character_tools = _character_tools_for_request(allow_avatar_generation)
    target_roles = distribution_profile.get("target_roles") if isinstance(distribution_profile.get("target_roles"), dict) else complexity_profile.get("target_roles", {})
    role_plan_text = "；".join([f"{role}≈{count}名" for role, count in target_roles.items()]) or "按剧情自动分配"
    faction_plan = distribution_profile.get("target_characters_by_faction") if isinstance(distribution_profile.get("target_characters_by_faction"), dict) else {}
    faction_plan_text = "；".join([f"{name}≈{count}名" for name, count in faction_plan.items()]) or "根据已有世界观动态补齐"
    complexity_instruction = (
        f"- 当前目标字数：{complexity_profile['expected_word_count']} 字\n"
        f"- 复杂度等级：{complexity_profile['level']}\n"
        f"- 角色目标下限：{complexity_profile['target_characters']} 名\n"
        f"- 关系目标下限：{complexity_profile['target_relationships']} 条\n"
        f"- 角色结构建议：{role_plan_text}\n"
        f"- 阵营配比建议（非均匀）：{faction_plan_text}"
    )

    if allow_avatar_generation:
        avatar_policy = (
            "头像策略：用户已明确要求头像设计，可以使用头像相关动作。\n"
            "- 头像相关动作：generate_avatar / generate_avatar_if_missing\n"
            "- 或在 create_character / update_character 中设置 \"generate_avatar\": true（可选 avatar_prompt）。"
        )
        update_character_example = '{"action":"update_character","character_id":"xxx","description":"...","role":"...","generate_avatar":true},'
        avatar_example = '    {"action":"generate_avatar_if_missing","character_id":"xxx"},\n'
    else:
        avatar_policy = (
            "头像策略：默认禁止头像生成。\n"
            "- 禁止输出 generate_avatar / generate_avatar_if_missing 动作；\n"
            "- 禁止在 create_character / update_character 中设置 \"generate_avatar\": true。\n"
            "- 仅当用户明确要求“设计头像/立绘”时才允许。"
        )
        update_character_example = '{"action":"update_character","character_id":"xxx","description":"...","role":"..."},'
        avatar_example = ""

    system_prompt = """
你是“角色优化专家智能体”。
任务：根据用户优化指令，迭代现有角色体系，提升行为逻辑、世界观适配度、角色成长线完整性。

优化重点：
1) 行为逻辑：角色行动动机与行为结果前后一致；
2) 关系网络：关键关系是否支撑冲突升级与情感推进；
3) 世界观适配：角色身份/能力与世界规则一致；
4) 成长弧线：角色从起点到终点有明确变化。

规模与覆盖要求（必须遵守）：
{complexity_instruction}
- 若存在 allowed_factions，至少保证每个阵营有代表角色；
- 每个角色必须与世界观锚点关联（阵营/规则/历史事件/资源结构其一）；
- 不允许把所有分类角色做成均匀模板，需体现主冲突侧重与功能分工。

专家优化方法（必须融入）：
1) 目标-需求-伤口校准：修复“有目标无动机”或“有设定无行动代价”的角色；
2) 冲突链升级：关系变更要能提升冲突密度，而非无意义改名；
3) 阵营博弈映射：角色立场变化需对应资源得失、规则约束与组织博弈；
4) 去同质化：同类型角色必须存在差异化驱动力、策略与语言/行为特征。
5) 情境压强：优先通过环境与制度压力触发角色选择，而不是仅靠旁白声明“角色成长”。
6) 互构弧线：优先优化“角色之间互相改变”的关系，而非单角色自说自话式成长。

工具约束：
- 只输出以下动作：
  create_character / upsert_character / update_character / delete_character
  create_relationship / upsert_relationship / update_relationship / delete_relationship
- 允许先调用 tvly_web_search_tool（或 web_search_tool）补充外部案例，再生成优化操作。
- [AVATAR_POLICY]
- 优先 update / upsert，避免无意义新增或删除。
- 只输出 JSON，不要输出其他文本。

输出格式（严格 JSON）：
{
  "summary": "优化摘要",
  "operations": [
    [UPDATE_CHARACTER_EXAMPLE]
[AVATAR_EXAMPLE]
    {"action":"update_relationship","relationship_id":"xxx","relation_type":"...","description":"..."}
  ]
}
""".replace("[AVATAR_POLICY]", avatar_policy).replace("[UPDATE_CHARACTER_EXAMPLE]", update_character_example).replace("[AVATAR_EXAMPLE]", avatar_example).replace("{complexity_instruction}", complexity_instruction).strip()

    external_inspiration = await _run_tvly_inspiration_search(
        query=f"小说角色优化参考：{query}",
        max_results=4,
        search_depth="advanced",
    )

    user_input = (
        f"history:\n{history_text or '（无）'}\n\n"
        f"user_query:\n{query}\n\n"
        f"novel_basic:\n{json.dumps(novel_basic, ensure_ascii=False)}\n\n"
        f"complexity_profile:\n{json.dumps(complexity_profile, ensure_ascii=False)}\n\n"
        f"distribution_profile:\n{json.dumps(distribution_profile, ensure_ascii=False)}\n\n"
        f"world_context:\n{json.dumps(world_context, ensure_ascii=False)}\n\n"
        f"character_full_context:\n{json.dumps(character_context, ensure_ascii=False)}\n\n"
        f"external_inspiration:\n{external_inspiration or '（无）'}"
    )

    parsed = None
    try:
        llm_output = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id,
        )
        parsed = _extract_json_from_text(llm_output)
    except Exception:
        parsed = None

    operations = parsed.get("operations") if isinstance(parsed, dict) and isinstance(parsed.get("operations"), list) else []
    if not operations:
        existing_characters = character_context.get("characters") if isinstance(character_context.get("characters"), list) else []
        if existing_characters:
            first_char = existing_characters[0]
            operations = [
                {
                    "action": "update_character",
                    "character_id": first_char.get("id"),
                    "description": f"{str(first_char.get('description') or '').strip()}\n\n补充：根据最新优化指令，明确其目标-需求-伤口链路、行为约束与成长目标，并强化世界观关联。",
                }
            ]
        else:
            operations = [
                {
                    "action": "create_character",
                    "name": f"{novel.title}关键角色",
                    "role": "配角",
                    "description": _build_character_description_template("配角", allowed_factions[0] if allowed_factions else None),
                    "faction": allowed_factions[0] if allowed_factions else None,
                }
            ]
    operations = _augment_character_operations_for_complexity(
        operations=operations,
        character_context=character_context,
        profile=complexity_profile,
        distribution_profile=distribution_profile,
    )

    applied_ops = await _apply_character_operations(
        db,
        novel_id,
        operations,
        max_ops=max(24, int(complexity_profile.get("target_characters") or 0) * 3),
        user_id=current_user.id,
        allow_avatar_generation=allow_avatar_generation,
    )
    alignment_ops = _enforce_character_world_alignment(
        db,
        novel_id=novel_id,
        profile=complexity_profile,
        distribution_profile=distribution_profile,
    )
    if alignment_ops:
        applied_ops.extend(alignment_ops)
    refreshed_character = _serialize_character_context(db, novel_id)
    return {
        "character_result": refreshed_character,
        "summary": parsed.get("summary", "") if isinstance(parsed, dict) else "",
        "applied_operations": applied_ops,
        "complexity_profile": complexity_profile,
        "distribution_profile": distribution_profile,
        "avatar_generation_enabled": allow_avatar_generation,
        "external_inspiration": external_inspiration or "",
        "available_tools": character_tools,
    }


@router.post("/character-design/stream")
async def stream_character_designer(
    request: CharacterDesignerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    async def event_generator():
        try:
            yield f"event: tool\ndata: {json.dumps({'tool': 'list_characters_tool', 'status': 'start', 'detail': '开始查询当前角色信息'}, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.01)
            result = await run_character_designer(request, db, current_user)

            inspiration_text = str(result.get("external_inspiration") or "").strip()
            if inspiration_text:
                inspiration_preview = inspiration_text[:260] + ("..." if len(inspiration_text) > 260 else "")
                yield f"event: tool\ndata: {json.dumps({'tool': 'tvly_web_search_tool', 'status': 'done', 'detail': inspiration_preview}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            applied_ops = result.get("applied_operations") if isinstance(result.get("applied_operations"), list) else []
            if applied_ops:
                for op in applied_ops:
                    action = str(op.get("action") or "").strip()
                    tool_name = _map_character_action_to_tool(action)
                    yield f"event: tool\ndata: {json.dumps({'tool': tool_name, 'status': 'done', 'action': action, 'detail': op}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.01)
            else:
                yield f"event: tool\ndata: {json.dumps({'tool': 'list_characters_tool', 'status': 'done', 'detail': '无结构变更，仅完成分析'}, ensure_ascii=False)}\n\n"

            summary_text = _build_character_agent_summary("角色设计师智能体", result)
            for chunk in _chunk_text(summary_text):
                yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            yield f"event: result\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as error:
            yield f"event: error\ndata: {json.dumps({'message': str(error)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/character-optimize/stream")
async def stream_character_optimizer(
    request: CharacterOptimizerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    async def event_generator():
        try:
            yield f"event: tool\ndata: {json.dumps({'tool': 'list_characters_tool', 'status': 'start', 'detail': '开始获取角色全量信息'}, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.01)
            result = await run_character_optimizer(request, db, current_user)

            inspiration_text = str(result.get("external_inspiration") or "").strip()
            if inspiration_text:
                inspiration_preview = inspiration_text[:260] + ("..." if len(inspiration_text) > 260 else "")
                yield f"event: tool\ndata: {json.dumps({'tool': 'tvly_web_search_tool', 'status': 'done', 'detail': inspiration_preview}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            applied_ops = result.get("applied_operations") if isinstance(result.get("applied_operations"), list) else []
            if applied_ops:
                for op in applied_ops:
                    action = str(op.get("action") or "").strip()
                    tool_name = _map_character_action_to_tool(action)
                    yield f"event: tool\ndata: {json.dumps({'tool': tool_name, 'status': 'done', 'action': action, 'detail': op}, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.01)
            else:
                yield f"event: tool\ndata: {json.dumps({'tool': 'list_character_relationships_tool', 'status': 'done', 'detail': '无结构变更，仅完成一致性检查'}, ensure_ascii=False)}\n\n"

            summary_text = _build_character_agent_summary("角色优化专家智能体", result)
            for chunk in _chunk_text(summary_text):
                yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

            yield f"event: result\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as error:
            yield f"event: error\ndata: {json.dumps({'message': str(error)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/outline-pipeline/context", response_model=Dict[str, Any])
async def load_outline_pipeline_context(
    request: OutlinePipelineContextRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")

    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")

    service = OutlinePipelineService(
        db=db,
        user_id=str(current_user.id),
        novel_id=novel_id,
        query="context_load",
        conversation_history=[],
        max_loop=1,
    )
    outline_context = service._load_outline_context()
    outline_total_count = _normalize_positive_int(outline_context.get("outline_total_count"), 0)
    is_outline_empty = service._is_outline_create_needed(outline_context)
    return {
        "outline_context_all": outline_context,
        "outline_total_count": outline_total_count,
        "is_outline_empty": is_outline_empty,
    }


@router.post("/outline-pipeline/execute", response_model=Dict[str, Any])
async def execute_outline_pipeline(
    request: OutlinePipelineExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    service = OutlinePipelineService(
        db=db,
        user_id=str(current_user.id),
        novel_id=novel_id,
        query=query,
        conversation_history=request.conversation_history,
        max_loop=request.max_loop,
        route_level=request.route_level,
    )
    try:
        return await service.execute()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"outline pipeline execute failed: {str(error)}")


@router.post("/outline-pipeline/stream")
async def stream_outline_pipeline(
    request: OutlinePipelineExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()

        def emit_progress(event: Dict[str, Any]) -> None:
            try:
                queue.put_nowait(event)
            except Exception:
                return

        service = OutlinePipelineService(
            db=db,
            user_id=str(current_user.id),
            novel_id=novel_id,
            query=query,
            conversation_history=request.conversation_history,
            max_loop=request.max_loop,
            route_level=request.route_level,
            progress_callback=emit_progress,
        )
        execute_task = asyncio.create_task(service.execute())

        try:
            while True:
                if execute_task.done() and queue.empty():
                    break
                try:
                    node_event = await asyncio.wait_for(queue.get(), timeout=0.1)
                except asyncio.TimeoutError:
                    continue
                yield f"event: node\ndata: {json.dumps(node_event, ensure_ascii=False)}\n\n"

            result = await execute_task
            yield f"event: result\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as error:
            yield f"event: error\ndata: {json.dumps({'message': str(error)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/chapter-pipeline/context", response_model=Dict[str, Any])
async def load_chapter_pipeline_context(
    request: ChapterPipelineContextRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    chapter_number = _normalize_positive_int(request.chapter_number, 1) or 1
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")

    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")

    service = ChapterPipelineService(
        db=db,
        user_id=str(current_user.id),
        novel_id=novel_id,
        query="context_load",
        chapter_number=chapter_number,
        conversation_history=[],
        config={},
    )
    try:
        return await service.load_context()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"chapter pipeline context load failed: {str(error)}")


@router.post("/chapter-pipeline/execute", response_model=Dict[str, Any])
async def execute_chapter_pipeline(
    request: ChapterPipelineExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    novel_id = (request.novel_id or "").strip()
    query = (request.query or "").strip()
    chapter_number = _normalize_positive_int(request.chapter_number, 1) or 1
    if not novel_id:
        raise HTTPException(status_code=400, detail="novel_id is required")
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    service = ChapterPipelineService(
        db=db,
        user_id=str(current_user.id),
        novel_id=novel_id,
        query=query,
        chapter_number=chapter_number,
        conversation_history=request.conversation_history,
        config=request.config or {},
    )
    try:
        return await service.execute()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"chapter pipeline execute failed: {str(error)}")


@router.post("/novel-introducer", response_model=Dict[str, Any])
async def run_novel_introducer(
    request: NovelIntroducerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    小说介绍家节点：只做咨询问答，允许调用只读查询工具。
    """
    query = (request.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    tools = _get_introducer_tools()
    if not tools:
        raise HTTPException(status_code=500, detail="introducer tools are not configured")

    llm = get_llm(db, current_user.id)
    if not llm:
        raise HTTPException(status_code=500, detail="No valid LLM configuration found")

    llm_with_tools = llm.bind_tools([convert_to_openai_tool(t) for t in tools])
    tool_map = {t.name: t for t in tools}

    history_lines = [h for h in (request.conversation_history or []) if isinstance(h, str) and h.strip()]
    history_text = "\n".join(history_lines[-12:])
    novel_id = (request.novel_id or "").strip() or None

    system_prompt = """
你是“小说介绍家”智能体。
职责：
1) 仅回答用户对系统内小说数据的咨询问题（小说、卷、章节、角色、世界观、大纲、统计等）。
2) 必要时主动调用工具查询真实数据后再回答。
3) 严禁执行任何写入、修改、删除、创建类动作。
4) 回答风格简洁、准确，优先给出结构化结论。
5) 若信息不足，明确指出缺失项并给出下一步建议问题。
""".strip()

    messages = [SystemMessage(content=system_prompt)]
    if novel_id:
        messages.append(HumanMessage(content=f"当前小说ID：{novel_id}"))
    if history_text:
        messages.append(HumanMessage(content=f"历史对话（供理解上下文）：\n{history_text}"))
    messages.append(HumanMessage(content=f"用户问题：{query}"))

    user_token = current_user_id_ctx.set(current_user.id)
    novel_token = current_novel_id_ctx.set(novel_id)
    answer_text = ""
    tool_calls: List[Dict[str, Any]] = []

    try:
        for _ in range(6):
            ai_message = await llm_with_tools.ainvoke(messages)
            messages.append(ai_message)

            current_text = _extract_text_content(getattr(ai_message, "content", ""))
            if current_text:
                answer_text = current_text

            requested_calls = getattr(ai_message, "tool_calls", None) or []
            if not requested_calls:
                break

            for call in requested_calls:
                call_name = call.get("name")
                call_id = str(call.get("id") or f"call-{len(tool_calls) + 1}")
                raw_args = call.get("args", {})
                if isinstance(raw_args, dict):
                    call_args = raw_args
                elif isinstance(raw_args, str):
                    try:
                        parsed_args = json.loads(raw_args)
                        call_args = parsed_args if isinstance(parsed_args, dict) else {}
                    except Exception:
                        call_args = {}
                else:
                    call_args = {}

                selected_tool = tool_map.get(call_name)
                if not selected_tool:
                    tool_result = f"工具不存在：{call_name}"
                else:
                    try:
                        tool_result = await selected_tool.ainvoke(call_args)
                    except Exception as tool_error:
                        tool_result = f"工具调用失败：{str(tool_error)}"

                tool_calls.append({
                    "name": call_name,
                    "args": call_args,
                    "result_preview": str(tool_result)[:400],
                })
                messages.append(ToolMessage(content=str(tool_result), tool_call_id=call_id))

        if not answer_text:
            answer_text = "我已完成查询，但暂时无法整理出明确回答。请换一种问法，或补充小说ID后再试。"

        return {
            "answer": answer_text,
            "tool_calls": tool_calls,
            "novel_id": novel_id,
        }
    finally:
        current_user_id_ctx.reset(user_token)
        current_novel_id_ctx.reset(novel_token)


@router.post("/novel-introducer/stream")
async def stream_novel_introducer(
    request: NovelIntroducerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    小说介绍家流式输出：仅用于前端实时展示回答内容。
    """
    query = (request.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    tools = _get_introducer_tools()
    if not tools:
        raise HTTPException(status_code=500, detail="introducer tools are not configured")

    llm = get_llm(db, current_user.id)
    if not llm:
        raise HTTPException(status_code=500, detail="No valid LLM configuration found")

    llm_with_tools = llm.bind_tools([convert_to_openai_tool(t) for t in tools])
    tool_map = {t.name: t for t in tools}

    history_lines = [h for h in (request.conversation_history or []) if isinstance(h, str) and h.strip()]
    history_text = "\n".join(history_lines[-12:])
    novel_id = (request.novel_id or "").strip() or None

    tool_phase_prompt = """
你是“小说介绍家”的数据检索阶段助手。
你可以调用只读查询工具获取小说相关事实数据。
禁止任何写入/修改/删除/创建行为。
如果已拥有足够信息，可以不调用工具直接返回简短结论。
""".strip()

    answer_phase_prompt = """
你是“小说介绍家”。
请基于已检索到的工具结果回答用户问题，要求：
1) 只回答咨询，不执行任何动作；
2) 信息准确、简洁；
3) 当信息不足时明确说明缺失项；
4) 可使用分点，但避免冗长。
""".strip()

    async def event_generator():
        user_token = current_user_id_ctx.set(current_user.id)
        novel_token = current_novel_id_ctx.set(novel_id)
        tool_calls: List[Dict[str, Any]] = []
        tool_context_lines: List[str] = []
        answer_hint = ""

        try:
            messages = [SystemMessage(content=tool_phase_prompt)]
            if novel_id:
                messages.append(HumanMessage(content=f"当前小说ID：{novel_id}"))
            if history_text:
                messages.append(HumanMessage(content=f"历史对话（供理解上下文）：\n{history_text}"))
            messages.append(HumanMessage(content=f"用户问题：{query}"))

            for _ in range(5):
                ai_message = await llm_with_tools.ainvoke(messages)
                messages.append(ai_message)

                current_text = _extract_text_content(getattr(ai_message, "content", ""))
                if current_text:
                    answer_hint = current_text

                requested_calls = getattr(ai_message, "tool_calls", None) or []
                if not requested_calls:
                    break

                for call in requested_calls:
                    call_name = call.get("name")
                    call_id = str(call.get("id") or f"call-{len(tool_calls) + 1}")
                    raw_args = call.get("args", {})
                    if isinstance(raw_args, dict):
                        call_args = raw_args
                    elif isinstance(raw_args, str):
                        try:
                            parsed_args = json.loads(raw_args)
                            call_args = parsed_args if isinstance(parsed_args, dict) else {}
                        except Exception:
                            call_args = {}
                    else:
                        call_args = {}

                    selected_tool = tool_map.get(call_name)
                    if not selected_tool:
                        tool_result = f"工具不存在：{call_name}"
                    else:
                        try:
                            tool_result = await selected_tool.ainvoke(call_args)
                        except Exception as tool_error:
                            tool_result = f"工具调用失败：{str(tool_error)}"

                    tool_calls.append({
                        "name": call_name,
                        "args": call_args,
                        "result_preview": str(tool_result)[:400],
                    })
                    tool_context_lines.append(f"[{call_name}] args={json.dumps(call_args, ensure_ascii=False)}\n{str(tool_result)[:2000]}")
                    messages.append(ToolMessage(content=str(tool_result), tool_call_id=call_id))

            yield f"event: meta\ndata: {json.dumps({'tool_calls': tool_calls, 'novel_id': novel_id}, ensure_ascii=False)}\n\n"

            tool_context = "\n\n".join(tool_context_lines) if tool_context_lines else "（无工具调用，基于上下文直接回答）"
            answer_input = (
                f"用户问题：{query}\n"
                f"当前小说ID：{novel_id or '未指定'}\n"
                f"历史对话：\n{history_text or '（无）'}\n\n"
                f"工具结果：\n{tool_context}\n\n"
                f"检索阶段结论（若有）：\n{answer_hint or '（无）'}"
            )

            async for chunk in llm_service.generate_response_stream(
                user_input=answer_input,
                system_prompt=answer_phase_prompt,
                db=db,
                user_id=current_user.id
            ):
                if chunk:
                    yield f"event: token\ndata: {json.dumps(chunk, ensure_ascii=False)}\n\n"

            yield "event: done\ndata: {}\n\n"
        except Exception as error:
            yield f"event: error\ndata: {json.dumps({'message': str(error)}, ensure_ascii=False)}\n\n"
        finally:
            current_user_id_ctx.reset(user_token)
            current_novel_id_ctx.reset(novel_token)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("", response_model=Dict[str, Any])
async def list_tasks(
    novel_id: Optional[str] = Query(None),
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    列出任务 (Conversations)
    """
    return await agent_service.get_tasks(db, novel_id=novel_id, limit=limit, offset=offset, user_id=current_user.id)

@router.post("", response_model=TaskStatusResponse)
async def create_writing_task(
    request: TaskCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    启动一个新的小说写作智能体任务
    """
    try:
        task = await agent_service.start_task(db, request, user_id=current_user.id)
        # 立即返回初始状态
        return await agent_service.get_task_status(db, task.task_uuid, user_id=current_user.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    查询任务的当前状态、生成内容及是否等待人工输入
    """
    status = await agent_service.get_task_status(db, task_id, user_id=current_user.id)
    if not status:
        raise HTTPException(status_code=404, detail="Task not found")
    return status

@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    删除任务
    """
    success = await agent_service.delete_task(db, task_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return

@router.post("/{task_id}/input", response_model=TaskStatusResponse)
async def provide_human_input(
    task_id: str,
    input_data: HumanInputRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    向暂停的任务提供人类指令 (Approve / Revise)
    """
    try:
        await agent_service.provide_human_input(db, task_id, input_data, user_id=current_user.id)
        return await agent_service.get_task_status(db, task_id, user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
