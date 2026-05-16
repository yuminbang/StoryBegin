from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base
import enum

class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    PLANNING = "planning"
    WRITING = "writing"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted" # 等待人工干预

class AgentProfile(Base):
    """
    智能体设定表
    存储不同智能体的人设 (Persona) 和配置
    """
    __tablename__ = "agent_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, index=True) # e.g., "Director", "Outliner"
    role = Column(String(50)) # e.g., "总导演", "大纲专家"
    system_prompt = Column(Text, nullable=False) # 核心 Prompt
    model_config = Column(JSON, nullable=True) # 模型参数 (temperature, model_name)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class WritingTask(Base):
    """
    写作任务表
    记录一次智能体协作任务的状态和进度
    """
    __tablename__ = "writing_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_uuid = Column(String(36), unique=True, index=True) # 用于 API 查询的 UUID
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True) # 关联用户
    novel_id = Column(String(36), ForeignKey("novels.id"), nullable=True)
    chapter_id = Column(String(36), ForeignKey("chapters.id"), nullable=True)
    
    title = Column(String(200), nullable=True) # 任务标题 (通常是第一句话)
    status = Column(String(20), default=TaskStatus.PENDING)
    current_node = Column(String(50), nullable=True) # 当前所在的 LangGraph 节点
    error_message = Column(Text, nullable=True) # 错误信息

    # 存储图的快照状态 (简化版)，完整状态由 LangGraph Checkpointer 管理
    memory_snapshot = Column(JSON, nullable=True) 
    
    thread_id = Column(String(50), nullable=True) # 对应 LangGraph 的 thread_id

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    novel = relationship("Novel", backref="writing_tasks")
    chapter = relationship("Chapter", backref="writing_tasks")
