
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

class NovelBase(BaseModel):
    title: str
    synopsis: Optional[str] = None
    expected_word_count: Optional[int] = None
    genres: List[str] = []
    cover_image: Optional[str] = None
    outline: Optional[Any] = None

class NovelCreate(NovelBase):
    pass

class NovelUpdate(BaseModel):
    title: Optional[str] = None
    synopsis: Optional[str] = None
    expected_word_count: Optional[int] = None
    status: Optional[str] = None
    genres: Optional[List[str]] = None
    cover_image: Optional[str] = None
    outline: Optional[Any] = None

class Novel(NovelBase):
    id: str
    created_at: datetime
    updated_at: datetime
    status: str = "连载中"
    current_words: int = 0
    current_chapters: int = 0
    
    class Config:
        from_attributes = True
