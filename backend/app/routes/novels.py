from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends, Query, Body
from fastapi.responses import Response
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from ..schemas.novel import Novel
from ..schemas.statistics import NovelStatistics
from ..services.novel_service import novel_service
from ..services.statistics_service import statistics_service
from ..services.export_service import export_service
from ..core.database import get_db
from app.core.security import get_current_active_user
from app.models.user import User

router = APIRouter()

@router.get("/volumes/export", response_class=Response)
def export_volumes(ids: List[str] = Query(..., alias="ids[]"), db: Session = Depends(get_db)):
    content = export_service.export_volumes(db, ids)
    if not content:
        raise HTTPException(status_code=404, detail="Volumes not found or empty")
        
    return Response(
        content=content,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=selected_volumes.zip"}
    )

@router.get("/chapters/export", response_class=Response)
def export_chapters(ids: List[str] = Query(..., alias="ids[]"), db: Session = Depends(get_db)):
    content = export_service.export_chapters(db, ids)
    if not content:
        raise HTTPException(status_code=404, detail="Chapters not found or empty")
        
    return Response(
        content=content,
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=selected_chapters.txt"}
    )

@router.get("/{novel_id}/statistics", response_model=NovelStatistics)
def get_novel_statistics(novel_id: str, db: Session = Depends(get_db)):
    stats = statistics_service.get_novel_statistics(db, novel_id)
    if not stats:
        raise HTTPException(status_code=404, detail="Novel not found")
    return stats

@router.get("/{novel_id}/export", response_class=Response)
def export_novel(novel_id: str, db: Session = Depends(get_db)):
    content = export_service.export_novel(db, novel_id)
    if not content:
        raise HTTPException(status_code=404, detail="Novel not found")
    
    return Response(
        content=content,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=novel_{novel_id}.zip"}
    )

@router.post("/", response_model=Novel)
def create_novel(
    title: str = Form(...),
    synopsis: str = Form(None),
    expected_word_count: int = Form(0),
    status: str = Form("连载中"),
    genres: List[str] = Form([]),
    cover_image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return novel_service.create_novel(
        db=db,
        title=title,
        synopsis=synopsis,
        expected_word_count=expected_word_count,
        genres=genres,
        status=status,
        cover_image=cover_image,
        user_id=current_user.id
    )

@router.get("/", response_model=List[Novel])
def get_novels(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return novel_service.get_novels(db, user_id=current_user.id)

@router.get("/{novel_id}", response_model=Novel)
def get_novel(novel_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    novel = novel_service.get_novel(db, novel_id, user_id=current_user.id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    return novel

@router.put("/{novel_id}/outline", response_model=Novel)
def update_novel_outline(
    novel_id: str,
    outline: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    updated_novel = novel_service.update_outline(db, novel_id, user_id=current_user.id, outline=outline)
    if not updated_novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    return updated_novel

@router.put("/{novel_id}", response_model=Novel)
def update_novel(
    novel_id: str,
    title: str = Form(None),
    synopsis: str = Form(None),
    expected_word_count: int = Form(None),
    status: str = Form(None),
    genres: List[str] = Form(None),
    cover_image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    updated_novel = novel_service.update_novel(
        db=db,
        novel_id=novel_id,
        user_id=current_user.id,
        title=title,
        synopsis=synopsis,
        expected_word_count=expected_word_count,
        status=status,
        genres=genres,
        cover_image=cover_image
    )
    if not updated_novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    return updated_novel

@router.delete("/{novel_id}")
def delete_novel(novel_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    success = novel_service.delete_novel(db=db, novel_id=novel_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Novel not found")
    return {"ok": True}
