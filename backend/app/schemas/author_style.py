from pydantic import BaseModel
from typing import List, Optional, Any, Dict
from datetime import datetime
from app.models.author_style import AnalysisStatus

class AuthorStyleBase(BaseModel):
    name: str
    author_name: str
    description: Optional[str] = None
    sample_texts: List[str]
    test_samples: Optional[List[str]] = []

class AuthorStyleCreate(AuthorStyleBase):
    pass

class AuthorStyleUpdate(BaseModel):
    name: Optional[str] = None
    author_name: Optional[str] = None
    description: Optional[str] = None
    sample_texts: Optional[List[str]] = None
    test_samples: Optional[List[str]] = None

class AuthorStyleResponse(AuthorStyleBase):
    id: str
    status: str
    style_features: Optional[Dict[str, Any]] = None
    generated_prompt: Optional[str] = None
    validation_text: Optional[str] = None
    best_score: Optional[float] = None
    iteration_count: Optional[int] = 0
    optimization_log: Optional[List[Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
