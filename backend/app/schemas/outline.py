"""
Outline Schemas - 三级大纲数据模型

提供：
- MasterOutline schemas
- VolumeOutline schemas
- ChapterOutline schemas
- QA Review schemas
"""

from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


# =========================================================================
# MasterOutline (L1) Schemas
# =========================================================================

class MasterOutlineBase(BaseModel):
    core_synopsis: Optional[str] = None
    protagonist_arc: Optional[Dict[str, Any]] = None
    ending_direction: Optional[str] = None
    volume_count: int = 1
    total_word_count: int = 0
    main_conflicts: Optional[List[Dict[str, Any]]] = None
    key_milestones: Optional[List[Dict[str, Any]]] = None
    qa_result: Optional[Dict[str, Any]] = None
    master_outline_document: Optional[Dict[str, Any]] = None


class MasterOutlineCreate(MasterOutlineBase):
    pass


class MasterOutlineUpdate(MasterOutlineBase):
    pass


class MasterOutlineResponse(MasterOutlineBase):
    id: str
    novel_id: str
    status: str = "draft"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =========================================================================
# VolumeOutline (L2) Schemas
# =========================================================================

class VolumeOutlineBase(BaseModel):
    volume_number: int = 1
    title: Optional[str] = None
    theme: Optional[str] = None
    chapter_plans: Optional[List[Dict[str, Any]]] = None
    volume_climax: Optional[str] = None
    word_budget: int = 30000
    conflict_progress: Optional[Dict[str, Any]] = None
    character_arc_progress: Optional[Dict[str, Any]] = None
    volume_outline_document: Optional[Dict[str, Any]] = None


class VolumeOutlineCreate(VolumeOutlineBase):
    pass


class VolumeOutlineUpdate(VolumeOutlineBase):
    pass


class VolumeOutlineResponse(VolumeOutlineBase):
    id: str
    novel_id: str
    status: str = "draft"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =========================================================================
# ChapterOutline (L3) Schemas
# =========================================================================

class BeatItem(BaseModel):
    beat_number: int
    type: str  # Action, Reaction, Conflict, Outcome
    content: str
    mood: str = "平静"
    tone: str = "轻松"
    word_budget: int = 500


class ChapterOutlineBase(BaseModel):
    chapter_number: int = 1
    title: Optional[str] = None
    summary: Optional[str] = None
    beats: Optional[List[Dict[str, Any]]] = None
    word_budget: int = 3000
    chapter_goals: Optional[List[str]] = None
    foreshadow_actions: Optional[Dict[str, Any]] = None
    involved_characters: Optional[List[Any]] = None
    scenes: Optional[List[Dict[str, Any]]] = None


class ChapterOutlineCreate(ChapterOutlineBase):
    pass


class ChapterOutlineUpdate(ChapterOutlineBase):
    pass


class ChapterOutlineResponse(ChapterOutlineBase):
    id: str
    novel_id: str
    status: str = "draft"
    writability_score: float = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =========================================================================
# QA Review Schemas
# =========================================================================

class QAReviewRequest(BaseModel):
    chapter_number: int


class QAReviewResponse(BaseModel):
    writability_score: float
    issues: List[str]
    suggestions: List[str]
    details: Optional[Dict[str, Any]] = None


# =========================================================================
# Writing Context Schemas
# =========================================================================

class WritingContextResponse(BaseModel):
    chapter_number: int
    title: Optional[str] = None
    summary: Optional[str] = None
    beats: Optional[List[Dict[str, Any]]] = None
    chapter_goals: Optional[List[str]] = None
    foreshadow_actions: Optional[Dict[str, Any]] = None
    word_budget: int = 3000
    master_context: Optional[Dict[str, Any]] = None


class OutlineGenerateRequest(BaseModel):
    additional_context: Optional[str] = None
