from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class MaterialBase(BaseModel):
    content: str
    source: Optional[str] = None
    tags: Optional[List[str]] = []

class MaterialCreate(MaterialBase):
    pass

class MaterialUpdate(BaseModel):
    content: Optional[str] = None
    source: Optional[str] = None
    tags: Optional[List[str]] = None

class Material(MaterialBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
