"""
Outline Models - 三级大纲数据模型

实现 Master Outline → Volume Outline → Beat Sheet 三级大纲体系
"""

from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Boolean, Float
from sqlalchemy.sql import func
from ..core.database import Base
import uuid
from typing import List, Optional, Dict
from enum import Enum

def generate_uuid():
    return str(uuid.uuid4())


class OutlineStatus(str, Enum):
    DRAFT = "draft"           # 草稿
    IN_REVIEW = "in_review"   # 审核中
    APPROVED = "approved"     # 已批准
    IN_PROGRESS = "in_progress"  # 写作中
    COMPLETED = "completed"   # 已完成


class MasterOutline(Base):
    """
    L1 总大纲

    包含：核心梗概、主角弧线、结局方向、卷数与总字数规划
    """
    __tablename__ = "master_outlines"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)

    # 核心梗概
    core_synopsis = Column(Text, nullable=True)

    # 主角弧线
    protagonist_arc = Column(JSON, nullable=True)
    # {
    #   "start_state": "初始状态",
    #   "midpoint_change": "中点转变",
    #   "end_state": "终点状态",
    #   "growth_points": ["成长点1", "成长点2"]
    # }

    # 结局方向
    ending_direction = Column(Text, nullable=True)

    # 卷数规划
    volume_count = Column(Integer, default=1)

    # 总字数规划
    total_word_count = Column(Integer, default=100000)

    # 主要冲突线
    main_conflicts = Column(JSON, nullable=True)
    # [
    #   {"name": "主线冲突", "description": "..."},
    #   {"name": "副线冲突", "description": "..."}
    # ]

    # 关键节点
    key_milestones = Column(JSON, nullable=True)
    # [
    #   {"chapter": 10, "event": "第一次转折"},
    #   {"chapter": 50, "event": "高潮"}
    # ]

    # 状态
    status = Column(String(20), default=OutlineStatus.DRAFT)

    # QA 审查结果
    qa_result = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class VolumeOutline(Base):
    """
    L2 分卷大纲

    包含：每章标题、核心事件、字数、关键节点、卷末高潮
    """
    __tablename__ = "volume_outlines"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    volume_id = Column(String(36), index=True, nullable=True)  # 关联 Volume 表

    # 卷号
    volume_number = Column(Integer, default=1)

    # 卷标题
    title = Column(String(255), nullable=True)

    # 卷核心主题
    theme = Column(Text, nullable=True)

    # 章节规划 (JSON array)
    chapter_plans = Column(JSON, nullable=True)
    # [
    #   {
    #     "chapter_number": 1,
    #     "title": "第一章",
    #     "core_event": "主角出场",
    #     "word_count": 3000,
    #     "key_beats": ["介绍主角", "建立世界观"],
    #     "foreshadow_plant": ["埋下伏笔1"]
    #   }
    # ]

    # 卷末高潮
    volume_climax = Column(Text, nullable=True)

    # 本卷字数预算
    word_budget = Column(Integer, default=30000)

    # 核心冲突进展
    conflict_progress = Column(JSON, nullable=True)

    # 角色弧线进展
    character_arc_progress = Column(JSON, nullable=True)

    # 状态
    status = Column(String(20), default=OutlineStatus.DRAFT)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class ChapterOutline(Base):
    """
    L3 章节细纲 (Beat Sheet)

    包含：每个 Beat 的 Action/Reaction/Conflict/Outcome + Mood/Tone + 字数预算
    """
    __tablename__ = "chapter_outlines"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    chapter_id = Column(String(36), index=True, nullable=True)  # 关联实际章节

    # 章节号
    chapter_number = Column(Integer, default=1)

    # 章节标题
    title = Column(String(255), nullable=True)

    # 章节摘要
    summary = Column(Text, nullable=True)

    # Beat Sheet (JSON array)
    beats = Column(JSON, nullable=True)
    # [
    #   {
    #     "beat_number": 1,
    #     "type": "Action",  # Action/Reaction/Conflict/Outcome
    #     "content": "林逸在出租屋里醒来",
    #     "mood": "平静",     # 情绪基调
    #     "tone": "轻松",     # 叙述语调
    #     "word_budget": 800,
    #     "techniques": ["环境描写", "内心独白"],
    #     "foreshadow_actions": ["暗示即将发生的变故"],
    #     "sensory_details": ["窗外的阳光", "咖啡的香味"]
    #   }
    # ]

    # 字数预算
    word_budget = Column(Integer, default=3000)

    # 本章目标
    chapter_goals = Column(JSON, nullable=True)
    # ["介绍主角", "建立世界观", "引发核心冲突"]

    # 伏笔动作
    foreshadow_actions = Column(JSON, nullable=True)
    # {"plant": ["伏笔1"], "strengthen": ["伏笔2"], "payoff": ["伏笔3"]}

    # 涉及角色
    involved_characters = Column(JSON, nullable=True)

    # 场景设定
    scenes = Column(JSON, nullable=True)
    # [{"location": "出租屋", "time": "清晨", "atmosphere": "安静"}]

    # 状态
    status = Column(String(20), default=OutlineStatus.DRAFT)

    # QA 审查结果
    qa_result = Column(JSON, nullable=True)

    # 可写性评分 (0-10)
    writability_score = Column(Integer, default=5)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


# Beat 类型常量
class BeatType:
    ACTION = "Action"         # 行动
    REACTION = "Reaction"     # 反应
    CONFLICT = "Conflict"     # 冲突
    OUTCOME = "Outcome"       # 结果

    @classmethod
    def all(cls):
        return [cls.ACTION, cls.REACTION, cls.CONFLICT, cls.OUTCOME]


# 情绪基调常量
class Mood:
    CALM = "平静"
    TENSE = "紧张"
    EXCITED = "兴奋"
    SAD = "悲伤"
    ANGRY = "愤怒"
    HOPEFUL = "希望"
    DESPAIR = "绝望"
    ROMANTIC = "浪漫"
    MYSTERIOUS = "神秘"

    @classmethod
    def all(cls):
        return [cls.CALM, cls.TENSE, cls.EXCITED, cls.SAD,
                cls.ANGRY, cls.HOPEFUL, cls.DESPAIR, cls.ROMANTIC, cls.MYSTERIOUS]


# 叙述语调常量
class Tone:
    LIGHT = "轻松"
    SERIOUS = "严肃"
    HUMOROUS = "幽默"
    DRAMATIC = "戏剧性"
    PHILOSOPHICAL = "哲理"
    SUSPENSEFUL = "悬疑"

    @classmethod
    def all(cls):
        return [cls.LIGHT, cls.SERIOUS, cls.HUMOROUS,
                cls.DRAMATIC, cls.PHILOSOPHICAL, cls.SUSPENSEFUL]