"""
Cool Point Models - 爽点节奏体系模型

实现书级/卷级/章级/场景级四级爽点体系
"""

from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Boolean, Float
from sqlalchemy.sql import func
from ..core.database import Base
import uuid
from typing import List, Optional, Dict
from enum import Enum

def generate_uuid():
    return str(uuid.uuid4())


class CoolPointType(str, Enum):
    """爽点类型"""
    SLAP_FACE = "打脸"           # 打脸：主角被轻视后反击
    COUNTERATTACK = "逆袭"       # 逆袭：弱势翻盘
    SHOW_OFF = "装逼"           # 装逼：展示实力震撼全场
    LEVEL_UP = "升级"           # 升级：实力提升
    REVERSAL = "反转"           # 反转：剧情意外转折
    REVENGE = "复仇"           # 复仇：报一箭之仇
    REWARD = "奖励"             # 奖励：获得宝物/认可
    ROMANCE = "感情"            # 感情：恋爱进展
    MYSTERY = "解谜"            # 解谜：揭开悬念
    EPIC = "史诗"              # 史诗：宏大场面

    @classmethod
    def all(cls):
        return [
            cls.SLAP_FACE, cls.COUNTERATTACK, cls.SHOW_OFF,
            cls.LEVEL_UP, cls.REVERSAL, cls.REVENGE,
            cls.REWARD, cls.ROMANCE, cls.MYSTERY, cls.EPIC
        ]


class CoolPointIntensity(str, Enum):
    """爽点强度"""
    MILD = "微爽"      # 1-3分
    MODERATE = "小爽"   # 4-6分
    STRONG = "中爽"     # 7-8分
    EXPLOSIVE = "大爽"  # 9-10分

    @classmethod
    def from_score(cls, score: int) -> "CoolPointIntensity":
        if score <= 3:
            return cls.MILD
        elif score <= 6:
            return cls.MODERATE
        elif score <= 8:
            return cls.STRONG
        else:
            return cls.EXPLOSIVE


class CoolPointRhythm(str, Enum):
    """爽点节奏模式"""
    UPGRADE_FLOW = "升级流"     # 不断升级打怪
    REVENGE_FLOW = "复仇流"     # 复仇为主线
    SLAP_FACE_FLOW = "打脸流"   # 反复打脸
    HAREM_FLOW = "后宫流"       # 多角恋爱
    MYSTERY_FLOW = "悬疑流"     # 解谜为主线
    BUSINESS_FLOW = "商战流"    # 商业竞争

    @classmethod
    def all(cls):
        return [
            cls.UPGRADE_FLOW, cls.REVENGE_FLOW, cls.SLAP_FACE_FLOW,
            cls.HAREM_FLOW, cls.MYSTERY_FLOW, cls.BUSINESS_FLOW
        ]


class CoolPointTemplate(Base):
    """
    爽点模板库

    存储各类爽点的有效写法
    """
    __tablename__ = "cool_point_templates"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)

    # 爽点类型
    point_type = Column(String(20), nullable=False)

    # 名称
    name = Column(String(100), nullable=False)

    # 描述
    description = Column(Text, nullable=True)

    # 典型结构
    structure = Column(JSON, nullable=True)
    # ["铺垫压抑", "转折触发", "爽点爆发", "余韵收尾"]

    # 关键要素
    key_elements = Column(JSON, nullable=True)
    # ["期待值管理", "压抑程度", "爆发力度", "情绪释放"]

    # 示例
    example = Column(Text, nullable=True)

    # 适用场景
    applicable_scenarios = Column(JSON, nullable=True)

    # 效果评分
    effectiveness_score = Column(Integer, default=5)

    # 使用次数
    usage_count = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class NovelCoolPointPlan(Base):
    """
    书级爽点规划

    定义整本书的爽点节奏
    """
    __tablename__ = "novel_cool_point_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)

    # 爽点节奏模式
    rhythm_mode = Column(String(20), default=CoolPointRhythm.UPGRADE_FLOW)

    # 总体规划
    overall_plan = Column(JSON, nullable=True)
    # {
    #   "main_cool_points": [
    #     {"chapter_range": "1-10", "type": "打脸", "intensity": 8},
    #     {"chapter_range": "11-20", "type": "升级", "intensity": 9}
    #   ],
    #   "total_cool_points": 10,
    #   "avg_interval": 10  # 平均爽点间隔章节数
    # }

    # 爽点密度设置
    cool_point_density = Column(Float, default=0.3)  # 每章平均爽点数

    # 高潮章节规划
    climax_chapters = Column(JSON, nullable=True)
    # [{"chapter": 10, "intensity": 10, "description": "第一次大高潮"}]

    # 情绪曲线
    emotion_curve = Column(JSON, nullable=True)
    # [{"chapter": 1, "mood": "平静"}, {"chapter": 2, "mood": "期待"}]

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class VolumeCoolPointPlan(Base):
    """
    卷级爽点规划

    每卷至少一个强高潮
    """
    __tablename__ = "volume_cool_point_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    volume_number = Column(Integer, default=1)

    # 卷级高潮
    volume_climax = Column(JSON, nullable=True)
    # {
    #   "chapter": 25,
    #   "type": "打脸",
    #   "intensity": 9,
    #   "description": "主角身份揭露，全场震惊"
    # }

    # 本章爽点分布
    chapter_distribution = Column(JSON, nullable=True)
    # [{"chapter": 1, "type": "小爽", "intensity": 4}]

    # 情绪曲线
    emotion_curve = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class ChapterCoolPointPlan(Base):
    """
    章级爽点规划

    章级爽点曲线：压→抬→爆→收
    """
    __tablename__ = "chapter_cool_point_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    chapter_number = Column(Integer, default=1)

    # 章节爽点曲线
    curve_pattern = Column(String(20), default="压抬爆收")
    # "压抬爆收", "平爆收", "压爆", "连爆"

    # 爽点分布
    cool_points = Column(JSON, nullable=True)
    # [
    #   {
    #     "beat_number": 3,
    #     "type": "打脸",
    #     "intensity": 8,
    #     "description": "主角实力揭露"
    #   }
    # ]

    # 情绪曲线
    emotion_curve = Column(JSON, nullable=True)
    # [{"beat": 1, "mood": "压抑"}, {"beat": 3, "mood": "爽快"}]

    # 总爽点评分
    total_score = Column(Float, default=0)

    # 是否符合节奏要求
    rhythm_check = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class SceneCoolPoint(Base):
    """
    场景级爽点

    具体场景的爽点标注
    """
    __tablename__ = "scene_cool_points"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    chapter_number = Column(Integer, default=1)

    # 所属 Beat
    beat_number = Column(Integer, default=1)

    # 爽点类型
    point_type = Column(String(20), nullable=False)

    # 爽点强度 (1-10)
    intensity = Column(Integer, default=5)

    # 描述
    description = Column(Text, nullable=True)

    # 关键要素
    key_elements = Column(JSON, nullable=True)
    # ["期待值管理", "压抑程度", "爆发力度"]

    # 涉及角色
    involved_characters = Column(JSON, nullable=True)

    # 效果评估
    effectiveness_evaluation = Column(JSON, nullable=True)
    # {"score": 8, "feedback": "情绪释放到位"}

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


# 预置爽点模板
DEFAULT_COOL_POINT_TEMPLATES = [
    {
        "point_type": CoolPointType.SLAP_FACE,
        "name": "身份揭露打脸",
        "description": "主角隐藏身份被揭露，之前轻视他的人震惊后悔",
        "structure": ["铺垫压抑", "触发点", "身份揭露", "全场震惊", "爽感释放"],
        "key_elements": ["压抑程度", "反差程度", "震惊程度"],
        "example": "当主角说出自己就是那位神秘大佬时，全场一片死寂...",
        "applicable_scenarios": ["身份类", "隐藏实力类"]
    },
    {
        "point_type": CoolPointType.COUNTERATTACK,
        "name": "弱势翻盘",
        "description": "处于劣势的主角找到破局点，完成惊天逆转",
        "structure": ["绝境铺垫", "转机出现", "抓住机会", "逆转局势"],
        "key_elements": ["绝望程度", "转机合理性", "逆转力度"],
        "example": "就在所有人都以为他要输的时候，他露出了微笑...",
        "applicable_scenarios": ["战斗类", "比赛类", "商战类"]
    },
    {
        "point_type": CoolPointType.SHOW_OFF,
        "name": "实力展示",
        "description": "主角展示实力，震撼全场",
        "structure": ["期待铺垫", "展示准备", "实力爆发", "反应描写"],
        "key_elements": ["期待值", "展示方式", "震撼程度"],
        "example": "他轻轻一挥手，那座山峰便化为齑粉...",
        "applicable_scenarios": ["修仙类", "异能类", "战斗类"]
    },
    {
        "point_type": CoolPointType.LEVEL_UP,
        "name": "突破升级",
        "description": "主角实力突破，获得新能力",
        "structure": ["瓶颈铺垫", "机遇降临", "突破过程", "实力展现"],
        "key_elements": ["瓶颈压力", "机遇合理性", "突破爽感"],
        "example": "轰！一道金光冲天而起，他终于突破了！",
        "applicable_scenarios": ["修仙类", "游戏类", "异能类"]
    },
    {
        "point_type": CoolPointType.REVERSAL,
        "name": "剧情反转",
        "description": "出人意料的剧情转折",
        "structure": ["假象铺垫", "反转铺垫", "真相揭露", "冲击释放"],
        "key_elements": ["假象可信度", "反转合理性", "冲击程度"],
        "example": "原来一直帮助他的神秘人，竟然是...",
        "applicable_scenarios": ["悬疑类", "剧情类"]
    }
]