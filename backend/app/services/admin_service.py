from sqlalchemy.orm import Session
from sqlalchemy import or_
from ..models.admin import Tag, AIModel, SystemConfig
from ..schemas.admin import TagCreate, AIModelCreate, AIModelUpdate, SystemConfigUpdate
from ..core.defaults import DEFAULT_CONFIGS
from typing import List, Optional
import uuid

class AdminService:
    # System Config Methods
    def _merge_configs_with_defaults(self, db_configs):
        """Merge DB configs with defaults."""
        config_map = {c.key: c for c in db_configs}
        
        result = []
        default_keys = set()
        
        # Add defaults
        for default in DEFAULT_CONFIGS:
            key = default["key"]
            default_keys.add(key)
            if key in config_map:
                result.append(config_map[key])
            else:
                result.append(SystemConfig(
                    id=str(uuid.uuid4()),
                    key=key,
                    value=default["value"],
                    description=default["description"],
                    user_id="system"
                ))
                
        # Add custom DB configs
        for c in db_configs:
            if c.key not in default_keys:
                result.append(c)
                
        return result

    def get_configs(self, db: Session, user_id: str = None) -> List[SystemConfig]:
        # Public configs, return all
        db_configs = db.query(SystemConfig).all()
        return self._merge_configs_with_defaults(db_configs)

    def get_config(self, db: Session, key: str, user_id: str = None) -> Optional[SystemConfig]:
        # Try DB first
        db_config = db.query(SystemConfig).filter(SystemConfig.key == key).first()
        if db_config:
            return db_config
            
        # Try defaults
        for default in DEFAULT_CONFIGS:
            if default["key"] == key:
                return SystemConfig(
                    id=str(uuid.uuid4()),
                    key=key,
                    value=default["value"],
                    description=default["description"],
                    user_id="system"
                )
        return None

    def update_config(self, db: Session, key: str, user_id: str, config_in: SystemConfigUpdate) -> Optional[SystemConfig]:
        db_config = db.query(SystemConfig).filter(SystemConfig.key == key).first()
        if not db_config:
            # Create if not exists (upsert-like behavior for config)
            db_config = SystemConfig(key=key, value=config_in.value, description=config_in.description, user_id=user_id)
            db.add(db_config)
        else:
            db_config.value = config_in.value
            if config_in.description:
                db_config.description = config_in.description
        
        db.commit()
        db.refresh(db_config)
        return db_config

    # Tag Methods
    def get_tags(self, db: Session, user_id: str, type: Optional[str] = None) -> List[Tag]:
        query = db.query(Tag).filter(
            or_(Tag.user_id == user_id, Tag.user_id == None)
        )
        if type:
            query = query.filter(Tag.type == type)
        return query.all()

    def create_tag(self, db: Session, user_id: str, tag: TagCreate) -> Tag:
        db_tag = Tag(name=tag.name, color=tag.color, type=tag.type, user_id=user_id)
        db.add(db_tag)
        db.commit()
        db.refresh(db_tag)
        return db_tag

    def update_tag(self, db: Session, tag_id: str, user_id: str, tag_in: TagCreate) -> Optional[Tag]:
        db_tag = db.query(Tag).filter(Tag.id == tag_id, Tag.user_id == user_id).first()
        if not db_tag:
            return None
        
        if tag_in.name:
            db_tag.name = tag_in.name
        if tag_in.color:
            db_tag.color = tag_in.color
        if tag_in.type:
            db_tag.type = tag_in.type
            
        db.commit()
        db.refresh(db_tag)
        return db_tag

    def delete_tag(self, db: Session, tag_id: str, user_id: str):
        db_tag = db.query(Tag).filter(Tag.id == tag_id, Tag.user_id == user_id).first()
        if db_tag:
            db.delete(db_tag)
            db.commit()
            return True
        return False

    # AIModel Methods
    def get_models(self, db: Session, user_id: str) -> List[AIModel]:
        return db.query(AIModel).filter(AIModel.user_id == user_id).all()

    def _ensure_single_active(self, db: Session, user_id: str, category: str, model_id: str = None):
        """
        Ensures that only one model is active per category. 
        If model_id is provided, that model is kept active (if it was set to active), 
        and all others of the same category are deactivated.
        """
        # We need to find if there are any other active models of the same category
        active_models = db.query(AIModel).filter(
            AIModel.is_active == True,
            AIModel.category == category,
            AIModel.user_id == user_id
        ).all()
        
        for model in active_models:
            if model_id and model.id == model_id:
                continue
            model.is_active = False
            db.add(model)
        
        db.commit()

    def create_model(self, db: Session, user_id: str, model: AIModelCreate) -> AIModel:
        db_model = AIModel(
            name=model.name,
            alias=model.alias,
            base_url=model.base_url,
            api_key=model.api_key,
            temperature=model.temperature,
            top_p=model.top_p,
            max_tokens=model.max_tokens,
            enable_thinking=model.enable_thinking,
            category=model.category,
            is_active=model.is_active,
            user_id=user_id
        )
        db.add(db_model)
        db.commit()
        db.refresh(db_model)

        if db_model.is_active:
            self._ensure_single_active(db, user_id, db_model.category, db_model.id)
            db.refresh(db_model)
            
        return db_model

    def update_model(self, db: Session, model_id: str, user_id: str, model_in: AIModelUpdate) -> AIModel:
        db_model = db.query(AIModel).filter(AIModel.id == model_id, AIModel.user_id == user_id).first()
        if not db_model:
            return None
        
        # Check if we are trying to deactivate the only active model
        # Note: The route should handle the strict validation/HTTPException.
        # Here we just proceed with update.
        
        update_data = model_in.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_model, key, value)

        db.commit()
        db.refresh(db_model)

        if db_model.is_active:
            self._ensure_single_active(db, user_id, db_model.category, db_model.id)
            db.refresh(db_model)

        return db_model

    def delete_model(self, db: Session, model_id: str, user_id: str):
        db_model = db.query(AIModel).filter(AIModel.id == model_id, AIModel.user_id == user_id).first()
        if db_model:
            # Prevent deleting the only active model
            if db_model.is_active:
                active_count = db.query(AIModel).filter(
                    AIModel.is_active == True,
                    AIModel.category == db_model.category,
                    AIModel.user_id == user_id
                ).count()
                if active_count <= 1:
                    return False # Cannot delete the last active model
            
            db.delete(db_model)
            db.commit()
            return True
        return False

admin_service = AdminService()
