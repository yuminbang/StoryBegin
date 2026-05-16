from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_active_user
from app.models.user import User
from app.services.writing_service import writing_service
from pydantic import BaseModel
from typing import Optional
import json

router = APIRouter()

class WritingRequest(BaseModel):
    novel_id: str
    chapter_id: str
    content: str # Current draft or context
    instruction: Optional[str] = None
    type: str # "continue", "optimize", "plot", "recommend"
    style_id: Optional[str] = None

class WritingResponse(BaseModel):
    content: str

@router.post("/generate", response_model=WritingResponse)
async def generate_writing_content(request: WritingRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    try:
        if request.type == "recommend":
             content = await writing_service.get_recommendations(
                db=db,
                novel_id=request.novel_id,
                user_id=current_user.id,
                chapter_id=request.chapter_id,
                current_content=request.content
            )
        else:
            content = await writing_service.generate_content(
                db=db,
                novel_id=request.novel_id,
                user_id=current_user.id,
                chapter_id=request.chapter_id,
                user_instruction=request.instruction or request.content,
                writing_type=request.type,
                style_id=request.style_id,
                current_content=request.content # Pass content specifically
            )
        
        return WritingResponse(content=content)
    except ValueError as e:
        if "No valid LLM configuration found" in str(e):
             raise HTTPException(status_code=400, detail="未配置AI模型，请前往系统配置-模型配置中添加模型")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generate_stream")
async def generate_writing_content_stream(request: WritingRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    async def event_generator():
        try:
            if request.type == "recommend":
                async for chunk in writing_service.get_recommendations_stream(
                    db=db,
                    novel_id=request.novel_id,
                    user_id=current_user.id,
                    chapter_id=request.chapter_id,
                    current_content=request.content
                ):
                    yield chunk
            else:
                async for chunk in writing_service.generate_content_stream(
                    db=db,
                    novel_id=request.novel_id,
                    user_id=current_user.id,
                    chapter_id=request.chapter_id,
                    user_instruction=request.instruction or request.content,
                    writing_type=request.type,
                    style_id=request.style_id,
                    current_content=request.content # Pass content specifically
                ):
                    yield chunk
        except Exception as e:
            if "No valid LLM configuration found" in str(e):
                yield f"Error: 未配置AI模型，请前往系统配置-模型配置中添加模型"
            else:
                yield f"Error: {str(e)}"

    return StreamingResponse(event_generator(), media_type="text/plain")

@router.post("/preview_prompt", response_model=WritingResponse)
async def preview_writing_prompt(request: WritingRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    try:
        if request.type == "recommend":
             prompt = writing_service.construct_recommendation_prompt(
                db=db,
                novel_id=request.novel_id,
                user_id=current_user.id,
                chapter_id=request.chapter_id,
                current_content=request.content
            )
        else:
            prompt = writing_service.construct_writing_prompt(
                db=db,
                novel_id=request.novel_id,
                user_id=current_user.id,
                chapter_id=request.chapter_id,
                writing_type=request.type,
                style_id=request.style_id,
                current_content=request.content # Pass content specifically
            )
        
        return WritingResponse(content=prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
