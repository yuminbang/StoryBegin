from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Boolean
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Material(Base):
    __tablename__ = "materials"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    novel_id = Column(String(36), index=True, nullable=True)  # 关联小说（可选，全局素材为空）

    title = Column(String(255), nullable=True)  # 素材标题
    content = Column(Text, nullable=False)
    source = Column(String(255), nullable=True)
    tags = Column(JSON, default=list)  # List of tag names/strings

    # 素材分类（描写/对话/情感/比喻/爽点/金句/设定/情节模板）
    category = Column(String(50), nullable=True)

    # 使用次数
    usage_count = Column(Integer, default=0)

    # 使用上限（防止同一素材过度使用）
    max_usage_limit = Column(Integer, default=3)

    # 是否启用
    is_active = Column(Boolean, default=True)

    # 评分（0-10）
    quality_score = Column(Integer, default=5)

    # 关联的场景/章节（用于追踪）
    used_in_chapters = Column(JSON, default=list)  # [{"chapter_id": "xxx", "chapter_number": 1}]

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


# 素材分类常量
class MaterialCategory:
    DESCRIPTION = "描写"      # 环境描写、外貌描写等
    DIALOGUE = "对话"        # 经典对话、对白模板
    EMOTION = "情感"         # 情感表达、心理描写
    METAPHOR = "比喻"        # 比喻句、意象
    COOL_POINT = "爽点"      # 爽点写法、高潮片段
    GOLDEN_LINE = "金句"     # 金句、名句
    SETTING = "设定"         # 世界观素材、背景设定
    PLOT_TEMPLATE = "情节模板"  # 情节模板、故事框架

    @classmethod
    def all(cls):
        return [
            cls.DESCRIPTION,
            cls.DIALOGUE,
            cls.EMOTION,
            cls.METAPHOR,
            cls.COOL_POINT,
            cls.GOLDEN_LINE,
            cls.SETTING,
            cls.PLOT_TEMPLATE
        ]
