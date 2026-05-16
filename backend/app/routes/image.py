from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.services.image_service import image_service
from app.services.llm_service import llm_service
from app.core.security import get_current_active_user
from app.models.user import User
from app.models.admin import PromptTemplate, AIModel
from app.models.novel import Novel
from app.models.character import Character
from pydantic import BaseModel
from typing import Optional

router = APIRouter()

class ImageGenerationRequest(BaseModel):
    prompt: str

class CoverGenerationRequest(BaseModel):
    novel_id: Optional[str] = None
    title: Optional[str] = None
    synopsis: Optional[str] = None

class AvatarGenerationRequest(BaseModel):
    character_id: Optional[str] = None
    name: Optional[str] = None
    role: Optional[str] = None
    description: Optional[str] = None

@router.get("/status")
def check_image_model_status(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Check if an image model is configured and active."""
    model = db.query(AIModel).filter(
        AIModel.is_active == True, 
        AIModel.category == 'image',
        AIModel.user_id == current_user.id
    ).first()
    return {"has_image_model": model is not None, "model_name": model.name if model else None}

@router.post("/generate")
async def generate_image(request: ImageGenerationRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Directly generate image from prompt."""
    try:
        url = await image_service.generate_image(request.prompt, db, user_id=current_user.id)
        return {"url": url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generate_cover")
async def generate_cover(request: CoverGenerationRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Generate novel cover based on title/synopsis."""
    try:
        # 1. Get Novel Info
        title = request.title
        synopsis = request.synopsis
        
        if request.novel_id:
            novel = db.query(Novel).filter(Novel.id == request.novel_id).first()
            if novel:
                title = title or novel.title
                synopsis = synopsis or novel.synopsis
        
        if not title or not synopsis:
            raise HTTPException(status_code=400, detail="Title and synopsis are required")

        # 2. Use Image Service
        url = await image_service.generate_novel_cover(title, synopsis, db, user_id=current_user.id)
        
        return {"url": url}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generate_avatar")
async def generate_avatar(request: AvatarGenerationRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Generate character avatar."""
    try:
        # 1. Get Character Info
        name = request.name
        role = request.role
        description = request.description
        
        if request.character_id:
            char = db.query(Character).filter(Character.id == request.character_id).first()
            if char:
                name = name or char.name
                role = role or char.role
                description = description or char.description
        
        if not name or not description:
            raise HTTPException(status_code=400, detail="Name and description are required")

        # 2. Get Prompt Template
        template = db.query(PromptTemplate).filter(PromptTemplate.name == "generate_avatar_prompt").first()
        if not template:
             # Fallback
            prompt_template = "Name: {name}\nRole: {role}\nDescription: {description}\nCreate a character avatar image prompt."
        else:
            prompt_template = template.content or template.zh_content

        # 3. Generate Image Prompt using Text Model
        full_prompt = prompt_template.format(name=name, role=role, description=description)
        system_prompt = "You are a professional prompt engineer for AI image generation. Your task is to convert character descriptions into detailed English image prompts. Output ONLY the prompt text, no explanations."
        image_prompt = await llm_service.generate_response(full_prompt, system_prompt=system_prompt, db=db, user_id=current_user.id)
        
        # Clean up prompt (remove quotes, prefixes like "Prompt:")
        image_prompt = image_prompt.strip().strip('"').strip("'")
        if image_prompt.lower().startswith("prompt:"):
             image_prompt = image_prompt[7:].strip()
        
        # 4. Generate Image
        url = await image_service.generate_image(image_prompt, db, user_id=current_user.id)
        return {"url": url, "prompt": image_prompt}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
