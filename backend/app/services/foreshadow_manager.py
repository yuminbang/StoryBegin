"""
Foreshadow Manager Service - 伏笔管理服务

管理伏笔全生命周期：埋设、强化、提醒、回收、复盘
支持五态流转：open -> strengthen -> payoff -> closed -> retcon
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models.memory import (
    PlotThreadV2,
    PlotThreadStatus,
    CharacterState,
    ChapterPostmortem
)
from app.models.chapter import Chapter

logger = logging.getLogger(__name__)


class ForeshadowAction(str, Enum):
    """伏笔动作类型"""
    CREATE = "create"        # 埋设伏笔
    STRENGTHEN = "strengthen"  # 强化伏笔
    REMIND = "remind"        # 提醒伏笔
    PAYOFF = "payoff"        # 回收伏笔
    CLOSE = "close"          # 完成回收
    RETCON = "retcon"        # 修正/废弃


class ForeshadowManager:
    """
    伏笔管理器

    提供伏笔的完整生命周期管理，包括：
    - 创建/埋设伏笔
    - 强化/提醒伏笔
    - 回收伏笔
    - 查询未回收伏笔
    - 生成伏笔报告
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id

    # =========================================================================
    # 伏笔创建与更新
    # =========================================================================

    async def create_thread(
        self,
        title: str,
        description: str,
        setup_text: Optional[str] = None,
        importance: str = "medium",
        intent: Optional[str] = None,
        expected_resolution_range: Optional[str] = None,
        deadline_chapter: Optional[int] = None,
        related_characters: Optional[List[str]] = None,
        dependencies: Optional[List[str]] = None,
        chapter_number: Optional[int] = None,
        chapter_id: Optional[str] = None
    ) -> PlotThreadV2:
        """
        创建/埋设新伏笔

        Args:
            title: 伏笔标题
            description: 伏笔描述
            setup_text: 埋设时的文本片段
            importance: 重要程度 (high/medium/low)
            intent: 预期回收方式
            expected_resolution_range: 预期回收范围
            deadline_chapter: 最晚回收章节
            related_characters: 关联角色
            dependencies: 依赖的其他伏笔
            chapter_number: 当前章节号
            chapter_id: 当前章节ID

        Returns:
            新创建的伏笔
        """
        thread = PlotThreadV2(
            novel_id=self.novel_id,
            title=title,
            description=description,
            setup_text=setup_text,
            importance=importance,
            intent=intent,
            expected_resolution_range=expected_resolution_range,
            deadline_chapter=deadline_chapter,
            related_characters=related_characters or [],
            dependencies=dependencies or [],
            status=PlotThreadStatus.OPEN.value,
            created_chapter_number=chapter_number,
            created_chapter_id=chapter_id,
            status_history=[{
                "status": PlotThreadStatus.OPEN.value,
                "chapter": chapter_number,
                "note": "伏笔首次埋设",
                "timestamp": datetime.utcnow().isoformat()
            }]
        )

        self.db.add(thread)
        self.db.commit()
        self.db.refresh(thread)

        logger.info(f"Created plot thread: {thread.id} - {title}")
        return thread

    async def update_thread_status(
        self,
        thread_id: str,
        action: ForeshadowAction,
        chapter_number: int,
        note: Optional[str] = None,
        chapter_id: Optional[str] = None
    ) -> PlotThreadV2:
        """
        更新伏笔状态

        Args:
            thread_id: 伏笔ID
            action: 动作类型
            chapter_number: 当前章节号
            note: 备注
            chapter_id: 当前章节ID

        Returns:
            更新后的伏笔
        """
        thread = self.db.query(PlotThreadV2).filter(
            PlotThreadV2.id == thread_id
        ).first()

        if not thread:
            raise ValueError(f"PlotThread {thread_id} not found")

        # 状态映射
        status_map = {
            ForeshadowAction.CREATE: PlotThreadStatus.OPEN,
            ForeshadowAction.STRENGTHEN: PlotThreadStatus.STRENGTHEN,
            ForeshadowAction.REMIND: PlotThreadStatus.STRENGTHEN,  # 提醒也是一种强化
            ForeshadowAction.PAYOFF: PlotThreadStatus.PAYOFF,
            ForeshadowAction.CLOSE: PlotThreadStatus.CLOSED,
            ForeshadowAction.RETCON: PlotThreadStatus.RETCON
        }

        new_status = status_map.get(action, PlotThreadStatus.OPEN)

        # 验证状态转换是否合法
        if not self._is_valid_transition(thread.status, new_status.value):
            logger.warning(
                f"Invalid status transition: {thread.status} -> {new_status.value} "
                f"for thread {thread_id}"
            )

        old_status = thread.status
        thread.status = new_status.value

        # 如果是回收，记录回收章节
        if action == ForeshadowAction.CLOSE:
            thread.resolved_chapter_id = chapter_id
            thread.resolved_chapter_number = chapter_number

        # 添加状态历史
        history = thread.status_history or []
        history.append({
            "status": new_status.value,
            "action": action.value,
            "chapter": chapter_number,
            "note": note or f"Status changed from {old_status} to {new_status.value}",
            "timestamp": datetime.utcnow().isoformat()
        })
        thread.status_history = history

        self.db.commit()
        self.db.refresh(thread)

        logger.info(f"Updated plot thread {thread_id}: {old_status} -> {new_status.value}")
        return thread

    def _is_valid_transition(self, current_status: str, new_status: str) -> bool:
        """验证状态转换是否合法"""
        # 定义合法的状态转换
        valid_transitions = {
            PlotThreadStatus.OPEN.value: [
                PlotThreadStatus.STRENGTHEN.value,
                PlotThreadStatus.PAYOFF.value,
                PlotThreadStatus.RETCON.value
            ],
            PlotThreadStatus.STRENGTHEN.value: [
                PlotThreadStatus.STRENGTHEN.value,  # 可以再次强化
                PlotThreadStatus.PAYOFF.value,
                PlotThreadStatus.RETCON.value
            ],
            PlotThreadStatus.PAYOFF.value: [
                PlotThreadStatus.CLOSED.value,
                PlotThreadStatus.RETCON.value
            ],
            PlotThreadStatus.CLOSED.value: [
                PlotThreadStatus.RETCON.value  # 已关闭的可以修正
            ],
            PlotThreadStatus.RETCON.value: []  # 已废弃的不能再转换
        }

        allowed = valid_transitions.get(current_status, [])
        return new_status in allowed

    # =========================================================================
    # 伏笔查询
    # =========================================================================

    async def get_open_threads(self) -> List[PlotThreadV2]:
        """
        获取所有未回收的伏笔

        Returns:
            未回收伏笔列表，按重要性排序
        """
        threads = self.db.query(PlotThreadV2).filter(
            and_(
                PlotThreadV2.novel_id == self.novel_id,
                PlotThreadV2.status.in_([
                    PlotThreadStatus.OPEN.value,
                    PlotThreadStatus.STRENGTHEN.value
                ])
            )
        ).order_by(
            # 按重要性排序: high -> medium -> low
            PlotThreadV2.importance.desc(),
            PlotThreadV2.created_at.asc()
        ).all()

        return threads

    async def get_threads_by_chapter(
        self,
        chapter_number: int
    ) -> List[PlotThreadV2]:
        """
        获取特定章节创建的伏笔

        Args:
            chapter_number: 章节号

        Returns:
            该章节创建的伏笔列表
        """
        threads = self.db.query(PlotThreadV2).filter(
            and_(
                PlotThreadV2.novel_id == self.novel_id,
                PlotThreadV2.created_chapter_number == chapter_number
            )
        ).all()

        return threads

    async def get_overdue_threads(
        self,
        current_chapter: int
    ) -> List[PlotThreadV2]:
        """
        获取已逾期未回收的伏笔

        Args:
            current_chapter: 当前章节号

        Returns:
            逾期伏笔列表
        """
        threads = self.db.query(PlotThreadV2).filter(
            and_(
                PlotThreadV2.novel_id == self.novel_id,
                PlotThreadV2.status.in_([
                    PlotThreadStatus.OPEN.value,
                    PlotThreadStatus.STRENGTHEN.value
                ]),
                PlotThreadV2.deadline_chapter.isnot(None),
                PlotThreadV2.deadline_chapter < current_chapter
            )
        ).all()

        return threads

    async def get_thread_by_id(self, thread_id: str) -> Optional[PlotThreadV2]:
        """根据ID获取伏笔"""
        return self.db.query(PlotThreadV2).filter(
            PlotThreadV2.id == thread_id
        ).first()

    async def search_threads(
        self,
        keyword: str,
        status: Optional[str] = None
    ) -> List[PlotThreadV2]:
        """
        搜索伏笔

        Args:
            keyword: 搜索关键词
            status: 状态过滤

        Returns:
            匹配的伏笔列表
        """
        query = self.db.query(PlotThreadV2).filter(
            PlotThreadV2.novel_id == self.novel_id
        )

        if status:
            query = query.filter(PlotThreadV2.status == status)

        # 简单的关键词匹配
        query = query.filter(
            or_(
                PlotThreadV2.title.ilike(f"%{keyword}%"),
                PlotThreadV2.description.ilike(f"%{keyword}%")
            )
        )

        return query.all()

    # =========================================================================
    # 伏笔报告与可视化
    # =========================================================================

    async def generate_thread_report(self) -> Dict[str, Any]:
        """
        生成伏笔报告

        Returns:
            包含伏笔统计和列表的报告
        """
        all_threads = self.db.query(PlotThreadV2).filter(
            PlotThreadV2.novel_id == self.novel_id
        ).all()

        # 统计
        status_counts = {}
        importance_counts = {}

        for thread in all_threads:
            status_counts[thread.status] = status_counts.get(thread.status, 0) + 1
            importance_counts[thread.importance] = importance_counts.get(thread.importance, 0) + 1

        # 获取未回收的高优先级伏笔
        open_high_priority = [
            t for t in all_threads
            if t.importance == "high" and t.status in [
                PlotThreadStatus.OPEN.value,
                PlotThreadStatus.STRENGTHEN.value
            ]
        ]

        return {
            "total_count": len(all_threads),
            "status_distribution": status_counts,
            "importance_distribution": importance_counts,
            "open_count": status_counts.get(PlotThreadStatus.OPEN.value, 0) +
                         status_counts.get(PlotThreadStatus.STRENGTHEN.value, 0),
            "closed_count": status_counts.get(PlotThreadStatus.CLOSED.value, 0),
            "high_priority_open": [{
                "id": t.id,
                "title": t.title,
                "status": t.status,
                "created_chapter": t.created_chapter_number,
                "deadline": t.deadline_chapter
            } for t in open_high_priority],
            "threads": [{
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "status": t.status,
                "importance": t.importance,
                "created_chapter": t.created_chapter_number,
                "deadline": t.deadline_chapter,
                "intent": t.intent
            } for t in all_threads]
        }

    async def export_thread_ledger(self) -> List[Dict[str, Any]]:
        """
        导出伏笔台账

        Returns:
            可用于外部导出的伏笔列表
        """
        threads = self.db.query(PlotThreadV2).filter(
            PlotThreadV2.novel_id == self.novel_id
        ).order_by(PlotThreadV2.created_chapter_number).all()

        return [{
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "status": t.status,
            "importance": t.importance,
            "intent": t.intent,
            "expected_resolution_range": t.expected_resolution_range,
            "deadline_chapter": t.deadline_chapter,
            "related_characters": t.related_characters,
            "created_chapter": t.created_chapter_number,
            "status_history": t.status_history,
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None
        } for t in threads]

    # =========================================================================
    # 章节相关操作
    # =========================================================================

    async def get_threads_for_chapter(
        self,
        chapter_number: int
    ) -> Dict[str, Any]:
        """
        获取章节相关的伏笔信息

        包括：
        - 本章需要处理的伏笔（即将到期）
        - 本章可以埋设的伏笔建议
        - 前几章已埋但未强化的伏笔

        Args:
            chapter_number: 章节号

        Returns:
            章节伏笔上下文
        """
        # 获取所有未回收伏笔
        open_threads = await self.get_open_threads()

        # 即将到期的伏笔（未来3章内到期）
        upcoming_deadline = []
        for t in open_threads:
            if t.deadline_chapter and t.deadline_chapter <= chapter_number + 3:
                upcoming_deadline.append(t)

        # 建议强化的伏笔（5章前埋设的）
        suggest_strengthen = []
        for t in open_threads:
            if t.created_chapter_number and t.created_chapter_number <= chapter_number - 5:
                if t.status == PlotThreadStatus.OPEN.value:
                    suggest_strengthen.append(t)

        # 本章创建的伏笔
        chapter_threads = await self.get_threads_by_chapter(chapter_number)

        return {
            "chapter_number": chapter_number,
            "upcoming_deadline": [{
                "id": t.id,
                "title": t.title,
                "deadline": t.deadline_chapter,
                "importance": t.importance
            } for t in upcoming_deadline],
            "suggest_strengthen": [{
                "id": t.id,
                "title": t.title,
                "created_chapter": t.created_chapter_number,
                "description": t.description[:100] if t.description else ""
            } for t in suggest_strengthen],
            "chapter_created": [{
                "id": t.id,
                "title": t.title,
                "status": t.status
            } for t in chapter_threads],
            "open_count": len(open_threads)
        }

    async def get_recommended_actions(
        self,
        chapter_number: int
    ) -> List[Dict[str, Any]]:
        """
        获取推荐的伏笔动作

        Args:
            chapter_number: 当前章节号

        Returns:
            推荐动作列表
        """
        recommendations = []

        # 检查即将到期的伏笔
        upcoming = await self.get_overdue_threads(chapter_number)
        for t in upcoming:
            recommendations.append({
                "type": "urgent",
                "thread_id": t.id,
                "title": t.title,
                "action": "payoff",
                "reason": f"伏笔已逾期（截止章节: {t.deadline_chapter}）",
                "importance": t.importance
            })

        # 检查长期未处理的伏笔
        open_threads = await self.get_open_threads()
        for t in open_threads:
            if t.created_chapter_number and t.created_chapter_number <= chapter_number - 10:
                if t.status == PlotThreadStatus.OPEN.value:
                    recommendations.append({
                        "type": "suggestion",
                        "thread_id": t.id,
                        "title": t.title,
                        "action": "strengthen",
                        "reason": f"伏笔已埋设{chapter_number - t.created_chapter_number}章未处理",
                        "importance": t.importance
                    })

        return recommendations


# =========================================================================
# 伏笔工具函数（供 Planner 和 Reviewer 使用）
# =========================================================================

async def get_foreshadow_context_for_planner(
    db: Session,
    novel_id: str,
    chapter_number: int
) -> str:
    """
    为 Planner 生成伏笔上下文字符串

    Args:
        db: 数据库会话
        novel_id: 小说ID
        chapter_number: 章节号

    Returns:
        格式化的伏笔上下文字符串
    """
    manager = ForeshadowManager(db, novel_id)
    context = await manager.get_threads_for_chapter(chapter_number)

    parts = ["【伏笔上下文】"]

    # 即将到期的伏笔
    if context["upcoming_deadline"]:
        parts.append("\n⚠️ 即将到期的伏笔（需要在本章或近期回收）:")
        for t in context["upcoming_deadline"]:
            parts.append(f"  - [{t['importance'].upper()}] {t['title']} (ID: {t['id']}, 截止: 第{t['deadline']}章)")

    # 建议强化的伏笔
    if context["suggest_strengthen"]:
        parts.append("\n💡 建议在本章强化的伏笔:")
        for t in context["suggest_strengthen"]:
            parts.append(f"  - {t['title']} (第{t['created_chapter']}章埋设, ID: {t['id']})")

    # 未回收伏笔数量
    parts.append(f"\n📊 当前未回收伏笔: {context['open_count']} 个")

    if context["open_count"] == 0:
        parts.append("  （无未回收伏笔，可以考虑埋设新伏笔）")

    return "\n".join(parts)


async def get_foreshadow_checklist_for_reviewer(
    db: Session,
    novel_id: str,
    chapter_number: int
) -> str:
    """
    为 Reviewer 生成伏笔检查清单

    Args:
        db: 数据库会话
        novel_id: 小说ID
        chapter_number: 章节号

    Returns:
        格式化的伏笔检查清单
    """
    manager = ForeshadowManager(db, novel_id)

    # 获取推荐动作
    recommendations = await manager.get_recommended_actions(chapter_number)

    # 获取本章相关伏笔
    chapter_context = await manager.get_threads_for_chapter(chapter_number)

    parts = ["【伏笔检查清单】"]

    # 检查项
    parts.append("\n请检查以下几点:")

    if chapter_context["chapter_created"]:
        parts.append("\n1. 本章新埋设的伏笔:")
        for t in chapter_context["chapter_created"]:
            parts.append(f"   - {t['title']} (状态: {t['status']})")

    if recommendations:
        parts.append("\n2. 需要关注的伏笔:")
        for r in recommendations:
            prefix = "⚠️" if r["type"] == "urgent" else "💡"
            parts.append(f"   {prefix} {r['title']}: {r['reason']}")

    # 通用检查项
    parts.append("\n3. 通用检查:")
    parts.append("   - [ ] 本章是否有新伏笔埋设？如有，请在 Beat Sheet 中标注")
    parts.append("   - [ ] 本章是否有伏笔被强化/提及？")
    parts.append("   - [ ] 本章是否有伏笔回收？")
    parts.append("   - [ ] 是否存在与现有伏笔冲突的情节？")

    return "\n".join(parts)