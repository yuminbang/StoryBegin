from fastapi import APIRouter, HTTPException, Depends
from typing import List
from sqlalchemy.orm import Session
from ..schemas.volume import Volume, VolumeCreate, VolumeUpdate
from ..services.volume_service import volume_service
from ..core.database import get_db

router = APIRouter()

@router.post("/", response_model=Volume)
def create_volume(volume: VolumeCreate, db: Session = Depends(get_db)):
    return volume_service.create_volume(db=db, volume=volume)

@router.get("/novel/{novel_id}", response_model=List[Volume])
def get_volumes_by_novel(novel_id: str, db: Session = Depends(get_db)):
    return volume_service.get_volumes_by_novel_id(db=db, novel_id=novel_id)

@router.put("/{volume_id}", response_model=Volume)
def update_volume(volume_id: str, volume: VolumeUpdate, db: Session = Depends(get_db)):
    updated_volume = volume_service.update_volume(db=db, volume_id=volume_id, volume=volume)
    if not updated_volume:
        raise HTTPException(status_code=404, detail="Volume not found")
    return updated_volume

@router.delete("/{volume_id}")
def delete_volume(volume_id: str, db: Session = Depends(get_db)):
    success = volume_service.delete_volume(db=db, volume_id=volume_id)
    if not success:
        raise HTTPException(status_code=404, detail="Volume not found")
    return {"ok": True}
