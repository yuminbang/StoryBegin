"""
Chapter Workflow Service - 五段式章节闭环

实现：Preflight → Beat → Write → Review → Postmortem

每个阶段都有明确的输入、处理和输出。
"""

import logging
import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.memory import (
    CanonSnapshot,
    PlotThreadV2,
    PlotThreadStatus,
    ChapterPostmortem
)
from app.models.chapter import Chapter
from app.models.character import Character
from app.models.world import WorldCategory, WorldEntry
from app.services.memory_hub import MemoryHub, Canonizer
from app.services.foreshadow_manager import ForeshadowManager

logger = logging.getLogger(__name__)


# =============================================================================
# 阶段 1: Preflight - 写前检索与约束下发
# =============================================================================

class PreflightService:
    """
    Preflight 服务

    职责：在写作前收集所有必要的上下文和约束
    输出：Context Bundle（约束包）
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id
        self.memory = MemoryHub(db, novel_id)
        self.foreshadow = ForeshadowManager(db, novel_id)

    async def execute(
        self,
        chapter_number: int,
        target_word_count: int = 3000,
        style_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        执行 Preflight 阶段

        Args:
            chapter_number: 章节号
            target_word_count: 目标字数
            style_id: 风格ID（可选）

        Returns:
            Context Bundle - 写前约束包
        """
        logger.info(f"Preflight: Preparing context for chapter {chapter_number}")

        context_bundle = {
            "chapter_number": chapter_number,
            "target_word_count": target_word_count,
            "generated_at": datetime.utcnow().isoformat()
        }

        # 1. 获取 Canon 设定
        canon = await self.memory.get_canon()
        context_bundle["canon"] = {
            "world_settings": canon.get("world_settings", []),
            "characters": canon.get("characters", []),
            "outline": canon.get("outline", {})
        }

        # 2. 获取工作记忆上下文
        working_memory = await self.memory.get_working_memory_context(chapter_number)
        context_bundle["previous_chapters"] = working_memory.get("previous_chapters", [])

        # 3. 获取未回收伏笔
        open_threads = await self.foreshadow.get_open_threads()
        context_bundle["open_plot_threads"] = [{
            "id": t.id,
            "title": t.title,
            "status": t.status,
            "importance": t.importance,
            "created_chapter": t.created_chapter_number,
            "deadline": t.deadline_chapter,
            "description": t.description[:200] if t.description else ""
        } for t in open_threads]

        # 4. 获取章节相关伏笔建议
        foreshadow_context = await self.foreshadow.get_threads_for_chapter(chapter_number)
        context_bundle["foreshadow_suggestions"] = {
            "upcoming_deadline": foreshadow_context.get("upcoming_deadline", []),
            "suggest_strengthen": foreshadow_context.get("suggest_strengthen", [])
        }

        # 5. 获取风格卡（如果指定）
        if style_id:
            style_card = await self._get_style_card(style_id)
            context_bundle["style_card"] = style_card
        else:
            context_bundle["style_card"] = None

        # 6. 生成约束清单
        context_bundle["constraints"] = self._generate_constraints(
            canon, open_threads, target_word_count
        )

        return context_bundle

    async def _get_style_card(self, style_id: str) -> Optional[Dict[str, Any]]:
        """获取风格卡"""
        # TODO: 从 AuthorStyle 服务获取
        return None

    def _generate_constraints(
        self,
        canon: Dict[str, Any],
        open_threads: List[Any],
        target_word_count: int
    ) -> Dict[str, Any]:
        """生成约束清单"""
        constraints = {
            "word_count": {
                "minimum": target_word_count,
                "tolerance": 100,  # 容差
                "strategy": "expand_if_needed"
            },
            "character_consistency": {
                "characters_in_canon": [c["id"] for c in canon.get("characters", [])],
                "check_points": ["name", "role", "description", "gender", "faction"]
            },
            "plot_consistency": {
                "open_threads_count": len(open_threads),
                "high_priority_threads": [t.id for t in open_threads if t.importance == "high"]
            },
            "foreshadow_requirements": {
                "must_handle": [],  # 必须处理的伏笔
                "can_create": True,  # 是否可以创建新伏笔
                "max_new_threads": 2  # 每章最多创建的新伏笔数
            }
        }

        return constraints


# =============================================================================
# 阶段 2: Beat Sheet 生成
# =============================================================================

class BeatSheetService:
    """
    Beat Sheet 服务

    职责：将章节拆分为多个场景/节拍
    输出：Beat Sheet（场景列表 + 字数分配 + 伏笔动作）
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id

    async def generate(
        self,
        context_bundle: Dict[str, Any],
        chapter_outline: Optional[str] = None,
        num_beats: int = 6
    ) -> List[Dict[str, Any]]:
        """
        生成 Beat Sheet

        Args:
            context_bundle: Preflight 输出的约束包
            chapter_outline: 章节大纲（可选）
            num_beats: 场景数量

        Returns:
            Beat Sheet 列表
        """
        target_words = context_bundle.get("target_word_count", 3000)
        open_threads = context_bundle.get("open_plot_threads", [])
        foreshadow_suggestions = context_bundle.get("foreshadow_suggestions", {})

        # 计算每个场景的字数预算
        words_per_beat = target_words // num_beats
        # 留出一些缓冲
        beat_word_budget = [words_per_beat] * num_beats
        # 最后一个场景多分配一些
        beat_word_budget[-1] += target_words - sum(beat_word_budget)

        beat_sheet = []

        for i in range(num_beats):
            beat_id = str(uuid.uuid4())[:8]

            beat = {
                "beat_id": beat_id,
                "beat_index": i + 1,
                "title": f"场景 {i + 1}",
                "action": "",
                "characters": [],
                "conflict": None,
                "emotion_beat": self._suggest_emotion_beat(i, num_beats),
                "foreshadow_action": None,
                "foreshadow_id": None,
                "target_words": beat_word_budget[i],
                "actual_words": 0,
                "status": "pending",
                "content": None
            }

            # 根据伏笔建议分配伏笔动作
            beat = self._assign_foreshadow_action(
                beat, i, open_threads, foreshadow_suggestions, num_beats
            )

            beat_sheet.append(beat)

        return beat_sheet

    def _suggest_emotion_beat(self, index: int, total: int) -> str:
        """建议情绪节拍"""
        # 压 → 抬 → 爆 → 收 的基本节奏
        if total <= 4:
            patterns = ["setup", "rising", "climax", "falling"]
        else:
            # 扩展模式
            patterns = ["setup", "rising", "rising", "tension", "climax", "falling"]

        if index < len(patterns):
            return patterns[index]
        return "neutral"

    def _assign_foreshadow_action(
        self,
        beat: Dict[str, Any],
        beat_index: int,
        open_threads: List[Dict],
        suggestions: Dict[str, Any],
        total_beats: int
    ) -> Dict[str, Any]:
        """
        为 Beat 分配伏笔动作

        策略：
        - 开头的 Beat 可以创建新伏笔
        - 中间的 Beat 可以强化已有伏笔
        - 结尾的 Beat 可以回收伏笔
        """
        # 检查即将到期的伏笔
        upcoming = suggestions.get("upcoming_deadline", [])
        strengthen_suggestions = suggestions.get("suggest_strengthen", [])

        # 策略：在开头和中间处理伏笔
        if beat_index <= 2 and upcoming:
            # 开头的场景：处理即将到期的伏笔
            urgent = upcoming[0]
            beat["foreshadow_action"] = "strengthen"
            beat["foreshadow_id"] = urgent.get("id")
            beat["foreshadow_note"] = f"强化伏笔: {urgent.get('title')}"

        elif beat_index <= total_beats // 2 and strengthen_suggestions:
            # 中间的场景：强化长期未处理的伏笔
            suggest = strengthen_suggestions[0]
            beat["foreshadow_action"] = "strengthen"
            beat["foreshadow_id"] = suggest.get("id")
            beat["foreshadow_note"] = f"提及伏笔: {suggest.get('title')}"

        elif beat_index == total_beats and upcoming:
            # 最后的场景：可以回收伏笔
            urgent = upcoming[0]
            if urgent.get("deadline", 999) <= beat_index:
                beat["foreshadow_action"] = "payoff"
                beat["foreshadow_id"] = urgent.get("id")
                beat["foreshadow_note"] = f"回收伏笔: {urgent.get('title')}"

        return beat


# =============================================================================
# 阶段 5: Postmortem - 持续学习与记忆更新
# =============================================================================

class PostmortemService:
    """
    Postmortem 服务

    职责：章节完成后的复盘和知识沉淀
    输出：Canon Diff + Ledger 更新 + 技巧/素材沉淀
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id
        self.memory = MemoryHub(db, novel_id)
        self.canonizer = Canonizer(self.memory)
        self.foreshadow = ForeshadowManager(db, novel_id)

    async def execute(
        self,
        chapter_id: str,
        chapter_number: int,
        beat_sheet: List[Dict[str, Any]],
        chapter_content: str,
        qa_report: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行 Postmortem 阶段

        Args:
            chapter_id: 章节ID
            chapter_number: 章节号
            beat_sheet: 完成的 Beat Sheet
            chapter_content: 章节正文
            qa_report: QA 评分报告

        Returns:
            Postmortem 结果
        """
        logger.info(f"Postmortem: Processing chapter {chapter_number}")

        result = {
            "chapter_id": chapter_id,
            "chapter_number": chapter_number,
            "canon_updates": [],
            "foreshadow_updates": [],
            "techniques_mined": [],
            "materials_mined": [],
            "postmortem_id": None
        }

        # 1. 处理伏笔状态变更
        foreshadow_updates = await self._process_foreshadow_changes(
            beat_sheet, chapter_number, chapter_id
        )
        result["foreshadow_updates"] = foreshadow_updates

        # 2. 检测 Canon 变更
        canon_changes = await self._detect_canon_changes(
            chapter_content, beat_sheet
        )

        # 3. 如果有 Canon 变更，创建快照
        if canon_changes.get("requires_snapshot", False):
            snapshot = await self.memory.create_canon_snapshot(
                chapter_id=chapter_id,
                change_summary=canon_changes.get("summary")
            )
            result["canon_updates"].append({
                "snapshot_id": snapshot.id,
                "version": snapshot.version
            })

        # 4. 挖掘有效技巧
        techniques = await self._mine_techniques(beat_sheet, qa_report)
        result["techniques_mined"] = techniques

        # 5. 提取素材（金句、意象等）
        materials = await self._mine_materials(chapter_content)
        result["materials_mined"] = materials

        # 6. 创建复盘记录
        postmortem = await self.memory.create_postmortem(
            chapter_id=chapter_id,
            chapter_number=chapter_number,
            canon_diff=canon_changes.get("diff", []),
            foreshadow_updates=foreshadow_updates,
            techniques_mined=techniques,
            materials_mined=materials,
            qa_score=qa_report
        )
        result["postmortem_id"] = postmortem.id

        return result

    async def _process_foreshadow_changes(
        self,
        beat_sheet: List[Dict[str, Any]],
        chapter_number: int,
        chapter_id: str
    ) -> List[Dict[str, Any]]:
        """处理伏笔状态变更"""
        updates = []

        for beat in beat_sheet:
            action = beat.get("foreshadow_action")
            thread_id = beat.get("foreshadow_id")

            if action and thread_id:
                try:
                    from app.services.foreshadow_manager import ForeshadowAction

                    action_map = {
                        "create": ForeshadowAction.CREATE,
                        "strengthen": ForeshadowAction.STRENGTHEN,
                        "payoff": ForeshadowAction.PAYOFF,
                        "close": ForeshadowAction.CLOSE
                    }

                    foreshadow_action = action_map.get(action)
                    if foreshadow_action:
                        await self.foreshadow.update_thread_status(
                            thread_id=thread_id,
                            action=foreshadow_action,
                            chapter_number=chapter_number,
                            note=f"Beat: {beat.get('title')}",
                            chapter_id=chapter_id
                        )

                        updates.append({
                            "thread_id": thread_id,
                            "action": action,
                            "beat_id": beat.get("beat_id")
                        })

                except Exception as e:
                    logger.warning(f"Failed to update foreshadow {thread_id}: {e}")

        return updates

    async def _detect_canon_changes(
        self,
        chapter_content: str,
        beat_sheet: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        检测 Canon 变更

        简化版：主要检测新角色、新设定等
        完整版需要 NLP 分析
        """
        changes = {
            "requires_snapshot": False,
            "diff": [],
            "summary": None
        }

        # TODO: 实现更智能的变更检测
        # 目前使用简化逻辑：检查 Beat Sheet 中是否有新角色标记

        return changes

    async def _mine_techniques(
        self,
        beat_sheet: List[Dict[str, Any]],
        qa_report: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        挖掘有效技巧

        从高质量的 Beat 中提取写作技巧
        """
        techniques = []

        # 如果整体评分较高，可以提取技巧
        consistency_score = qa_report.get("consistency_score", 0)
        if consistency_score >= 4.0:
            for beat in beat_sheet:
                if beat.get("actual_words", 0) >= beat.get("target_words", 0) * 0.9:
                    techniques.append({
                        "name": f"场景写作技巧",
                        "category": "叙事",
                        "scene_type": beat.get("emotion_beat"),
                        "effectiveness": consistency_score,
                        "description": f"有效的{beat.get('emotion_beat')}场景构建"
                    })

        return techniques

    async def _mine_materials(self, chapter_content: str) -> List[Dict[str, Any]]:
        """
        提取素材

        从章节中提取金句、意象等
        """
        materials = []

        # 简化版：按段落提取可能的高质量素材
        paragraphs = chapter_content.split("\n\n")
        for p in paragraphs:
            if len(p) > 50 and len(p) < 200:
                # 可能是金句的段落
                if any(marker in p for marker in ["！", "？", "……", "「"]):
                    materials.append({
                        "type": "金句候选",
                        "content": p[:100],
                        "tags": ["待审核"]
                    })

        return materials[:5]  # 最多返回5个


# =============================================================================
# QA Gate - 质量检查闸门
# =============================================================================

class QAGateService:
    """
    QA Gate 服务

    职责：章节交付前的硬性检查
    输出：QA Report + 是否通过
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id
        self.foreshadow = ForeshadowManager(db, novel_id)

    async def check(
        self,
        chapter_content: str,
        beat_sheet: List[Dict[str, Any]],
        target_word_count: int,
        context_bundle: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行 QA 检查

        Args:
            chapter_content: 章节正文
            beat_sheet: Beat Sheet
            target_word_count: 目标字数
            context_bundle: 约束包

        Returns:
            QA Report
        """
        report = {
            "word_count_achieved": False,
            "consistency_score": 0.0,
            "character_consistency": 0.0,
            "plot_coherence": 0.0,
            "foreshadow_handled": False,
            "issues": [],
            "suggestions": [],
            "passed": False
        }

        # 1. 字数检查
        actual_word_count = len(chapter_content)
        report["actual_word_count"] = actual_word_count
        report["word_count_achieved"] = actual_word_count >= target_word_count

        if not report["word_count_achieved"]:
            report["issues"].append(
                f"字数不足：{actual_word_count}/{target_word_count}，差 {target_word_count - actual_word_count} 字"
            )
            report["suggestions"].append("建议补充冲突细节或角色心理描写")

        # 2. 一致性检查（简化版）
        report["consistency_score"] = await self._check_consistency(
            chapter_content, context_bundle
        )

        # 3. 伏笔处理检查
        foreshadow_result = await self._check_foreshadow(
            beat_sheet, context_bundle
        )
        report["foreshadow_handled"] = foreshadow_result["handled"]
        report["issues"].extend(foreshadow_result.get("issues", []))

        # 4. 综合评分
        report["consistency_score"] = (
            report["character_consistency"] * 0.3 +
            report["plot_coherence"] * 0.3 +
            (4.0 if report["word_count_achieved"] else 2.0) +
            (4.0 if report["foreshadow_handled"] else 2.0)
        ) / 2

        # 5. 是否通过
        report["passed"] = (
            report["word_count_achieved"] and
            report["consistency_score"] >= 3.0
        )

        return report

    async def _check_consistency(
        self,
        chapter_content: str,
        context_bundle: Dict[str, Any]
    ) -> float:
        """检查一致性"""
        # 简化版：检查角色名是否正确
        characters = context_bundle.get("canon", {}).get("characters", [])
        if not characters:
            return 4.0  # 没有角色设定，默认通过

        score = 4.0
        for char in characters:
            name = char.get("name", "")
            if name and name in chapter_content:
                # 角色出现，加分
                score = min(5.0, score + 0.2)

        return score

    async def _check_foreshadow(
        self,
        beat_sheet: List[Dict[str, Any]],
        context_bundle: Dict[str, Any]
    ) -> Dict[str, Any]:
        """检查伏笔处理"""
        result = {
            "handled": True,
            "issues": []
        }

        upcoming = context_bundle.get("foreshadow_suggestions", {}).get("upcoming_deadline", [])

        if not upcoming:
            return result

        # 检查即将到期的伏笔是否被处理
        handled_ids = set()
        for beat in beat_sheet:
            if beat.get("foreshadow_id"):
                handled_ids.add(beat.get("foreshadow_id"))

        for thread in upcoming:
            if thread.get("id") not in handled_ids:
                result["issues"].append(
                    f"伏笔「{thread.get('title')}」即将到期但未在本章处理"
                )
                result["handled"] = False

        return result

    async def generate_expansion_suggestions(
        self,
        chapter_content: str,
        target_word_count: int,
        beat_sheet: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        生成扩写建议

        当字数不足时，提供具体的扩写方向
        """
        suggestions = []
        deficit = target_word_count - len(chapter_content)

        if deficit <= 0:
            return suggestions

        # 优先级：冲突 > 代价 > 信息增量 > 具象细节
        suggestion_types = [
            {
                "type": "conflict",
                "priority": 1,
                "description": "增加场景冲突",
                "example": "在对话中加入观点对立，或增加外部干扰"
            },
            {
                "type": "cost",
                "priority": 2,
                "description": "增加角色付出的代价",
                "example": "描述角色在行动中的心理挣扎或实际损失"
            },
            {
                "type": "information",
                "priority": 3,
                "description": "推进主线或揭露细节",
                "example": "透露更多关于伏笔的线索"
            },
            {
                "type": "detail",
                "priority": 4,
                "description": "增加感官细节",
                "example": "添加环境描写、微动作、感官体验"
            }
        ]

        # 找出字数不足的 Beat
        for beat in beat_sheet:
            if beat.get("actual_words", 0) < beat.get("target_words", 0) * 0.8:
                suggestions.append({
                    "beat_id": beat.get("beat_id"),
                    "beat_title": beat.get("title"),
                    "deficit": beat.get("target_words", 0) - beat.get("actual_words", 0),
                    "suggestions": suggestion_types
                })

        return suggestions