from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

# Tag Schemas
class TagBase(BaseModel):
    name: str
    color: Optional[str] = "blue"
    type: Optional[str] = "novel"

class TagCreate(TagBase):
    pass

class TagUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    type: Optional[str] = None

class Tag(TagBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True

# System Config Schemas
class SystemConfigBase(BaseModel):
    key: str
    value: str
    description: Optional[str] = None

class SystemConfigUpdate(BaseModel):
    value: str
    description: Optional[str] = None

class SystemConfig(SystemConfigBase):
    updated_at: datetime

    class Config:
        from_attributes = True

# AIModel Schemas
class AIModelBase(BaseModel):
    name: str
    alias: Optional[str] = None # Added alias
    base_url: Optional[str] = None
    temperature: Optional[float] = 0.7
    top_p: Optional[float] = 1.0
    max_tokens: Optional[int] = Field(default=None, ge=1)
    enable_thinking: Optional[bool] = False
    category: Optional[str] = "text" # 'text' or 'image'
    is_active: Optional[bool] = False

class AIModelCreate(AIModelBase):
    api_key: str

class AIModelUpdate(BaseModel):
    name: Optional[str] = None
    alias: Optional[str] = None # Added alias
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    max_tokens: Optional[int] = Field(default=None, ge=1)
    enable_thinking: Optional[bool] = None
    category: Optional[str] = None
    is_active: Optional[bool] = None

class AIModelAssign(BaseModel):
    target_user_id: str

class AIModel(AIModelBase):
    id: str
    created_at: datetime
    updated_at: datetime
    # We don't return api_key for security

    class Config:
        from_attributes = True
