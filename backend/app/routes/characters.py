from fastapi import APIRouter, Depends, HTTPException, File, UploadFile, Form, Response, Body
from sqlalchemy.orm import Session
from typing import List, Optional
import shutil
import os
import uuid
from ..core.database import get_db
from ..core.security import get_current_active_user
from ..models.user import User
from ..schemas.character import Character, CharacterCreate, CharacterUpdate
from ..services import character_service

router = APIRouter()

@router.post("/generate-name")
async def generate_character_name(
    description: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Generate a character name based on the provided description.
    """
    generated_name = await character_service.generate_name(db, description, user_id=current_user.id)
    return {"name": generated_name}

@router.post("/", response_model=Character)
def create_character(
    name: str = Form(...),
    novel_id: str = Form(...),
    aliases: Optional[str] = Form(None), # Comma separated
    gender: Optional[str] = Form(None),
    initial_age: Optional[str] = Form(None),
    current_age: Optional[str] = Form(None),
    role: Optional[str] = Form(None),
    faction: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    avatar: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    avatar_path = None
    if avatar and avatar.filename:
        # Ensure upload directory exists
        upload_dir = "static/uploads"
        os.makedirs(upload_dir, exist_ok=True)
        
        # Generate unique filename
        file_ext = os.path.splitext(avatar.filename)[1]
        filename = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(avatar.file, buffer)
        
        avatar_path = f"/static/uploads/{filename}"

    # Parse aliases
    aliases_list = []
    if aliases and aliases != 'null' and aliases != 'undefined':
        aliases_list = [a.strip() for a in aliases.split(",") if a.strip()]

    # Handle potentially 'null' or 'undefined' strings from frontend FormData
    def clean_form_value(val):
        if val == 'null' or val == 'undefined' or val == '':
            return None
        return val

    character_data = CharacterCreate(
        name=name,
        novel_id=novel_id,
        aliases=aliases_list,
        gender=clean_form_value(gender),
        initial_age=clean_form_value(initial_age),
        current_age=clean_form_value(current_age),
        role=clean_form_value(role),
        faction=clean_form_value(faction),
        description=clean_form_value(description),
        avatar=avatar_path
    )
    try:
        return character_service.create_character(db=db, character=character_data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

@router.get("/novel/{novel_id}", response_model=List[Character])
def read_characters(novel_id: str, response: Response, skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    items, total = character_service.get_characters_by_novel(db, novel_id=novel_id, skip=skip, limit=limit)
    response.headers["X-Total-Count"] = str(total)
    return items

@router.get("/{character_id}", response_model=Character)
def read_character(character_id: str, db: Session = Depends(get_db)):
    db_character = character_service.get_character(db, character_id=character_id)
    if db_character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    return db_character

@router.put("/{character_id}", response_model=Character)
def update_character(
    character_id: str,
    name: Optional[str] = Form(None),
    novel_id: Optional[str] = Form(None),
    aliases: Optional[str] = Form(None),
    gender: Optional[str] = Form(None),
    initial_age: Optional[str] = Form(None),
    current_age: Optional[str] = Form(None),
    role: Optional[str] = Form(None),
    faction: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    avatar: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    avatar_path = None
    if avatar and avatar.filename:
        # Ensure upload directory exists
        upload_dir = "static/uploads"
        os.makedirs(upload_dir, exist_ok=True)
        
        # Generate unique filename
        file_ext = os.path.splitext(avatar.filename)[1]
        filename = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(avatar.file, buffer)
        
        avatar_path = f"/static/uploads/{filename}"

    # Helper to clean values
    def clean_form_value(val):
        if val == 'null' or val == 'undefined' or val == '':
            return None
        return val

    update_data = {}
    if name is not None: update_data['name'] = name
    if novel_id is not None: update_data['novel_id'] = novel_id
    
    if aliases is not None:
        if aliases == 'null' or aliases == 'undefined':
             update_data['aliases'] = []
        else:
             update_data['aliases'] = [a.strip() for a in aliases.split(",") if a.strip()]

    if gender is not None: update_data['gender'] = clean_form_value(gender)
    if initial_age is not None: update_data['initial_age'] = clean_form_value(initial_age)
    if current_age is not None: update_data['current_age'] = clean_form_value(current_age)
    if role is not None: update_data['role'] = clean_form_value(role)
    if faction is not None: update_data['faction'] = clean_form_value(faction)
    if description is not None: update_data['description'] = clean_form_value(description)
    
    if avatar_path is not None:
        update_data['avatar'] = avatar_path

    character_update = CharacterUpdate(**update_data)
    
    try:
        db_character = character_service.update_character(db, character_id=character_id, character=character_update)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if db_character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    return db_character

@router.delete("/{character_id}")
def delete_character(character_id: str, db: Session = Depends(get_db)):
    db_character = character_service.delete_character(db, character_id=character_id)
    if db_character is None:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"ok": True}
