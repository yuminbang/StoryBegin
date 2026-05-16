from sqlalchemy import Column, String, Text, Integer, ForeignKey, Enum, DateTime
from sqlalchemy.sql import func
from ..core.database import Base
import uuid
import enum

def generate_uuid():
    return str(uuid.uuid4())

class PlotThreadStatus(str, enum.Enum):
    PENDING = "pending"       # 伏笔已埋下，等待回收
    RESOLVED = "resolved"     # 伏笔已回收
    ABANDONED = "abandoned"   # 废弃的伏笔

class PlotThread(Base):
    __tablename__ = "plot_threads"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    
    title = Column(String(255), nullable=False) # 伏笔简述，如“主角的神秘玉佩”
    description = Column(Text, nullable=True)   # 详细描述：何时埋下，预期作用
    
    status = Column(String(50), default=PlotThreadStatus.PENDING)
    importance = Column(Integer, default=3) # 1-5，5为最重要（主线伏笔）
    
    # 关联章节
    created_chapter_id = Column(String(36), nullable=True) # 埋下伏笔的章节ID
    resolved_chapter_id = Column(String(36), nullable=True) # 回收伏笔的章节ID
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
