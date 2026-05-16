from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

# --- Enums ---
class TaskAction(str, Enum):
    APPROVE = "approve"
    REVISE = "revise"
    ABORT = "abort"

class WorkflowStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    WRITING = "writing"
    REVIEWING = "reviewing"
    WAITING_FOR_INPUT = "interrupted"
    COMPLETED = "completed"
    FAILED = "failed"

# --- Request Models ---
class TaskCreateRequest(BaseModel):
    novel_id: Optional[str] = None
    chapter_id: Optional[str] = None
    user_prompt: str  # 用户的初始灵感或指令
    llm_config: Optional[Dict[str, Any]] = None # 可选：覆盖模型配置

class HumanInputRequest(BaseModel):
    action: TaskAction
    feedback: Optional[str] = None # 如果是 REVISE，必填

# --- Response Models ---
class TaskStatusResponse(BaseModel):
    task_id: str
    status: WorkflowStatus
    current_node: Optional[str] = None
    
    # 核心产出物
    outline: Optional[str] = None
    chapter_content: Optional[str] = None
    latest_message: Optional[str] = None
    messages: List[Dict[str, Any]] = []
    
    # 交互信息
    waiting_for_input: bool = False
    
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# --- Agent State (For internal use, but useful to have in schemas) ---
# Note: LangGraph State is usually a TypedDict, but Pydantic is fine for API response
class AgentStateSnapshot(BaseModel):
    messages: List[Dict[str, Any]]
    outline: Optional[str] = None
    chapter_content: Optional[str] = None
    critique: Optional[str] = None
    revision_count: int = 0
    next_action: Optional[str] = None
