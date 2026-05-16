from sqlalchemy import Column, String, Text, DateTime, JSON, Boolean, Integer
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Technique(Base):
    __tablename__ = "techniques"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    novel_id = Column(String(36), index=True, nullable=True)  # 关联小说（可选，全局技巧为空）
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String(255), nullable=True)
    tags = Column(JSON, default=list)
    is_active = Column(Boolean, default=False)

    # 技巧分类（叙事/对话/描写/节奏控制/视角/悬念/情感/人物/结构）
    category = Column(String(50), nullable=True)

    # 适用场景
    applicable_scenarios = Column(Text, nullable=True)

    # 触发条件
    trigger_conditions = Column(Text, nullable=True)

    # 操作步骤 (JSON array)
    steps = Column(JSON, default=list)

    # 示例
    example = Column(Text, nullable=True)

    # 反例
    counter_example = Column(Text, nullable=True)

    # 常见误区 (JSON array)
    pitfalls = Column(JSON, default=list)

    # 使用次数统计
    usage_count = Column(Integer, default=0)

    # 效果评分 (0-10)
    effectiveness_score = Column(Integer, default=5)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


# 技巧分类常量
class TechniqueCategory:
    NARRATION = "叙事"       # 叙事技巧
    DIALOGUE = "对话"        # 对话技巧
    DESCRIPTION = "描写"     # 描写技巧
    PACING = "节奏控制"      # 节奏控制
    PERSPECTIVE = "视角"     # 视角技巧
    SUSPENSE = "悬念"        # 悬念营造
    EMOTION = "情感"         # 情感表达
    CHARACTER = "人物"       # 人物塑造
    STRUCTURE = "结构"       # 结构技巧

    @classmethod
    def all(cls):
        return [
            cls.NARRATION,
            cls.DIALOGUE,
            cls.DESCRIPTION,
            cls.PACING,
            cls.PERSPECTIVE,
            cls.SUSPENSE,
            cls.EMOTION,
            cls.CHARACTER,
            cls.STRUCTURE
        ]
