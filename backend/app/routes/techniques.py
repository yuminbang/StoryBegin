from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..schemas.technique import Technique, TechniqueCreate, TechniqueUpdate
from ..services.technique_service import technique_service
from ..core.security import get_current_active_user
from ..models.user import User

router = APIRouter()

@router.post("/", response_model=Technique)
def create_technique(technique: TechniqueCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return technique_service.create_technique(db=db, user_id=current_user.id, technique=technique)

@router.get("/", response_model=List[Technique])
def read_techniques(tags: Optional[List[str]] = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return technique_service.get_techniques(db, user_id=current_user.id, tags=tags)

@router.get("/{technique_id}", response_model=Technique)
def read_technique(technique_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    db_technique = technique_service.get_technique(db, technique_id=technique_id, user_id=current_user.id)
    if db_technique is None:
        raise HTTPException(status_code=404, detail="Technique not found")
    return db_technique

@router.put("/{technique_id}", response_model=Technique)
def update_technique(technique_id: str, technique: TechniqueUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    db_technique = technique_service.update_technique(db, technique_id=technique_id, user_id=current_user.id, technique=technique)
    if db_technique is None:
        raise HTTPException(status_code=404, detail="Technique not found")
    return db_technique

@router.delete("/{technique_id}")
def delete_technique(technique_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    success = technique_service.delete_technique(db, technique_id=technique_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Technique not found")
    return {"ok": True}
