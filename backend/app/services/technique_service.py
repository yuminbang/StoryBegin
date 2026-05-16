from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.technique import Technique as TechniqueModel
from ..schemas.technique import TechniqueCreate, TechniqueUpdate
from sqlalchemy import func

class TechniqueService:
    def get_techniques(self, db: Session, user_id: str, tags: Optional[List[str]] = None) -> List[TechniqueModel]:
        query = db.query(TechniqueModel).filter(TechniqueModel.user_id == user_id)
        
        if tags:
            # Filter in python for simplicity as per MaterialService
            techniques = query.order_by(TechniqueModel.created_at.desc()).all()
            filtered = []
            for t in techniques:
                t_tags = t.tags or []
                if any(tag in t_tags for tag in tags):
                    filtered.append(t)
            return filtered

        return query.order_by(TechniqueModel.created_at.desc()).all()

    def get_technique(self, db: Session, technique_id: str, user_id: str) -> Optional[TechniqueModel]:
        return db.query(TechniqueModel).filter(TechniqueModel.id == technique_id, TechniqueModel.user_id == user_id).first()

    def create_technique(self, db: Session, user_id: str, technique: TechniqueCreate) -> TechniqueModel:
        db_technique = TechniqueModel(user_id=user_id, **technique.model_dump())
        db.add(db_technique)
        db.commit()
        db.refresh(db_technique)
        return db_technique

    def update_technique(self, db: Session, technique_id: str, user_id: str, technique: TechniqueUpdate) -> Optional[TechniqueModel]:
        db_technique = db.query(TechniqueModel).filter(TechniqueModel.id == technique_id, TechniqueModel.user_id == user_id).first()
        if not db_technique:
            return None
        
        update_data = technique.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_technique, key, value)
            
        db.commit()
        db.refresh(db_technique)
        return db_technique

    def delete_technique(self, db: Session, technique_id: str, user_id: str) -> bool:
        db_technique = db.query(TechniqueModel).filter(TechniqueModel.id == technique_id, TechniqueModel.user_id == user_id).first()
        if not db_technique:
            return False
        
        db.delete(db_technique)
        db.commit()
        return True

technique_service = TechniqueService()
