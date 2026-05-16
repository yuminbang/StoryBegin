from fastapi import APIRouter, HTTPException, Depends
from typing import List
from sqlalchemy.orm import Session
from ..schemas.chapter import Chapter, ChapterCreate, ChapterUpdate, RecentChapter
from ..services.chapter_service import chapter_service
from ..services.llm_service import llm_service
from ..services.prompt_service import prompt_service
from ..core.database import get_db
from ..core.security import get_current_active_user
from ..models.user import User
import hashlib

router = APIRouter()

@router.post("/", response_model=Chapter)
def create_chapter(chapter: ChapterCreate, db: Session = Depends(get_db)):
    try:
        return chapter_service.create_chapter(db=db, chapter=chapter)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/recent", response_model=List[RecentChapter])
def get_recent_chapters(limit: int = 3, db: Session = Depends(get_db)):
    return chapter_service.get_recent_chapters(db=db, limit=limit)

@router.get("/{chapter_id}", response_model=Chapter)
def get_chapter(chapter_id: str, db: Session = Depends(get_db)):
    chapter = chapter_service.get_chapter(db=db, chapter_id=chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return chapter

@router.get("/volume/{volume_id}", response_model=List[Chapter])
def get_chapters_by_volume(volume_id: str, db: Session = Depends(get_db)):
    return chapter_service.get_chapters_by_volume_id(db=db, volume_id=volume_id)

@router.put("/{chapter_id}", response_model=Chapter)
def update_chapter(chapter_id: str, chapter: ChapterUpdate, db: Session = Depends(get_db)):
    updated_chapter = chapter_service.update_chapter(db=db, chapter_id=chapter_id, chapter=chapter)
    if not updated_chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return updated_chapter

@router.post("/{chapter_id}/summary", response_model=Chapter)
async def generate_chapter_summary(
    chapter_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # 1. Get chapter
    chapter = chapter_service.get_chapter(db, chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    if not chapter.content:
         raise HTTPException(status_code=400, detail="Chapter content is empty")

    # 2. Generate summary
    system_prompt = "你是一个专业的小说编辑助手。请阅读以下小说章节内容，并生成一个约200字的精简摘要。摘要应包含主要情节、人物互动和关键转折。"
    
    # Try to fetch from DB
    db_prompt = prompt_service.get_prompt_by_name(db, "chapter_summary")
    if db_prompt:
        if db_prompt.active_language == "en" and db_prompt.en_content:
            system_prompt = db_prompt.en_content
        elif db_prompt.zh_content:
            system_prompt = db_prompt.zh_content
        elif db_prompt.content:
            system_prompt = db_prompt.content

    try:
        summary = await llm_service.generate_response(
            user_input=chapter.content,
            system_prompt=system_prompt,
            db=db,
            user_id=current_user.id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Summary generation failed: {str(e)}")

    # 3. Calculate hash
    content_hash = hashlib.sha256(chapter.content.encode('utf-8')).hexdigest()

    # 4. Update chapter
    chapter.summary = summary
    chapter.content_hash = content_hash
    db.commit()
    db.refresh(chapter)
    
    return chapter

@router.delete("/{chapter_id}")
def delete_chapter(chapter_id: str, db: Session = Depends(get_db)):
    success = chapter_service.delete_chapter(db=db, chapter_id=chapter_id)
    if not success:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return {"ok": True}
