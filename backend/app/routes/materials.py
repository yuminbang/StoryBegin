from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..schemas.material import Material, MaterialCreate, MaterialUpdate
from ..services.material_service import material_service
from ..core.security import get_current_active_user
from ..models.user import User

router = APIRouter()

@router.post("/", response_model=Material)
def create_material(material: MaterialCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return material_service.create_material(db=db, user_id=current_user.id, material=material)

@router.get("/", response_model=List[Material])
def read_materials(tags: Optional[List[str]] = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return material_service.get_materials(db, user_id=current_user.id, tags=tags)

@router.get("/{material_id}", response_model=Material)
def read_material(material_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    db_material = material_service.get_material(db, material_id=material_id, user_id=current_user.id)
    if db_material is None:
        raise HTTPException(status_code=404, detail="Material not found")
    return db_material

@router.put("/{material_id}", response_model=Material)
def update_material(material_id: str, material: MaterialUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    db_material = material_service.update_material(db, material_id=material_id, user_id=current_user.id, material=material)
    if db_material is None:
        raise HTTPException(status_code=404, detail="Material not found")
    return db_material

@router.delete("/{material_id}")
def delete_material(material_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    success = material_service.delete_material(db, material_id=material_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Material not found")
    return {"ok": True}
