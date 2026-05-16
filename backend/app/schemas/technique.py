from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class TechniqueBase(BaseModel):
    title: str
    content: str
    source: Optional[str] = None
    tags: List[str] = []
    is_active: bool = False

class TechniqueCreate(TechniqueBase):
    pass

class TechniqueUpdate(TechniqueBase):
    title: Optional[str] = None
    content: Optional[str] = None
    source: Optional[str] = None
    tags: Optional[List[str]] = None
    is_active: Optional[bool] = None

class Technique(TechniqueBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
