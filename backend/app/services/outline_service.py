"""
Outline Service - 三级大纲服务

实现：
- L1 总大纲生成服务
- L2 分卷大纲生成服务
- L3 章节细纲（Beat Sheet）生成服务
- 大纲 QA 审查
"""

import os
import logging
import json
import re
from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.outline import (
    MasterOutline, VolumeOutline, ChapterOutline,
    OutlineStatus, BeatType, Mood, Tone
)
from app.models.novel import Novel
from app.models.volume import Volume
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _truncate_text(value: Any, max_length: int, default: Optional[str] = None) -> Optional[str]:
    if value is None:
        return default
    text = str(value).strip()
    if not text:
        return default
    if len(text) > max_length:
        return text[:max_length]
    return text


def _extract_json_from_response(response: str) -> Optional[Any]:
    raw = str(response or "").strip()
    if not raw:
        return None

    candidates: List[str] = []
    json_fence_match = re.search(r"```json\s*([\s\S]*?)\s*```", raw, re.IGNORECASE)
    if json_fence_match and json_fence_match.group(1):
        candidates.append(json_fence_match.group(1).strip())

    fence_match = re.search(r"```\s*([\s\S]*?)\s*```", raw)
    if fence_match and fence_match.group(1):
        candidates.append(fence_match.group(1).strip())

    candidates.append(raw)

    first_obj = raw.find("{")
    last_obj = raw.rfind("}")
    if first_obj >= 0 and last_obj > first_obj:
        candidates.append(raw[first_obj:last_obj + 1].strip())

    first_arr = raw.find("[")
    last_arr = raw.rfind("]")
    if first_arr >= 0 and last_arr > first_arr:
        candidates.append(raw[first_arr:last_arr + 1].strip())

    decoder = json.JSONDecoder()
    for candidate in candidates:
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except Exception:
            pass

        for idx, ch in enumerate(candidate):
            if ch not in "{[":
                continue
            try:
                parsed, _ = decoder.raw_decode(candidate[idx:])
                return parsed
            except Exception:
                continue

    return None


class OutlineService:
    """
    大纲服务

    提供三级大纲的生成、管理和审查能力
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id

    # =========================================================================
    # L1 总大纲
    # =========================================================================

    async def get_master_outline(self) -> Optional[MasterOutline]:
        """获取小说的总大纲"""
        return self.db.query(MasterOutline).filter(
            MasterOutline.novel_id == self.novel_id
        ).first()

    async def create_master_outline(
        self,
        core_synopsis: Optional[str] = None,
        protagonist_arc: Optional[Dict] = None,
        ending_direction: Optional[str] = None,
        volume_count: int = 1,
        total_word_count: int = 100000,
        main_conflicts: Optional[List[Dict]] = None,
        key_milestones: Optional[List[Dict]] = None,
        qa_result: Optional[Dict] = None,
        master_outline_document: Optional[Dict] = None,
    ) -> MasterOutline:
        """创建总大纲"""
        final_qa_result = qa_result if isinstance(qa_result, dict) else {}
        if isinstance(master_outline_document, dict):
            final_qa_result = {
                **final_qa_result,
                "master_outline_document": master_outline_document,
            }
        outline = MasterOutline(
            novel_id=self.novel_id,
            core_synopsis=core_synopsis,
            protagonist_arc=protagonist_arc,
            ending_direction=ending_direction,
            volume_count=volume_count,
            total_word_count=total_word_count,
            main_conflicts=main_conflicts,
            key_milestones=key_milestones,
            qa_result=final_qa_result or None,
            status=OutlineStatus.DRAFT
        )

        self.db.add(outline)
        self.db.commit()
        self.db.refresh(outline)

        return outline

    async def update_master_outline(self, **kwargs) -> Optional[MasterOutline]:
        """更新总大纲"""
        outline = await self.get_master_outline()
        if not outline:
            return None

        incoming_qa_result = kwargs.pop("qa_result", None)
        master_doc = kwargs.pop("master_outline_document", None)
        if isinstance(incoming_qa_result, dict) or isinstance(master_doc, dict):
            qa_result = outline.qa_result if isinstance(outline.qa_result, dict) else {}
            if isinstance(incoming_qa_result, dict):
                qa_result = {
                    **qa_result,
                    **incoming_qa_result,
                }
            if isinstance(master_doc, dict):
                qa_result["master_outline_document"] = master_doc
            outline.qa_result = qa_result or None

        for key, value in kwargs.items():
            if hasattr(outline, key):
                setattr(outline, key, value)
        self.db.commit()
        self.db.refresh(outline)
        return outline

    async def delete_master_outline(self) -> Dict[str, Any]:
        """
        删除总大纲（L1）。

        级联规则：
        - 删除该小说下所有分卷大纲（L2）
        - 删除该小说下所有章节细纲（L3）
        """
        outline = await self.get_master_outline()
        if not outline:
            return {
                "deleted": False,
                "deleted_volume_count": 0,
                "deleted_chapter_count": 0,
            }

        try:
            deleted_chapter_count = self.db.query(ChapterOutline).filter(
                ChapterOutline.novel_id == self.novel_id
            ).delete(synchronize_session=False)

            deleted_volume_count = self.db.query(VolumeOutline).filter(
                VolumeOutline.novel_id == self.novel_id
            ).delete(synchronize_session=False)

            self.db.delete(outline)
            self.db.commit()

            return {
                "deleted": True,
                "deleted_volume_count": int(deleted_volume_count or 0),
                "deleted_chapter_count": int(deleted_chapter_count or 0),
            }
        except Exception:
            self.db.rollback()
            raise

    async def generate_master_outline(
        self,
        db: Session,
        user_id: str,
        additional_context: Optional[str] = None
    ) -> MasterOutline:
        """
        生成总大纲

        基于小说大纲和设定自动生成
        """
        # 获取小说信息
        novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
        if not novel:
            raise ValueError(f"Novel {self.novel_id} not found")

        # 构建提示词
        prompt = self._build_master_outline_prompt(novel, additional_context)

        # 调用 LLM 生成
        response = await llm_service.generate_response(
            user_input=prompt,
            system_prompt="你是一位专业的小说大纲设计师。请根据提供的信息生成完整的三级大纲。",
            db=db,
            user_id=user_id
        )

        # 解析响应
        outline_data = self._parse_master_outline_response(response)

        # 创建或更新大纲
        existing = await self.get_master_outline()
        if existing:
            for key, value in outline_data.items():
                if hasattr(existing, key) and value is not None:
                    setattr(existing, key, value)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            return await self.create_master_outline(**outline_data)

    def _build_master_outline_prompt(self, novel: Novel, additional_context: str = None) -> str:
        """构建总大纲生成提示词"""
        if isinstance(additional_context, str) and additional_context.strip():
            return additional_context.strip()

        parts = [f"小说标题：{novel.title}"]

        if novel.synopsis:
            parts.append(f"小说简介：{novel.synopsis}")

        if novel.genres:
            parts.append(f"类型：{', '.join(novel.genres)}")

        if novel.expected_word_count:
            parts.append(f"预期字数：{novel.expected_word_count}")

        if additional_context:
            parts.append(f"额外信息：{additional_context}")

        parts.append("""
请生成以下内容（以JSON格式返回）：
1. core_synopsis: 核心梗概（一段话概括故事核心）
2. protagonist_arc: 主角弧线（包含 start_state, midpoint_change, end_state, growth_points）
3. ending_direction: 结局方向
4. volume_count: 建议卷数
5. main_conflicts: 主要冲突线（数组，每个包含 name 和 description）
6. key_milestones: 关键节点（数组，每个包含 chapter 和 event）
""")

        return "\n".join(parts)

    def _parse_master_outline_response(self, response: str) -> Dict:
        """解析 LLM 响应为大纲数据"""
        data = _extract_json_from_response(response)
        if data is None:
            logger.error(f"Failed to parse outline JSON: {response}")
            data = {"core_synopsis": response}
        if not isinstance(data, dict):
            return {"core_synopsis": str(data)}

        structured_doc: Optional[Dict[str, Any]] = None
        if isinstance(data.get("master_outline"), dict):
            structured_doc = data.get("master_outline")
        elif any(key in data for key in ["basic_info", "core_concept", "world_rules", "three_act_structure"]):
            structured_doc = data
        elif isinstance(data.get("master_outline_document"), dict):
            structured_doc = data.get("master_outline_document")

        if isinstance(structured_doc, dict):
            basic_info = structured_doc.get("basic_info") if isinstance(structured_doc.get("basic_info"), dict) else {}
            core_concept = structured_doc.get("core_concept") if isinstance(structured_doc.get("core_concept"), dict) else {}
            protagonist = structured_doc.get("protagonist") if isinstance(structured_doc.get("protagonist"), dict) else None
            conflict = structured_doc.get("global_conflict_structure") if isinstance(structured_doc.get("global_conflict_structure"), dict) else {}
            acts = structured_doc.get("three_act_structure") if isinstance(structured_doc.get("three_act_structure"), dict) else {}
            act_one = acts.get("act_one") if isinstance(acts.get("act_one"), dict) else {}
            act_two = acts.get("act_two") if isinstance(acts.get("act_two"), dict) else {}
            act_three = acts.get("act_three") if isinstance(acts.get("act_three"), dict) else {}

            main_conflicts: List[Dict[str, Any]] = []
            for name, key in [("表层冲突", "surface_conflict"), ("深层冲突", "deep_conflict"), ("内在冲突", "internal_conflict")]:
                value = str(conflict.get(key) or "").strip()
                if value:
                    main_conflicts.append({"name": name, "description": value})

            key_milestones: List[Dict[str, Any]] = []
            for chapter, value in [
                ("第一幕", str(act_one.get("inciting_incident") or "").strip()),
                ("中点", str(act_two.get("midpoint") or "").strip()),
                ("最低谷", str(act_two.get("lowest_point") or "").strip()),
                ("高潮", str(act_three.get("climax") or "").strip()),
                ("结局", str(act_three.get("resolution") or "").strip()),
            ]:
                if value:
                    key_milestones.append({"chapter": chapter, "event": value})

            derived_volume_count = _safe_int(data.get("volume_count"), 0)
            if derived_volume_count <= 0 and isinstance(protagonist, dict):
                stages = protagonist.get("growth_arc_stages")
                if isinstance(stages, list):
                    derived_volume_count = len(stages)
            if derived_volume_count <= 0:
                derived_volume_count = 1

            target_word_count = _safe_int(
                basic_info.get("target_word_count"),
                _safe_int(data.get("total_word_count"), 0),
            )

            return {
                "core_synopsis": str(core_concept.get("logline") or data.get("core_synopsis") or "").strip() or None,
                "protagonist_arc": protagonist,
                "ending_direction": str(
                    act_three.get("resolution")
                    or act_three.get("emotional_landing")
                    or data.get("ending_direction")
                    or ""
                ).strip() or None,
                "volume_count": max(1, derived_volume_count),
                "total_word_count": max(0, target_word_count),
                "main_conflicts": main_conflicts or data.get("main_conflicts"),
                "key_milestones": key_milestones or data.get("key_milestones"),
                "master_outline_document": structured_doc,
            }

        return {
            "core_synopsis": data.get("core_synopsis"),
            "protagonist_arc": data.get("protagonist_arc"),
            "ending_direction": data.get("ending_direction"),
            "volume_count": max(1, _safe_int(data.get("volume_count"), 1)),
            "total_word_count": max(0, _safe_int(data.get("total_word_count"), 0)),
            "main_conflicts": data.get("main_conflicts"),
            "key_milestones": data.get("key_milestones"),
            "master_outline_document": data.get("master_outline_document") if isinstance(data.get("master_outline_document"), dict) else None,
        }

    # =========================================================================
    # L2 分卷大纲
    # =========================================================================

    async def get_volume_outlines(self) -> List[VolumeOutline]:
        """获取所有分卷大纲"""
        res = self.db.query(VolumeOutline).filter(VolumeOutline.novel_id == self.novel_id).all()
        res.sort(key=lambda x: x.volume_number or 0)
        return res

    async def get_volume_outline(self, volume_number: int) -> Optional[VolumeOutline]:
        """获取指定卷的大纲"""
        return self.db.query(VolumeOutline).filter(
            and_(
                VolumeOutline.novel_id == self.novel_id,
                VolumeOutline.volume_number == volume_number
            )
        ).first()

    async def create_volume_outline(
        self,
        volume_number: int,
        title: Optional[str] = None,
        theme: Optional[str] = None,
        chapter_plans: Optional[List[Dict]] = None,
        volume_climax: Optional[str] = None,
        word_budget: int = 30000,
        volume_id: Optional[str] = None,
        conflict_progress: Optional[Dict] = None,
        character_arc_progress: Optional[Dict] = None,
        volume_outline_document: Optional[Dict] = None,
    ) -> VolumeOutline:
        """创建分卷大纲"""
        final_conflict_progress = conflict_progress if isinstance(conflict_progress, dict) else {}
        if isinstance(volume_outline_document, dict):
            final_conflict_progress = {
                **final_conflict_progress,
                "volume_outline_document": volume_outline_document,
            }
        safe_volume_id = _truncate_text(volume_id, 36)
        safe_title = _truncate_text(title, 240)
        safe_theme = _truncate_text(theme, 240)
        outline = VolumeOutline(
            novel_id=self.novel_id,
            volume_id=safe_volume_id,
            volume_number=volume_number,
            title=safe_title,
            theme=safe_theme,
            chapter_plans=chapter_plans,
            volume_climax=volume_climax,
            word_budget=word_budget,
            conflict_progress=final_conflict_progress or None,
            character_arc_progress=character_arc_progress if isinstance(character_arc_progress, dict) else None,
            status=OutlineStatus.DRAFT
        )

        self.db.add(outline)
        self.db.commit()
        self.db.refresh(outline)

        return outline

    async def update_volume_outline(self, volume_number: int, **kwargs) -> Optional[VolumeOutline]:
        """更新指定卷的大纲"""
        outline = await self.get_volume_outline(volume_number)
        if not outline:
            return None

        incoming_progress = kwargs.pop("conflict_progress", None)
        volume_doc = kwargs.pop("volume_outline_document", None)
        if isinstance(incoming_progress, dict) or isinstance(volume_doc, dict):
            existing_progress = outline.conflict_progress if isinstance(outline.conflict_progress, dict) else {}
            if isinstance(incoming_progress, dict):
                existing_progress = {
                    **existing_progress,
                    **incoming_progress,
                }
            if isinstance(volume_doc, dict):
                existing_progress["volume_outline_document"] = volume_doc
            outline.conflict_progress = existing_progress or None

        if "volume_id" in kwargs:
            kwargs["volume_id"] = _truncate_text(kwargs.get("volume_id"), 36)
        if "title" in kwargs:
            kwargs["title"] = _truncate_text(kwargs.get("title"), 240)
        if "theme" in kwargs:
            kwargs["theme"] = _truncate_text(kwargs.get("theme"), 240)

        for key, value in kwargs.items():
            if hasattr(outline, key):
                setattr(outline, key, value)
        self.db.commit()
        self.db.refresh(outline)
        return outline

    async def delete_volume_outline(self, volume_number: int) -> Dict[str, Any]:
        """
        删除指定卷大纲。

        同时会尝试删除该卷 chapter_plans 中引用到的章节细纲，避免残留无效细纲。
        """
        outline = await self.get_volume_outline(volume_number)
        if not outline:
            return {"deleted": False, "deleted_chapter_count": 0}

        chapter_numbers: List[int] = []
        chapter_plans = outline.chapter_plans if isinstance(outline.chapter_plans, list) else []
        for item in chapter_plans:
            if not isinstance(item, dict):
                continue
            chapter_no = _safe_int(item.get("chapter_number"))
            if chapter_no > 0:
                chapter_numbers.append(chapter_no)

        deleted_chapter_count = 0
        if chapter_numbers:
            deleted_chapter_count = self.db.query(ChapterOutline).filter(
                and_(
                    ChapterOutline.novel_id == self.novel_id,
                    ChapterOutline.chapter_number.in_(chapter_numbers),
                )
            ).delete(synchronize_session=False)

        self.db.delete(outline)
        self.db.commit()
        return {"deleted": True, "deleted_chapter_count": int(deleted_chapter_count or 0)}

    async def generate_volume_outlines(
        self,
        db: Session,
        user_id: str,
        additional_context: Optional[str] = None,
    ) -> List[VolumeOutline]:
        """
        生成分卷大纲
        基于总大纲生成各卷的详细规划
        """
        master = await self.get_master_outline()
        if not master:
            raise ValueError("Master outline not found. Please create master outline first.")

        from app.services.outline_pipeline_service import OutlinePipelineService, _pick_first_array, _pick_first_object, _normalize_positive_int
        pipeline = OutlinePipelineService(
            db=db,
            user_id=user_id,
            novel_id=self.novel_id,
            query=additional_context or "请生成分卷大纲",
            route_level="volume"
        )
        pipeline.novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
        
        # Override is_empty to force regeneration
        outline_context = pipeline._load_outline_context()
        result = await pipeline._build_create_branch(outline_context)
        
        volume_outlines = _pick_first_array(_pick_first_object(result.get("outline_result")).get("volume_outlines"))
        
        outlines = []
        for vol in volume_outlines:
            db_vol = await self.get_volume_outline(_normalize_positive_int(vol.get("volume_number"), 0))
            if db_vol:
                outlines.append(db_vol)

        return outlines

    def _build_volume_outline_prompt(
        self,
        novel: Novel,
        master: MasterOutline,
        volume_number: int,
        additional_context: Optional[str] = None,
    ) -> str:
        """构建分卷大纲生成提示词"""
        if isinstance(additional_context, str) and additional_context.strip():
            return additional_context.strip()

        parts = [
            f"小说标题：{novel.title}",
            f"当前卷号：第{volume_number}卷",
            f"核心梗概：{master.core_synopsis}",
            f"总卷数：{master.volume_count}",
            f"本卷字数预算：约{master.total_word_count // master.volume_count}字"
        ]

        if master.protagonist_arc:
            parts.append(f"主角弧线：{master.protagonist_arc}")

        if master.main_conflicts:
            parts.append(f"主要冲突：{master.main_conflicts}")

        if additional_context:
            parts.append(f"补充上下文：{additional_context}")

        parts.append("""
请生成以下内容（以JSON格式返回）：
1. title: 卷标题
2. theme: 本卷核心主题
3. chapter_plans: 章节规划（数组，每个包含 chapter_number, title, core_event, word_count, key_beats）
4. volume_climax: 卷末高潮描述
5. word_budget: 本卷字数预算
""")

        return "\n".join(parts)

    def _parse_volume_outline_response(self, response: str, volume_number: int) -> Dict:
        """解析分卷大纲响应"""
        parsed = _extract_json_from_response(response)
        if parsed is None:
            data: Dict[str, Any] = {
                "theme": "分卷大纲解析失败（已保留原始返回）",
                "volume_outline_document": {
                    "parse_error": True,
                    "raw_response": _truncate_text(response, 6000, default=""),
                },
            }
        elif isinstance(parsed, list):
            data = {"volume_list": parsed}
        elif isinstance(parsed, dict):
            data = parsed
        else:
            data = {"theme": str(parsed)}

        structured_doc: Optional[Dict[str, Any]] = None
        if isinstance(data.get("volume_outline_document"), dict):
            structured_doc = data.get("volume_outline_document")
        elif isinstance(data.get("volume_list"), list):
            structured_doc = {
                "volume_list": data.get("volume_list"),
                "inter_volume_connections": data.get("inter_volume_connections") if isinstance(data.get("inter_volume_connections"), list) else [],
                "global_foreshadowing_map": data.get("global_foreshadowing_map") if isinstance(data.get("global_foreshadowing_map"), list) else [],
            }
        elif isinstance(data.get("volume_outlines"), list):
            structured_doc = {
                "volume_list": data.get("volume_outlines"),
                "inter_volume_connections": data.get("inter_volume_connections") if isinstance(data.get("inter_volume_connections"), list) else [],
                "global_foreshadowing_map": data.get("global_foreshadowing_map") if isinstance(data.get("global_foreshadowing_map"), list) else [],
            }
        elif isinstance(data.get("volume"), dict):
            structured_doc = {
                "volume_list": [data.get("volume")],
                "inter_volume_connections": data.get("inter_volume_connections") if isinstance(data.get("inter_volume_connections"), list) else [],
                "global_foreshadowing_map": data.get("global_foreshadowing_map") if isinstance(data.get("global_foreshadowing_map"), list) else [],
            }

        selected_volume: Dict[str, Any] = {}
        inter_connections: List[Dict[str, Any]] = []
        global_foreshadowing_map: List[Dict[str, Any]] = []

        if isinstance(structured_doc, dict):
            volume_list = structured_doc.get("volume_list") if isinstance(structured_doc.get("volume_list"), list) else []
            inter_connections = structured_doc.get("inter_volume_connections") if isinstance(structured_doc.get("inter_volume_connections"), list) else []
            global_foreshadowing_map = structured_doc.get("global_foreshadowing_map") if isinstance(structured_doc.get("global_foreshadowing_map"), list) else []
            if volume_list:
                matched = next(
                    (
                        item for item in volume_list
                        if isinstance(item, dict)
                        and (
                            _safe_int(item.get("volume_index"), -1) == volume_number
                            or _safe_int(item.get("volume_number"), -1) == volume_number
                        )
                    ),
                    None,
                )
                if isinstance(matched, dict):
                    selected_volume = matched
                elif 0 <= volume_number - 1 < len(volume_list) and isinstance(volume_list[volume_number - 1], dict):
                    selected_volume = volume_list[volume_number - 1]

        if not selected_volume:
            selected_volume = data

        scale = selected_volume.get("scale") if isinstance(selected_volume.get("scale"), dict) else {}
        word_budget = _safe_int(
            scale.get("word_count_target"),
            _safe_int(selected_volume.get("word_budget"), _safe_int(data.get("word_budget"), 30000)),
        )
        if word_budget <= 0:
            word_budget = 30000

        chapter_plans = selected_volume.get("chapter_plans") if isinstance(selected_volume.get("chapter_plans"), list) else None
        if not chapter_plans:
            chapter_plans = []
            plot_blocks = selected_volume.get("plot_blocks") if isinstance(selected_volume.get("plot_blocks"), list) else []
            chapter_cursor = 1
            for block in plot_blocks:
                if not isinstance(block, dict):
                    continue
                estimated = max(1, _safe_int(block.get("estimated_chapters"), 1))
                block_title = str(block.get("block_title") or f"剧情块{chapter_cursor}").strip()
                core_event = str(block.get("core_event") or block.get("detail") or block_title).strip() or block_title
                for idx in range(estimated):
                    chapter_plans.append({
                        "chapter_number": chapter_cursor,
                        "title": f"{block_title}（{idx + 1}）" if estimated > 1 else block_title,
                        "core_event": core_event,
                        "word_count": max(1500, word_budget // max(1, estimated)),
                        "key_beats": [
                            str(block.get("hook_in") or "").strip(),
                            core_event,
                            str(block.get("hook_out") or "").strip(),
                        ],
                    })
                    chapter_cursor += 1

        volume_opening = selected_volume.get("volume_opening") if isinstance(selected_volume.get("volume_opening"), dict) else {}
        volume_ending = selected_volume.get("volume_ending") if isinstance(selected_volume.get("volume_ending"), dict) else {}

        conflict_progress = selected_volume.get("conflict_progress") if isinstance(selected_volume.get("conflict_progress"), dict) else {}
        for key in ["conflict_stage", "conflict_type", "conflict_escalation_vs_prev", "emotional_rhythm"]:
            value = selected_volume.get(key)
            if value is not None:
                conflict_progress[key] = value
        if inter_connections:
            conflict_progress["inter_volume_connections"] = inter_connections
        if global_foreshadowing_map:
            conflict_progress["global_foreshadowing_map"] = global_foreshadowing_map

        if structured_doc and isinstance(structured_doc, dict):
            volume_outline_document = {
                "volume": selected_volume if isinstance(selected_volume, dict) else {},
                "inter_volume_connections": inter_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
            }
        else:
            volume_outline_document = data.get("volume_outline_document") if isinstance(data.get("volume_outline_document"), dict) else None

        return {
            "volume_number": max(
                1,
                _safe_int(selected_volume.get("volume_index"), _safe_int(selected_volume.get("volume_number"), volume_number)),
            ),
            "volume_id": _truncate_text(selected_volume.get("volume_id") or data.get("volume_id"), 36),
            "title": _truncate_text(selected_volume.get("volume_title") or selected_volume.get("title") or data.get("title"), 240),
            "theme": _truncate_text(selected_volume.get("core_theme") or selected_volume.get("theme") or data.get("theme"), 240),
            "chapter_plans": chapter_plans,
            "volume_climax": str(
                volume_ending.get("convergence")
                or volume_ending.get("goal_result_detail")
                or selected_volume.get("volume_climax")
                or data.get("volume_climax")
                or ""
            ).strip() or None,
            "word_budget": max(1000, word_budget),
            "conflict_progress": conflict_progress if isinstance(conflict_progress, dict) and conflict_progress else None,
            "character_arc_progress": selected_volume.get("character_arc_progress")
            if isinstance(selected_volume.get("character_arc_progress"), dict) else None,
            "volume_outline_document": volume_outline_document if isinstance(volume_outline_document, dict) else None,
        }

    # =========================================================================
    # L3 章节细纲 (Beat Sheet)
    # =========================================================================

    async def get_chapter_outlines(self, volume_number: Optional[int] = None) -> List[ChapterOutline]:
        """获取章节细纲列表"""
        query = self.db.query(ChapterOutline).filter(
            ChapterOutline.novel_id == self.novel_id
        )
        if not volume_number:
            res = query.all()
            res.sort(key=lambda x: x.chapter_number or 0)
            return res

        target_volume = self.db.query(VolumeOutline).filter(
            and_(
                VolumeOutline.novel_id == self.novel_id,
                VolumeOutline.volume_number == int(volume_number),
            )
        ).first()
        if not target_volume:
            return []

        chapter_numbers = sorted({
            _safe_int(item.get("chapter_number"), 0)
            for item in (target_volume.chapter_plans or [])
            if isinstance(item, dict) and _safe_int(item.get("chapter_number"), 0) > 0
        })

        # 若 chapter_plans 尚未填充，尝试按各卷 estimated_chapters 推断范围
        if not chapter_numbers:
            volume_outlines = await self.get_volume_outlines()
            sorted_volumes = sorted(volume_outlines, key=lambda item: _safe_int(item.volume_number, 0))
            start_no = 1
            inferred_start = None
            inferred_end = None
            for item in sorted_volumes:
                doc = (
                    (item.conflict_progress or {}).get("volume_outline_document")
                    if isinstance(item.conflict_progress, dict)
                    else {}
                )
                doc_list = doc.get("volume_list") if isinstance(doc, dict) else []
                volume_doc = {}
                if isinstance(doc_list, list):
                    volume_doc = next(
                        (
                            entry for entry in doc_list
                            if isinstance(entry, dict) and _safe_int(entry.get("volume_index"), 0) == _safe_int(item.volume_number, 0)
                        ),
                        (doc_list[0] if doc_list and isinstance(doc_list[0], dict) else {}),
                    )
                estimated = _safe_int(
                    ((volume_doc.get("scale") or {}).get("estimated_chapters") if isinstance(volume_doc, dict) else None),
                    0,
                )
                if estimated <= 0:
                    estimated = max(1, _safe_int(item.word_budget, 30000) // 2500)
                end_no = start_no + estimated - 1
                if _safe_int(item.volume_number, 0) == _safe_int(volume_number, 0):
                    inferred_start = start_no
                    inferred_end = end_no
                    break
                start_no = end_no + 1
            if inferred_start and inferred_end and inferred_end >= inferred_start:
                res = query.filter(ChapterOutline.chapter_number >= inferred_start, ChapterOutline.chapter_number <= inferred_end).all()
                res.sort(key=lambda x: x.chapter_number or 0)
                return res
            return []

        res = query.filter(ChapterOutline.chapter_number.in_(chapter_numbers)).all()
        res.sort(key=lambda x: x.chapter_number or 0)
        return res

    async def get_chapter_outline(self, chapter_number: int) -> Optional[ChapterOutline]:
        """获取指定章节的细纲"""
        return self.db.query(ChapterOutline).filter(
            and_(
                ChapterOutline.novel_id == self.novel_id,
                ChapterOutline.chapter_number == chapter_number
            )
        ).first()

    async def create_chapter_outline(
        self,
        chapter_number: int,
        title: Optional[str] = None,
        summary: Optional[str] = None,
        beats: Optional[List[Dict]] = None,
        word_budget: int = 3000,
        chapter_goals: Optional[List[str]] = None,
        foreshadow_actions: Optional[Dict] = None,
        involved_characters: Optional[List[str]] = None,
        scenes: Optional[List[Dict]] = None
    ) -> ChapterOutline:
        """创建章节细纲"""
        outline = ChapterOutline(
            novel_id=self.novel_id,
            chapter_number=chapter_number,
            title=title,
            summary=summary,
            beats=beats,
            word_budget=word_budget,
            chapter_goals=chapter_goals,
            foreshadow_actions=foreshadow_actions,
            involved_characters=involved_characters,
            scenes=scenes,
            status=OutlineStatus.DRAFT
        )

        self.db.add(outline)
        self.db.commit()
        self.db.refresh(outline)

        return outline

    async def update_chapter_outline(self, chapter_number: int, **kwargs) -> Optional[ChapterOutline]:
        """更新指定章节细纲"""
        outline = await self.get_chapter_outline(chapter_number)
        if not outline:
            return None

        for key, value in kwargs.items():
            if hasattr(outline, key):
                setattr(outline, key, value)
        self.db.commit()
        self.db.refresh(outline)
        return outline

    async def delete_chapter_outline(self, chapter_number: int) -> bool:
        """删除指定章节细纲"""
        outline = await self.get_chapter_outline(chapter_number)
        if not outline:
            return False
        self.db.delete(outline)
        self.db.commit()
        return True

    async def delete_chapter_outlines_batch(self, chapter_numbers: List[int]) -> int:
        """批量删除章节细纲，返回成功删除的数量"""
        outlines = self.db.query(ChapterOutline).filter(
            ChapterOutline.novel_id == self.novel_id,
            ChapterOutline.chapter_number.in_(chapter_numbers)
        ).all()
        
        if not outlines:
            return 0
            
        count = len(outlines)
        for outline in outlines:
            self.db.delete(outline)
            
        self.db.commit()
        return count

    async def generate_chapter_outline(
        self,
        chapter_number: int,
        db: Session,
        user_id: str,
        additional_context: Optional[str] = None
    ) -> ChapterOutline:
        """
        生成章节细纲

        基于分卷大纲和前文生成详细的 Beat Sheet
        """
        # 获取相关大纲
        master = await self.get_master_outline()
        volume_outlines = await self.get_volume_outlines()

        # 确定所属卷
        volume_number = self._get_volume_for_chapter(chapter_number, volume_outlines)
        volume_outline = await self.get_volume_outline(volume_number) if volume_number else None

        # 获取小说信息
        novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()

        # 获取前章细纲（用于连贯性）
        prev_outline = await self.get_chapter_outline(chapter_number - 1)

        # 构建提示词
        prompt = self._build_chapter_outline_prompt(
            novel, master, volume_outline, prev_outline, chapter_number, additional_context
        )

        # 调用 LLM
        response = await llm_service.generate_response(
            user_input=prompt,
            system_prompt="你是一位专业的小说章节设计师。请生成详细的章节细纲（Beat Sheet）。",
            db=db,
            user_id=user_id
        )

        # 解析响应
        outline_data = self._parse_chapter_outline_response(response, chapter_number)

        # 创建或更新细纲
        existing = await self.get_chapter_outline(chapter_number)
        if existing:
            for key, value in outline_data.items():
                if hasattr(existing, key) and value is not None:
                    setattr(existing, key, value)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            return await self.create_chapter_outline(**outline_data)

    def _get_volume_for_chapter(self, chapter_number: int, volume_outlines: List[VolumeOutline]) -> Optional[int]:
        """根据章节号确定所属卷"""
        if not volume_outlines:
            return 1

        for vo in volume_outlines:
            if vo.chapter_plans:
                for cp in vo.chapter_plans:
                    if cp.get("chapter_number") == chapter_number:
                        return vo.volume_number

        # 默认返回第一卷
        return 1

    def _build_chapter_outline_prompt(
        self,
        novel: Novel,
        master: Optional[MasterOutline],
        volume_outline: Optional[VolumeOutline],
        prev_outline: Optional[ChapterOutline],
        chapter_number: int,
        additional_context: str = None
    ) -> str:
        """构建章节细纲生成提示词"""
        parts = [
            f"小说标题：{novel.title}",
            f"章节号：第{chapter_number}章"
        ]

        if master and master.core_synopsis:
            parts.append(f"核心梗概：{master.core_synopsis}")

        if volume_outline:
            parts.append(f"当前卷主题：{volume_outline.theme}")
            if volume_outline.chapter_plans:
                # 找到当前章节的规划
                for cp in volume_outline.chapter_plans:
                    if cp.get("chapter_number") == chapter_number:
                        parts.append(f"章节规划：{cp}")
                        break

        if prev_outline:
            parts.append(f"前章摘要：{prev_outline.summary}")

        if additional_context:
            parts.append(f"额外信息：{additional_context}")

        parts.append("""
请生成以下内容（以JSON格式返回）：
1. title: 章节标题
2. summary: 章节摘要（2-3句话）
3. word_budget: 字数预算
4. chapter_goals: 本章目标（数组）
5. beats: Beat Sheet（数组，每个包含 beat_number, type, content, mood, tone, word_budget）
   - type: Action/Reaction/Conflict/Outcome
   - mood: 情绪基调
   - tone: 叙述语调
6. foreshadow_actions: 伏笔动作（包含 plant, strengthen, payoff）
7. involved_characters: 涉及角色
8. scenes: 场景设定
""")

        return "\n".join(parts)

    def _parse_chapter_outline_response(self, response: str, chapter_number: int) -> Dict:
        """解析章节细纲响应"""
        import json

        if "```json" in response:
            json_str = response.split("```json")[1].split("```")[0]
        elif "```" in response:
            json_str = response.split("```")[1].split("```")[0]
        else:
            json_str = response

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError:
            data = {"summary": response}

        data["chapter_number"] = chapter_number
        return data

    # =========================================================================
    # 大纲 QA 审查
    # =========================================================================

    async def review_chapter_outline(
        self,
        chapter_number: int,
        db: Session,
        user_id: str
    ) -> Dict[str, Any]:
        """
        审查章节细纲的可写性

        返回审查结果和改进建议
        """
        outline = await self.get_chapter_outline(chapter_number)
        if not outline:
            return {"error": "Outline not found"}

        # 构建审查提示词
        prompt = f"""
请审查以下章节细纲的可写性：

章节标题：{outline.title}
章节摘要：{outline.summary}
Beat Sheet：{outline.beats}
本章目标：{outline.chapter_goals}

请评估：
1. 可写性评分（0-10分）
2. 是否有足够的细节支撑写作
3. 是否存在逻辑问题
4. 改进建议

以JSON格式返回。
"""

        response = await llm_service.generate_response(
            user_input=prompt,
            system_prompt="你是一位专业的小说编辑。请审查章节细纲的可写性。",
            db=db,
            user_id=user_id
        )

        # 解析审查结果
        import json
        if "```json" in response:
            json_str = response.split("```json")[1].split("```")[0]
        elif "```" in response:
            json_str = response.split("```")[1].split("```")[0]
        else:
            json_str = response

        try:
            result = json.loads(json_str)
        except json.JSONDecodeError:
            result = {"review": response, "writability_score": 5}

        # 更新细纲
        outline.qa_result = result
        if result.get("writability_score"):
            outline.writability_score = result["writability_score"]
        self.db.commit()

        return result

    # =========================================================================
    # 细纲到正文的衔接
    # =========================================================================

    async def prepare_writing_context(
        self,
        chapter_number: int
    ) -> Dict[str, Any]:
        """
        为章节写作准备上下文

        整合大纲信息、角色信息、伏笔等
        """
        outline = await self.get_chapter_outline(chapter_number)
        if not outline:
            return {"error": "Outline not found"}

        master = await self.get_master_outline()

        context = {
            "chapter_number": chapter_number,
            "title": outline.title,
            "summary": outline.summary,
            "word_budget": outline.word_budget,
            "beats": outline.beats or [],
            "chapter_goals": outline.chapter_goals or [],
            "foreshadow_actions": outline.foreshadow_actions or {},
            "involved_characters": outline.involved_characters or [],
            "scenes": outline.scenes or [],
            "core_synopsis": master.core_synopsis if master else None
        }

        return context

    # =========================================================================
    # 结构计算与上下文
    # =========================================================================

    async def calculate_structure(self, total_word_count: int) -> Dict[str, Any]:
        """
        根据字数计算大纲结构

        参数：
        - total_word_count: 预计总字数

        返回：
        - volume_count: 建议卷数
        - total_chapters: 总章节数
        - chapters_per_volume: 每卷章节数
        - words_per_chapter: 每章字数
        """
        WORDS_PER_CHAPTER = 2500
        WORDS_PER_VOLUME = 30000

        chapters = total_word_count // WORDS_PER_CHAPTER

        if total_word_count <= 100000:
            volumes = 1
        elif total_word_count <= 300000:
            volumes = 2
        elif total_word_count <= 600000:
            volumes = 3
        else:
            volumes = 3 + (total_word_count - 600000) // 200000

        chapters_per_volume = chapters // volumes if volumes > 0 else chapters

        return {
            "volume_count": volumes,
            "total_chapters": chapters,
            "chapters_per_volume": chapters_per_volume,
            "words_per_chapter": WORDS_PER_CHAPTER,
            "words_per_volume": WORDS_PER_VOLUME
        }

    async def get_outline_context(self) -> Dict[str, Any]:
        """
        获取已有大纲上下文，用于增量生成

        返回：
        - has_master: 是否有总大纲
        - master_data: 总大纲数据
        - existing_volumes: 已有卷数
        - volume_data: 分卷大纲数据
        """
        master = await self.get_master_outline()
        volumes = await self.get_volume_outlines()

        return {
            "has_master": master is not None,
            "master_data": {
                "id": str(master.id) if master else None,
                "core_synopsis": master.core_synopsis if master else None,
                "volume_count": master.volume_count if master else 0,
                "total_word_count": master.total_word_count if master else 0,
                "protagonist_arc": master.protagonist_arc if master else None,
                "main_conflicts": master.main_conflicts if master else None,
                "key_milestones": master.key_milestones if master else None
            },
            "existing_volumes": len(volumes),
            "volume_data": volumes
        }


# 便捷函数
async def get_outline_service(db: Session, novel_id: str) -> OutlineService:
    """获取大纲服务实例"""
    return OutlineService(db, novel_id)
