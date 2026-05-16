from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from .chapter import Chapter

class VolumeBase(BaseModel):
    title: str
    order: Optional[int] = 0

class VolumeCreate(VolumeBase):
    novel_id: str

class VolumeUpdate(BaseModel):
    title: Optional[str] = None
    order: Optional[int] = None

class Volume(VolumeBase):
    id: str
    novel_id: str
    created_at: datetime
    updated_at: datetime
    chapters: List[Chapter] = []

    class Config:
        from_attributes = True
