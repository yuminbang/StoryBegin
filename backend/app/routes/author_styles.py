from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db, SessionLocal
from app.schemas.author_style import AuthorStyleCreate, AuthorStyleResponse
from app.services.author_style_service import author_style_service
from app.core.security import get_current_active_user
from app.models.user import User

router = APIRouter(
    tags=["author-styles"]
)

async def run_analysis_task(style_id: str):
    db = SessionLocal()
    try:
        await author_style_service.process_style_analysis_task(style_id, db)
    finally:
        db.close()

@router.post("/", response_model=AuthorStyleResponse)
async def create_style(
    style: AuthorStyleCreate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    db_style = author_style_service.create_style(db, user_id=current_user.id, style=style)
    
    # Trigger background analysis
    background_tasks.add_task(run_analysis_task, db_style.id)
    
    return db_style

@router.get("/", response_model=List[AuthorStyleResponse])
def read_styles(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    styles = author_style_service.get_styles(db, user_id=current_user.id, skip=skip, limit=limit)
    return styles

@router.get("/{style_id}", response_model=AuthorStyleResponse)
def read_style(style_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    db_style = author_style_service.get_style(db, style_id=style_id, user_id=current_user.id)
    if db_style is None:
        raise HTTPException(status_code=404, detail="Style not found")
    return db_style

@router.delete("/{style_id}")
def delete_style(style_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    success = author_style_service.delete_style(db, style_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Style not found")
    return {"ok": True}

@router.post("/{style_id}/re-analyze", response_model=AuthorStyleResponse)
async def reanalyze_style(
    style_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    db_style = author_style_service.get_style(db, style_id=style_id, user_id=current_user.id)
    if not db_style:
        raise HTTPException(status_code=404, detail="Style not found")
    
    # Trigger background analysis again
    background_tasks.add_task(run_analysis_task, style_id)
    
    return db_style
