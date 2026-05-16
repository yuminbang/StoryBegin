from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ..core.database import get_db
from ..models.relationship import Relationship
from ..models.character import Character
from ..schemas.relationship import RelationshipCreate, RelationshipResponse, RelationshipUpdate

router = APIRouter()

@router.post("/", response_model=RelationshipResponse)
def create_relationship(relationship: RelationshipCreate, db: Session = Depends(get_db)):
    source = db.query(Character).filter(Character.id == relationship.source_character_id).first()
    target = db.query(Character).filter(Character.id == relationship.target_character_id).first()
    
    if not source or not target:
        raise HTTPException(status_code=404, detail="One or both characters not found")
    
    db_relationship = Relationship(**relationship.dict())
    db.add(db_relationship)
    db.commit()
    db.refresh(db_relationship)
    return db_relationship

@router.get("/", response_model=List[RelationshipResponse])
def get_relationships(
    novel_id: str = None, 
    character_id: str = None, 
    db: Session = Depends(get_db)
):
    query = db.query(Relationship)
    
    if novel_id:
        characters = db.query(Character.id).filter(Character.novel_id == novel_id).all()
        char_ids = [c.id for c in characters]
        query = query.filter(
            Relationship.source_character_id.in_(char_ids),
            Relationship.target_character_id.in_(char_ids)
        )
        
    if character_id:
        query = query.filter(
            (Relationship.source_character_id == character_id) | 
            (Relationship.target_character_id == character_id)
        )
        
    return query.all()

@router.put("/{relationship_id}", response_model=RelationshipResponse)
def update_relationship(relationship_id: str, relationship: RelationshipUpdate, db: Session = Depends(get_db)):
    db_rel = db.query(Relationship).filter(Relationship.id == relationship_id).first()
    if not db_rel:
        raise HTTPException(status_code=404, detail="Relationship not found")
    
    update_data = relationship.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_rel, key, value)
    
    db.commit()
    db.refresh(db_rel)
    return db_rel

@router.delete("/{relationship_id}")
def delete_relationship(relationship_id: str, db: Session = Depends(get_db)):
    db_rel = db.query(Relationship).filter(Relationship.id == relationship_id).first()
    if not db_rel:
        raise HTTPException(status_code=404, detail="Relationship not found")
    
    db.delete(db_rel)
    db.commit()
    return {"message": "Relationship deleted"}
