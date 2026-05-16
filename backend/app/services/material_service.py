from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.material import Material as MaterialModel
from ..schemas.material import MaterialCreate, MaterialUpdate
from sqlalchemy import func

class MaterialService:
    def get_materials(self, db: Session, user_id: str, tags: Optional[List[str]] = None) -> List[MaterialModel]:
        query = db.query(MaterialModel).filter(MaterialModel.user_id == user_id)
        
        # Filter by tags if provided
        # Since tags are stored as JSON list ["tag1", "tag2"], we can't easily use 'any' without proper JSON operators
        # For simplicity in this environment (SQLite/MySQL mix), we might do Python-side filtering or exact match if needed.
        # But `json_contains` is specific.
        # Let's try to filter by LIKE for simplicity if using SQLite which stores JSON as text mostly, or handle it gracefully.
        # For a "simple" requirement, maybe just return all and let frontend filter, OR implement basic filtering.
        # Given the user wants filtering, let's try basic implementation.
        
        if tags:
            # This is tricky with cross-db compatibility (sqlite vs mysql) for JSON.
            # Assuming small dataset for "Material Library", filtering in python is safe.
            materials = query.order_by(MaterialModel.created_at.desc()).all()
            filtered = []
            for m in materials:
                m_tags = m.tags or []
                # If any of the requested tags are in the material's tags
                if any(t in m_tags for t in tags):
                    filtered.append(m)
            return filtered

        return query.order_by(MaterialModel.created_at.desc()).all()

    def get_material(self, db: Session, material_id: str, user_id: str) -> Optional[MaterialModel]:
        return db.query(MaterialModel).filter(MaterialModel.id == material_id, MaterialModel.user_id == user_id).first()

    def create_material(self, db: Session, user_id: str, material: MaterialCreate) -> MaterialModel:
        db_material = MaterialModel(user_id=user_id, **material.model_dump())
        db.add(db_material)
        db.commit()
        db.refresh(db_material)
        return db_material

    def update_material(self, db: Session, material_id: str, user_id: str, material: MaterialUpdate) -> Optional[MaterialModel]:
        db_material = db.query(MaterialModel).filter(MaterialModel.id == material_id, MaterialModel.user_id == user_id).first()
        if not db_material:
            return None
        
        update_data = material.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_material, key, value)
            
        db.commit()
        db.refresh(db_material)
        return db_material

    def delete_material(self, db: Session, material_id: str, user_id: str) -> bool:
        db_material = db.query(MaterialModel).filter(MaterialModel.id == material_id, MaterialModel.user_id == user_id).first()
        if not db_material:
            return False
        
        db.delete(db_material)
        db.commit()
        return True

material_service = MaterialService()
