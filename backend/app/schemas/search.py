from pydantic import BaseModel
from typing import Optional

class SearchResult(BaseModel):
    type: str  # 'novel', 'chapter', 'character'
    id: str
    title: str
    novel_id: Optional[str] = None
    snippet: Optional[str] = None
    extra_info: Optional[str] = None
