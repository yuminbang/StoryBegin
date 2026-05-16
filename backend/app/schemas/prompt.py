from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class PromptTemplateBase(BaseModel):
    name: str
    zh_content: Optional[str] = ""
    en_content: Optional[str] = ""
    active_language: Optional[str] = "zh"
    description: Optional[str] = None
    tags: Optional[List[str]] = []

class PromptTemplateCreate(PromptTemplateBase):
    pass

class PromptTemplateUpdate(BaseModel):
    name: Optional[str] = None
    zh_content: Optional[str] = None
    en_content: Optional[str] = None
    active_language: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None

class PromptTemplateResponse(PromptTemplateBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
