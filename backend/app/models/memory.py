"""
Memory Models for Three-Layer Memory Architecture

L1 Canon - 权威静态记忆：世界观条目、角色卡、大纲、力量体系、重要道具规则
L2 Plot State - 动态剧情记忆：角色状态、关系变化、主线/支线进度、反派动向、时间线
L3 Working Memory - 工作记忆：本章场景状态机、上一章结尾、本章目标与约束、前3-5章全文滑动窗口
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum

from sqlalchemy import Column, String, Text, Integer, ForeignKey, DateTime, JSON, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class CanonSnapshot(Base):
    """
    L1 Canon 设定快照

    存储小说的权威设定版本历史，支持设定变更追溯
    """
    __tablename__ = "canon_snapshots"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False, index=True)

    # 版本号
    version = Column(Integer, nullable=False, default=1)

    # 快照数据 (JSON)
    # 包含: 世界观、角色卡、大纲、力量体系、重要道具等
    snapshot = Column(JSON, nullable=False, default=dict)

    # 与上一版本的差异
    # 格式: [{"type": "add/update/delete", "path": "characters.0.name", "old": "xx", "new": "yy"}]
    diff_from_prev = Column(JSON, nullable=True, default=list)

    # 变更描述
    change_summary = Column(Text, nullable=True)

    # 触发变更的章节ID
    triggered_by_chapter = Column(String(36), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    novel = relationship("Novel", backref="canon_snapshots")


class PlotThreadStatus(str, Enum):
    """伏笔状态（扩展版）"""
    OPEN = "open"              # 已埋下，等待回收
    STRENGTHEN = "strengthen"  # 已强化/再次提及
    PAYOFF = "payoff"          # 正在回收
    CLOSED = "closed"          # 已完成回收
    RETCON = "retcon"          # 已修正/废弃


class PlotThreadV2(Base):
    """
    L2 Plot State - 伏笔台账（扩展版）

    管理伏笔全生命周期
    """
    __tablename__ = "plot_threads_v2"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False, index=True)

    # 基本信息
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    setup_text = Column(Text, nullable=True)  # 埋设时的文本片段引用

    # 状态流转
    status = Column(String(50), default=PlotThreadStatus.OPEN.value)
    importance = Column(String(20), default="medium")  # high/medium/low

    # 回收规划
    intent = Column(Text, nullable=True)  # 预期回收方式（反转/揭示/误导/伏笔升级）
    expected_resolution_range = Column(String(100), nullable=True)  # 如 "10章内" 或 "本卷末"
    deadline_chapter = Column(Integer, nullable=True)  # 最晚回收章节号

    # 关联信息
    related_characters = Column(JSON, default=list)  # 依赖的人物/道具/地点
    dependencies = Column(JSON, default=list)  # 依赖的其他伏笔ID

    # 回收计划
    payoff_plan = Column(JSON, default=list)  # 强化节点列表

    # 章节关联
    created_chapter_id = Column(String(36), nullable=True)
    created_chapter_number = Column(Integer, nullable=True)

    # 状态历史
    # [{"status": "open", "chapter": 5, "note": "首次埋设"}, ...]
    status_history = Column(JSON, default=list)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Relationships
    novel = relationship("Novel", backref="plot_threads_v2")


class CharacterState(Base):
    """
    L2 Plot State - 角色动态状态

    跟踪角色在剧情中的当前状态变化
    """
    __tablename__ = "character_states"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False, index=True)
    character_id = Column(String(36), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False)

    # 状态类型
    state_type = Column(String(50), nullable=False)  # injury/location/relationship/resource/stance

    # 状态值
    state_key = Column(String(100), nullable=False)  # 如 "health", "location", "money"
    state_value = Column(Text, nullable=False)  # 当前值

    # 变更原因
    changed_by_chapter = Column(String(36), nullable=True)
    changed_reason = Column(Text, nullable=True)  # 为什么改变

    # 时间线
    chapter_number = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    novel = relationship("Novel", backref="character_states")
    character = relationship("Character", backref="states")


class ChapterPostmortem(Base):
    """
    章节复盘日志

    每章完成后记录变更和学习沉淀
    """
    __tablename__ = "chapter_postmortems"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id = Column(String(36), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False)
    chapter_number = Column(Integer, nullable=False)

    # Canon 变更
    canon_diff = Column(JSON, default=list)  # 本章节导致的设定变更

    # 伏笔更新
    # [{"thread_id": "xx", "action": "created/strengthened/payoff", "note": "描述"}]
    foreshadow_updates = Column(JSON, default=list)

    # 技巧沉淀
    # [{"name": "技巧名", "category": "叙事", "scene": "场景描述", "effectiveness": 4}]
    techniques_mined = Column(JSON, default=list)

    # 素材沉淀
    # [{"type": "金句", "content": "xxx", "tags": ["励志"]}]
    materials_mined = Column(JSON, default=list)

    # QA 评分
    qa_score = Column(JSON, nullable=True)  # {"word_count": 100, "consistency": 4.5, "total": 4.2}

    # 问题记录
    issues_found = Column(JSON, default=list)  # 发现的问题

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    novel = relationship("Novel", backref="postmortems")
    chapter = relationship("Chapter", backref="postmortem")


class TimelineEvent(Base):
    """
    L2 Plot State - 时间线事件

    记录小说世界中的关键事件
    """
    __tablename__ = "timeline_events"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False, index=True)

    # 事件信息
    event_name = Column(String(255), nullable=False)
    event_type = Column(String(50), nullable=True)  # plot/character/world/custom
    description = Column(Text, nullable=True)

    # 时间定位
    in_story_time = Column(String(100), nullable=True)  # 故事内时间 "第100年春天"
    chapter_number = Column(Integer, nullable=True)  # 章节号
    chapter_id = Column(String(36), nullable=True)

    # 参与者
    participants = Column(JSON, default=list)  # 参与的角色ID列表

    # 影响
    consequences = Column(Text, nullable=True)  # 后果描述

    # 重要性
    importance = Column(String(20), default="medium")  # high/medium/low

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    novel = relationship("Novel", backref="timeline_events")