"""
Outline API Routes - 三级大纲体系 API

提供：
- 总大纲 (L1) CRUD
- 分卷大纲 (L2) CRUD
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.services.outline_service import OutlineService
from app.schemas.outline import (
    MasterOutlineCreate, MasterOutlineResponse, MasterOutlineUpdate,
    VolumeOutlineCreate, VolumeOutlineResponse, VolumeOutlineUpdate,
    ChapterOutlineCreate, ChapterOutlineResponse, ChapterOutlineUpdate,
    QAReviewResponse, WritingContextResponse, OutlineGenerateRequest
)
from pydantic import BaseModel

router = APIRouter(prefix="/outlines", tags=["outlines"])

def _serialize_master_outline(outline: Any) -> Optional[Dict[str, Any]]:
    if not outline:
        return None
    qa_result = outline.qa_result if isinstance(outline.qa_result, dict) else {}
    return {
        "id": outline.id,
        "novel_id": outline.novel_id,
        "core_synopsis": outline.core_synopsis,
        "protagonist_arc": outline.protagonist_arc,
        "ending_direction": outline.ending_direction,
        "volume_count": outline.volume_count,
        "total_word_count": outline.total_word_count,
        "main_conflicts": outline.main_conflicts,
        "key_milestones": outline.key_milestones,
        "qa_result": qa_result or None,
        "master_outline_document": qa_result.get("master_outline_document") if isinstance(qa_result, dict) else None,
        "status": outline.status,
        "created_at": outline.created_at,
        "updated_at": outline.updated_at,
    }


def _serialize_volume_outline(outline: Any) -> Optional[Dict[str, Any]]:
    if not outline:
        return None
    progress = outline.conflict_progress if isinstance(outline.conflict_progress, dict) else {}
    return {
        "id": outline.id,
        "novel_id": outline.novel_id,
        "volume_number": outline.volume_number,
        "title": outline.title,
        "theme": outline.theme,
        "chapter_plans": outline.chapter_plans,
        "volume_climax": outline.volume_climax,
        "word_budget": outline.word_budget,
        "conflict_progress": progress or None,
        "character_arc_progress": outline.character_arc_progress if isinstance(outline.character_arc_progress, dict) else None,
        "volume_outline_document": progress.get("volume_outline_document") if isinstance(progress, dict) else None,
        "status": outline.status,
        "created_at": outline.created_at,
        "updated_at": outline.updated_at,
    }


def _serialize_chapter_outline(outline: Any) -> Optional[Dict[str, Any]]:
    if not outline:
        return None
    beats_raw = outline.beats if isinstance(outline.beats, list) else []
    beats = [item for item in beats_raw if isinstance(item, dict)]

    scenes_raw = outline.scenes if isinstance(outline.scenes, list) else []
    scenes: List[Dict[str, Any]] = []
    for item in scenes_raw:
        if isinstance(item, dict):
            scenes.append(item)
        elif isinstance(item, str) and item.strip():
            scenes.append({"name": item.strip()})

    return {
        "id": outline.id,
        "novel_id": outline.novel_id,
        "chapter_number": outline.chapter_number,
        "title": outline.title,
        "summary": outline.summary,
        "beats": beats,
        "word_budget": outline.word_budget,
        "chapter_goals": outline.chapter_goals,
        "foreshadow_actions": outline.foreshadow_actions,
        "involved_characters": outline.involved_characters,
        "scenes": scenes,
        "status": outline.status,
        "writability_score": outline.writability_score or 0,
        "created_at": outline.created_at,
        "updated_at": outline.updated_at,
    }


class BatchDeleteChapterRequest(BaseModel):
    chapter_numbers: List[int]


# =========================================================================
# 总大纲 (L1) API
# =========================================================================

@router.post("/master/{novel_id}", response_model=MasterOutlineResponse)
async def create_master_outline(
    novel_id: str,
    data: MasterOutlineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建总大纲"""
    service = OutlineService(db, novel_id)
    created = await service.create_master_outline(**data.dict())
    return _serialize_master_outline(created)


@router.get("/master/{novel_id}", response_model=Optional[MasterOutlineResponse])
async def get_master_outline(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取总大纲"""
    service = OutlineService(db, novel_id)
    outline = await service.get_master_outline()
    return _serialize_master_outline(outline)


@router.put("/master/{novel_id}", response_model=MasterOutlineResponse)
async def update_master_outline(
    novel_id: str,
    data: MasterOutlineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """更新总大纲"""
    service = OutlineService(db, novel_id)
    outline = await service.update_master_outline(**data.dict(exclude_unset=True))
    if not outline:
        raise HTTPException(status_code=404, detail="Master outline not found")
    return _serialize_master_outline(outline)


@router.delete("/master/{novel_id}", response_model=Dict[str, Any])
async def delete_master_outline(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除总大纲"""
    service = OutlineService(db, novel_id)
    result = await service.delete_master_outline()
    if not result.get("deleted"):
        raise HTTPException(status_code=404, detail="Master outline not found")
    return {
        "ok": True,
        "deleted_volume_count": int(result.get("deleted_volume_count", 0)),
        "deleted_chapter_count": int(result.get("deleted_chapter_count", 0)),
    }


@router.post("/master/{novel_id}/generate", response_model=MasterOutlineResponse)
async def generate_master_outline(
    novel_id: str,
    data: Optional[OutlineGenerateRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """AI 生成总大纲"""
    service = OutlineService(db, novel_id)
    generated = await service.generate_master_outline(
        db,
        str(current_user.id),
        additional_context=(data.additional_context if data else None),
    )
    return _serialize_master_outline(generated)


# =========================================================================
# 分卷大纲 (L2) API
# =========================================================================

@router.post("/volume/{novel_id}", response_model=VolumeOutlineResponse)
async def create_volume_outline(
    novel_id: str,
    data: VolumeOutlineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建分卷大纲"""
    service = OutlineService(db, novel_id)
    created = await service.create_volume_outline(**data.dict())
    return _serialize_volume_outline(created)


@router.get("/volume/{novel_id}", response_model=List[VolumeOutlineResponse])
async def get_volume_outlines(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取所有分卷大纲"""
    service = OutlineService(db, novel_id)
    outlines = await service.get_volume_outlines()
    return [_serialize_volume_outline(item) for item in outlines]


@router.get("/volume/{novel_id}/{volume_number}", response_model=Optional[VolumeOutlineResponse])
async def get_volume_outline(
    novel_id: str,
    volume_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取指定卷大纲"""
    service = OutlineService(db, novel_id)
    outline = await service.get_volume_outline(volume_number)
    return _serialize_volume_outline(outline)


@router.put("/volume/{novel_id}/{volume_number}", response_model=VolumeOutlineResponse)
async def update_volume_outline(
    novel_id: str,
    volume_number: int,
    data: VolumeOutlineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """更新指定卷大纲"""
    service = OutlineService(db, novel_id)
    payload = data.dict(exclude_unset=True)
    outline = await service.update_volume_outline(volume_number, **payload)
    if not outline:
        raise HTTPException(status_code=404, detail="Volume outline not found")
    return _serialize_volume_outline(outline)


@router.delete("/volume/{novel_id}/{volume_number}", response_model=Dict[str, Any])
async def delete_volume_outline(
    novel_id: str,
    volume_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除指定卷大纲"""
    service = OutlineService(db, novel_id)
    result = await service.delete_volume_outline(volume_number)
    if not result.get("deleted"):
        raise HTTPException(status_code=404, detail="Volume outline not found")
    return {"ok": True, "deleted_chapter_count": result.get("deleted_chapter_count", 0)}


@router.post("/volume/{novel_id}/generate", response_model=List[VolumeOutlineResponse])
async def generate_volume_outlines(
    novel_id: str,
    data: Optional[OutlineGenerateRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """AI 生成分卷大纲"""
    service = OutlineService(db, novel_id)
    generated = await service.generate_volume_outlines(
        db,
        str(current_user.id),
        additional_context=(data.additional_context if data else None),
    )
    return [_serialize_volume_outline(item) for item in generated]


# =========================================================================
# 章节细纲 (L3) API
# =========================================================================

@router.post("/chapter/{novel_id}", response_model=ChapterOutlineResponse)
async def create_chapter_outline(
    novel_id: str,
    data: ChapterOutlineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建章节细纲"""
    service = OutlineService(db, novel_id)
    created = await service.create_chapter_outline(**data.dict())
    return _serialize_chapter_outline(created)


@router.get("/chapter/{novel_id}", response_model=List[ChapterOutlineResponse])
async def get_chapter_outlines(
    novel_id: str,
    volume_number: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取章节细纲列表，可按分卷过滤"""
    service = OutlineService(db, novel_id)
    outlines = await service.get_chapter_outlines(volume_number=volume_number)
    return [_serialize_chapter_outline(item) for item in outlines]


@router.get("/chapter/{novel_id}/{chapter_number}", response_model=Optional[ChapterOutlineResponse])
async def get_chapter_outline(
    novel_id: str,
    chapter_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取指定章节细纲"""
    service = OutlineService(db, novel_id)
    outline = await service.get_chapter_outline(chapter_number)
    return _serialize_chapter_outline(outline)


@router.put("/chapter/{novel_id}/{chapter_number}", response_model=ChapterOutlineResponse)
async def update_chapter_outline(
    novel_id: str,
    chapter_number: int,
    data: ChapterOutlineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新指定章节细纲"""
    service = OutlineService(db, novel_id)
    outline = await service.update_chapter_outline(chapter_number, **data.dict(exclude_unset=True))
    if not outline:
        raise HTTPException(status_code=404, detail="Chapter outline not found")
    return _serialize_chapter_outline(outline)


@router.delete("/chapter/batch/{novel_id}", response_model=Dict[str, Any])
async def delete_chapter_outlines_batch(
    novel_id: str,
    data: BatchDeleteChapterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量删除章节细纲"""
    service = OutlineService(db, novel_id)
    chapter_numbers = sorted({int(item) for item in data.chapter_numbers if int(item) > 0})
    count = await service.delete_chapter_outlines_batch(chapter_numbers)
    return {"ok": True, "deleted_count": count}


@router.delete("/chapter/{novel_id}/{chapter_number}", response_model=Dict[str, Any])
async def delete_chapter_outline(
    novel_id: str,
    chapter_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除指定章节细纲"""
    service = OutlineService(db, novel_id)
    deleted = await service.delete_chapter_outline(chapter_number)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chapter outline not found")
    return {"ok": True}


@router.post("/chapter/{novel_id}/{chapter_number}/generate", response_model=ChapterOutlineResponse)
async def generate_chapter_outline(
    novel_id: str,
    chapter_number: int,
    data: Optional[OutlineGenerateRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """AI 生成章节细纲"""
    service = OutlineService(db, novel_id)
    generated = await service.generate_chapter_outline(
        chapter_number=chapter_number,
        db=db,
        user_id=str(current_user.id),
        additional_context=(data.additional_context if data else None),
    )
    return _serialize_chapter_outline(generated)


@router.post("/chapter/{novel_id}/{chapter_number}/review", response_model=QAReviewResponse)
async def review_chapter_outline(
    novel_id: str,
    chapter_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """QA 审查章节细纲"""
    service = OutlineService(db, novel_id)
    result = await service.review_chapter_outline(
        chapter_number=chapter_number,
        db=db,
        user_id=str(current_user.id),
    )
    if result.get("error"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


@router.get("/chapter/{novel_id}/{chapter_number}/context", response_model=WritingContextResponse)
async def get_writing_context(
    novel_id: str,
    chapter_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取章节写作上下文"""
    service = OutlineService(db, novel_id)
    context = await service.prepare_writing_context(chapter_number)
    if context.get("error"):
        raise HTTPException(status_code=404, detail=context.get("error"))
    return context
