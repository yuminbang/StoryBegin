from pydantic import BaseModel
from typing import Any, Dict, List, Optional
from datetime import datetime

class ChapterBase(BaseModel):
    title: str
    content: Optional[str] = None
    summary: Optional[str] = None
    content_hash: Optional[str] = None
    order: Optional[int] = 0

class ChapterCreate(ChapterBase):
    volume_id: str

class ChapterUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    order: Optional[int] = None

class Chapter(ChapterBase):
    id: str
    volume_id: str
    word_count: int
    status: Optional[str] = "draft"
    pipeline_meta: Optional[Dict[str, Any]] = None
    last_generated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class RecentChapter(BaseModel):
    id: str
    title: str
    novel_title: str
    updated_at: datetime

    class Config:
        from_attributes = True


class ChapterVersion(BaseModel):
    id: str
    chapter_id: str
    novel_id: str
    version_no: int
    title: Optional[str] = None
    content: str
    word_count: int
    meta: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ChapterVersionList(BaseModel):
    chapter_id: str
    items: List[ChapterVersion]
