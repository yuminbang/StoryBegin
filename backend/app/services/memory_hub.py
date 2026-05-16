"""
Memory Hub Service - 三层记忆架构

L1 Canon: 权威静态记忆 - 世界观、角色卡、大纲、力量体系
L2 Plot State: 动态剧情记忆 - 角色状态、关系变化、进度、时间线
L3 Working Memory: 工作记忆 - 当前章节上下文、滑动窗口
"""

import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from copy import deepcopy

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.memory import (
    CanonSnapshot,
    PlotThreadV2,
    PlotThreadStatus,
    CharacterState,
    ChapterPostmortem,
    TimelineEvent
)
from app.models.novel import Novel
from app.models.character import Character
from app.models.world import WorldCategory, WorldEntry
from app.models.chapter import Chapter
from app.models.volume import Volume

logger = logging.getLogger(__name__)


class MemoryHub:
    """
    记忆中台 - 管理三层记忆架构
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id
        self._canon_cache = None

    # =========================================================================
    # L1 Canon - 权威静态记忆
    # =========================================================================

    async def get_canon(self, use_cache: bool = True) -> Dict[str, Any]:
        """
        获取当前 Canon（权威设定）

        Returns:
            包含世界观、角色、大纲等权威设定的字典
        """
        if use_cache and self._canon_cache:
            return self._canon_cache

        canon = {
            "novel_id": self.novel_id,
            "world_settings": await self._get_world_settings(),
            "characters": await self._get_characters(),
            "outline": await self._get_outline(),
            "power_systems": await self._get_power_systems(),
            "important_items": []
        }

        self._canon_cache = canon
        return canon

    async def _get_world_settings(self) -> List[Dict[str, Any]]:
        """获取世界观设定"""
        categories = self.db.query(WorldCategory).filter(
            WorldCategory.novel_id == self.novel_id
        ).all()

        result = []
        for cat in categories:
            entries = self.db.query(WorldEntry).filter(
                WorldEntry.category_id == cat.id
            ).all()

            result.append({
                "category_id": cat.id,
                "category_name": cat.name,
                "icon": cat.icon,
                "entries": [{
                    "id": e.id,
                    "name": e.name,
                    "aliases": e.aliases or [],
                    "description": e.description,
                    "attributes": e.attributes or {},
                    "tags": e.tags or [],
                    "related_characters": e.related_characters or []
                } for e in entries]
            })

        return result

    async def _get_characters(self) -> List[Dict[str, Any]]:
        """获取角色卡"""
        characters = self.db.query(Character).filter(
            Character.novel_id == self.novel_id
        ).all()

        return [{
            "id": c.id,
            "name": c.name,
            "role": c.role,
            "description": c.description or "",
            "gender": c.gender,
            "initial_age": c.initial_age,
            "current_age": c.current_age,
            "faction": c.faction,
            "aliases": c.aliases or [],
            "relationships": []  # TODO: 从 relationship 表获取
        } for c in characters]

    async def _get_outline(self) -> Dict[str, Any]:
        """获取大纲"""
        novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
        if not novel:
            return {}

        return {
            "synopsis": novel.synopsis,
            "outline": novel.outline,
            "genres": novel.genres or [],
            "expected_word_count": novel.expected_word_count
        }

    async def _get_power_systems(self) -> List[Dict[str, Any]]:
        """获取力量体系（从世界观中提取）"""
        # 查找力量体系分类
        power_category = self.db.query(WorldCategory).filter(
            and_(
                WorldCategory.novel_id == self.novel_id,
                WorldCategory.name.ilike("%力量%")
            )
        ).first()

        if not power_category:
            return []

        entries = self.db.query(WorldEntry).filter(
            WorldEntry.category_id == power_category.id
        ).all()

        return [{
            "id": e.id,
            "name": e.name,
            "description": e.description,
            "attributes": e.attributes or {}
        } for e in entries]

    async def create_canon_snapshot(
        self,
        chapter_id: Optional[str] = None,
        change_summary: Optional[str] = None
    ) -> CanonSnapshot:
        """
        创建 Canon 快照

        Args:
            chapter_id: 触发变更的章节ID
            change_summary: 变更描述

        Returns:
            新创建的快照
        """
        # 获取最新版本号
        latest = self.db.query(CanonSnapshot).filter(
            CanonSnapshot.novel_id == self.novel_id
        ).order_by(CanonSnapshot.version.desc()).first()

        new_version = (latest.version + 1) if latest else 1

        # 获取当前 canon
        canon = await self.get_canon(use_cache=False)

        # 计算差异
        diff = []
        if latest:
            diff = self._compute_diff(latest.snapshot, canon)

        # 创建快照
        snapshot = CanonSnapshot(
            novel_id=self.novel_id,
            version=new_version,
            snapshot=canon,
            diff_from_prev=diff,
            change_summary=change_summary,
            triggered_by_chapter=chapter_id
        )

        self.db.add(snapshot)
        self.db.commit()
        self.db.refresh(snapshot)

        # 清除缓存
        self._canon_cache = None

        logger.info(f"Created canon snapshot v{new_version} for novel {self.novel_id}")
        return snapshot

    def _compute_diff(
        self,
        old_snapshot: Dict[str, Any],
        new_snapshot: Dict[str, Any],
        path: str = ""
    ) -> List[Dict[str, Any]]:
        """计算两个快照之间的差异"""
        diff = []

        # 简化的差异计算
        if old_snapshot != new_snapshot:
            # 检查每个顶级键
            all_keys = set(old_snapshot.keys()) | set(new_snapshot.keys())

            for key in all_keys:
                old_val = old_snapshot.get(key)
                new_val = new_snapshot.get(key)

                if old_val != new_val:
                    if old_val is None:
                        diff.append({
                            "type": "add",
                            "path": key,
                            "old": None,
                            "new": new_val
                        })
                    elif new_val is None:
                        diff.append({
                            "type": "delete",
                            "path": key,
                            "old": old_val,
                            "new": None
                        })
                    else:
                        diff.append({
                            "type": "update",
                            "path": key,
                            "old": old_val,
                            "new": new_val
                        })

        return diff

    async def get_canon_history(
        self,
        limit: int = 10
    ) -> List[CanonSnapshot]:
        """获取 Canon 变更历史"""
        snapshots = self.db.query(CanonSnapshot).filter(
            CanonSnapshot.novel_id == self.novel_id
        ).order_by(CanonSnapshot.version.desc()).limit(limit).all()

        return snapshots

    # =========================================================================
    # L2 Plot State - 动态剧情记忆
    # =========================================================================

    async def get_open_plot_threads(self) -> List[PlotThreadV2]:
        """获取未回收的伏笔列表"""
        threads = self.db.query(PlotThreadV2).filter(
            and_(
                PlotThreadV2.novel_id == self.novel_id,
                PlotThreadV2.status.in_([
                    PlotThreadStatus.OPEN.value,
                    PlotThreadStatus.STRENGTHEN.value
                ])
            )
        ).order_by(PlotThreadV2.importance.desc()).all()

        return threads

    async def update_plot_thread_status(
        self,
        thread_id: str,
        new_status: PlotThreadStatus,
        chapter_number: int,
        note: Optional[str] = None
    ) -> PlotThreadV2:
        """更新伏笔状态"""
        thread = self.db.query(PlotThreadV2).filter(
            PlotThreadV2.id == thread_id
        ).first()

        if not thread:
            raise ValueError(f"PlotThread {thread_id} not found")

        old_status = thread.status
        thread.status = new_status.value

        # 添加状态历史
        history = thread.status_history or []
        history.append({
            "status": new_status.value,
            "chapter": chapter_number,
            "note": note or f"Status changed from {old_status} to {new_status.value}",
            "timestamp": datetime.utcnow().isoformat()
        })
        thread.status_history = history

        self.db.commit()
        self.db.refresh(thread)

        return thread

    async def create_plot_thread(
        self,
        title: str,
        description: str,
        setup_text: Optional[str] = None,
        importance: str = "medium",
        expected_resolution_range: Optional[str] = None,
        chapter_number: Optional[int] = None,
        chapter_id: Optional[str] = None
    ) -> PlotThreadV2:
        """创建新伏笔"""
        thread = PlotThreadV2(
            novel_id=self.novel_id,
            title=title,
            description=description,
            setup_text=setup_text,
            importance=importance,
            expected_resolution_range=expected_resolution_range,
            created_chapter_number=chapter_number,
            created_chapter_id=chapter_id,
            status=PlotThreadStatus.OPEN.value,
            status_history=[{
                "status": "open",
                "chapter": chapter_number,
                "note": "伏笔首次埋设",
                "timestamp": datetime.utcnow().isoformat()
            }]
        )

        self.db.add(thread)
        self.db.commit()
        self.db.refresh(thread)

        return thread

    async def get_character_states(
        self,
        character_id: Optional[str] = None
    ) -> List[CharacterState]:
        """获取角色状态"""
        query = self.db.query(CharacterState).filter(
            CharacterState.novel_id == self.novel_id
        )

        if character_id:
            query = query.filter(CharacterState.character_id == character_id)

        return query.all()

    async def update_character_state(
        self,
        character_id: str,
        state_type: str,
        state_key: str,
        state_value: str,
        chapter_number: int,
        reason: Optional[str] = None,
        chapter_id: Optional[str] = None
    ) -> CharacterState:
        """更新角色状态"""
        state = CharacterState(
            novel_id=self.novel_id,
            character_id=character_id,
            state_type=state_type,
            state_key=state_key,
            state_value=state_value,
            chapter_number=chapter_number,
            changed_by_chapter=chapter_id,
            changed_reason=reason
        )

        self.db.add(state)
        self.db.commit()
        self.db.refresh(state)

        return state

    async def get_timeline_events(
        self,
        limit: int = 50
    ) -> List[TimelineEvent]:
        """获取时间线事件"""
        events = self.db.query(TimelineEvent).filter(
            TimelineEvent.novel_id == self.novel_id
        ).order_by(TimelineEvent.chapter_number.desc()).limit(limit).all()

        return events

    async def add_timeline_event(
        self,
        event_name: str,
        event_type: str,
        description: str,
        chapter_number: int,
        in_story_time: Optional[str] = None,
        participants: Optional[List[str]] = None,
        chapter_id: Optional[str] = None
    ) -> TimelineEvent:
        """添加时间线事件"""
        event = TimelineEvent(
            novel_id=self.novel_id,
            event_name=event_name,
            event_type=event_type,
            description=description,
            in_story_time=in_story_time,
            chapter_number=chapter_number,
            participants=participants or [],
            chapter_id=chapter_id
        )

        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        return event

    # =========================================================================
    # L3 Working Memory - 工作记忆
    # =========================================================================

    async def get_working_memory_context(
        self,
        current_chapter_number: int,
        window_size: int = 3
    ) -> Dict[str, Any]:
        """
        获取工作记忆上下文

        包含前 N 章的摘要和当前章节的相关信息
        """
        # 获取该小说的所有章节（通过 Volume 关联）
        # 首先获取该小说的所有 volume_ids
        volume_ids = [v.id for v in self.db.query(Volume).filter(
            Volume.novel_id == self.novel_id
        ).all()]

        if not volume_ids:
            return {
                "current_chapter": current_chapter_number,
                "previous_chapters": [],
                "open_plot_threads": [],
                "character_states_summary": {}
            }

        # 获取前 N 章的摘要
        previous_chapters = self.db.query(Chapter).filter(
            and_(
                Chapter.volume_id.in_(volume_ids),
                Chapter.order < current_chapter_number,
                Chapter.order >= current_chapter_number - window_size
            )
        ).order_by(Chapter.order.desc()).all()

        # 获取未回收的伏笔
        open_threads = await self.get_open_plot_threads()

        # 获取相关角色状态
        character_states = await self.get_character_states()

        # 构建工作记忆上下文
        context = {
            "current_chapter": current_chapter_number,
            "previous_chapters": [{
                "chapter_number": ch.order,
                "title": ch.title,
                "summary": ch.summary,
                "word_count": ch.word_count
            } for ch in reversed(previous_chapters)],
            "open_plot_threads": [{
                "id": t.id,
                "title": t.title,
                "status": t.status,
                "importance": t.importance,
                "created_chapter": t.created_chapter_number
            } for t in open_threads],
            "character_states_summary": self._summarize_character_states(character_states)
        }

        return context

    def _summarize_character_states(
        self,
        states: List[CharacterState]
    ) -> Dict[str, Dict[str, str]]:
        """汇总角色状态"""
        summary = {}

        for state in states:
            if state.character_id not in summary:
                summary[state.character_id] = {}

            summary[state.character_id][state.state_key] = state.state_value

        return summary

    async def create_postmortem(
        self,
        chapter_id: str,
        chapter_number: int,
        canon_diff: Optional[List] = None,
        foreshadow_updates: Optional[List] = None,
        techniques_mined: Optional[List] = None,
        materials_mined: Optional[List] = None,
        qa_score: Optional[Dict] = None
    ) -> ChapterPostmortem:
        """创建章节复盘记录"""
        postmortem = ChapterPostmortem(
            novel_id=self.novel_id,
            chapter_id=chapter_id,
            chapter_number=chapter_number,
            canon_diff=canon_diff or [],
            foreshadow_updates=foreshadow_updates or [],
            techniques_mined=techniques_mined or [],
            materials_mined=materials_mined or [],
            qa_score=qa_score
        )

        self.db.add(postmortem)
        self.db.commit()
        self.db.refresh(postmortem)

        return postmortem


# =========================================================================
# Canonizer 服务 - 处理设定写回
# =========================================================================

class Canonizer:
    """
    Canonizer - 将新增设定/人设变化/时间线变化写回权威 Canon
    """

    def __init__(self, memory_hub: MemoryHub):
        self.memory = memory_hub

    async def process_chapter_changes(
        self,
        chapter_id: str,
        chapter_number: int,
        changes: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        处理章节完成后产生的变更

        Args:
            chapter_id: 章节ID
            chapter_number: 章节号
            changes: 变更数据

        Returns:
            处理结果摘要
        """
        result = {
            "canon_updates": [],
            "plot_thread_updates": [],
            "character_state_updates": [],
            "timeline_events": []
        }

        # 处理角色状态变化
        if "character_changes" in changes:
            for cc in changes["character_changes"]:
                state = await self.memory.update_character_state(
                    character_id=cc["character_id"],
                    state_type=cc.get("state_type", "general"),
                    state_key=cc["state_key"],
                    state_value=cc["state_value"],
                    chapter_number=chapter_number,
                    reason=cc.get("reason"),
                    chapter_id=chapter_id
                )
                result["character_state_updates"].append(state.id)

        # 处理伏笔变更
        if "plot_threads" in changes:
            for pt in changes["plot_threads"]:
                if pt.get("action") == "create":
                    thread = await self.memory.create_plot_thread(
                        title=pt["title"],
                        description=pt.get("description", ""),
                        setup_text=pt.get("setup_text"),
                        importance=pt.get("importance", "medium"),
                        chapter_number=chapter_number,
                        chapter_id=chapter_id
                    )
                    result["plot_thread_updates"].append({
                        "action": "create",
                        "thread_id": thread.id
                    })
                elif pt.get("action") == "update":
                    thread = await self.memory.update_plot_thread_status(
                        thread_id=pt["thread_id"],
                        new_status=PlotThreadStatus(pt["status"]),
                        chapter_number=chapter_number,
                        note=pt.get("note")
                    )
                    result["plot_thread_updates"].append({
                        "action": "update",
                        "thread_id": thread.id
                    })

        # 处理时间线事件
        if "timeline_events" in changes:
            for te in changes["timeline_events"]:
                event = await self.memory.add_timeline_event(
                    event_name=te["event_name"],
                    event_type=te.get("event_type", "plot"),
                    description=te.get("description", ""),
                    chapter_number=chapter_number,
                    in_story_time=te.get("in_story_time"),
                    participants=te.get("participants"),
                    chapter_id=chapter_id
                )
                result["timeline_events"].append(event.id)

        # 创建 Canon 快照（如果有重要变更）
        if changes.get("requires_canon_snapshot", False):
            snapshot = await self.memory.create_canon_snapshot(
                chapter_id=chapter_id,
                change_summary=changes.get("change_summary")
            )
            result["canon_updates"].append({
                "snapshot_id": snapshot.id,
                "version": snapshot.version
            })

        return result