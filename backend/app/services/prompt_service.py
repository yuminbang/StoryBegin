from sqlalchemy.orm import Session
from app.models.admin import PromptTemplate
from app.schemas.prompt import PromptTemplateCreate, PromptTemplateUpdate
from app.core.defaults import DEFAULT_PROMPTS
from sqlalchemy.exc import IntegrityError
from datetime import datetime
import logging
import uuid

logger = logging.getLogger(__name__)

class PromptService:
    def _merge_with_defaults(self, db_prompts):
        """Merge DB prompts with defaults. DB prompts override defaults by name."""
        prompts_map = {p.name: p for p in db_prompts}
        
        # Add defaults that are not in DB
        result = []
        
        # First add all defaults (or their DB overrides)
        default_names = set()
        for default in DEFAULT_PROMPTS:
            name = default["name"]
            default_names.add(name)
            if name in prompts_map:
                result.append(prompts_map[name])
            else:
                # Create a temporary PromptTemplate object from default dict
                # Note: This object is not attached to a session
                result.append(PromptTemplate(
                    id=str(uuid.uuid4()), # Dummy ID
                    name=name,
                    zh_content=default["zh_content"],
                    en_content=default["en_content"],
                    active_language=default["active_language"],
                    description=default["description"],
                    tags=default["tags"],
                    user_id="system", # Default owner
                    content="",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                ))
        
        # Then add any DB prompts that are NOT in defaults (custom prompts)
        for p in db_prompts:
            if p.name not in default_names:
                result.append(p)
                
        return result

    def get_prompts(self, db: Session, user_id: str = None, skip: int = 0, limit: int = 100):
        # Public prompts, return all
        db_prompts = db.query(PromptTemplate).all() # Get all first to merge
        merged = self._merge_with_defaults(db_prompts)
        
        # Apply pagination on merged list
        return merged[skip : skip + limit]

    def get_prompt(self, db: Session, prompt_id: str, user_id: str = None):
        # Try DB first
        db_prompt = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
        if db_prompt:
            return db_prompt
            
        # If not found by ID, we can't really find a default because defaults don't have stable IDs
        # unless we enforced fixed UUIDs in defaults.py. 
        # But usually get_prompt is called by ID from a list that was already retrieved.
        # If the frontend clicked on a "Default" prompt, it might have a dummy ID.
        # For now, we assume ID lookup implies DB existence or we need a way to lookup default by ID?
        # Actually, let's just return None. The list logic handles the display.
        return None

    def get_prompt_by_name(self, db: Session, name: str, user_id: str = None):
        # Try DB first
        db_prompt = db.query(PromptTemplate).filter(PromptTemplate.name == name).first()
        if db_prompt:
            return db_prompt
            
        # Try defaults
        for default in DEFAULT_PROMPTS:
            if default["name"] == name:
                 return PromptTemplate(
                    id=str(uuid.uuid4()), 
                    name=name,
                    zh_content=default["zh_content"],
                    en_content=default["en_content"],
                    active_language=default["active_language"],
                    description=default["description"],
                    tags=default["tags"],
                    user_id="system",
                    content="",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
        return None

    def create_prompt(self, db: Session, user_id: str, prompt: PromptTemplateCreate):
        # Check uniqueness globally
        if self.get_prompt_by_name(db, prompt.name):
            raise ValueError(f"Prompt with name '{prompt.name}' already exists.")

        db_prompt = PromptTemplate(
            name=prompt.name,
            zh_content=prompt.zh_content,
            en_content=prompt.en_content,
            active_language=prompt.active_language,
            description=prompt.description,
            tags=prompt.tags,
            user_id=user_id,
            content="" # Default content to empty string to satisfy legacy NOT NULL constraint
        )
        db.add(db_prompt)
        try:
            db.commit()
            db.refresh(db_prompt)
            return db_prompt
        except IntegrityError:
            db.rollback()
            raise ValueError(f"Prompt with name '{prompt.name}' already exists.")

    def update_prompt(self, db: Session, prompt_id: str, user_id: str, prompt_update: PromptTemplateUpdate):
        db_prompt = self.get_prompt(db, prompt_id)
        if not db_prompt:
            return None
        
        # Check uniqueness if name is changing
        if prompt_update.name and prompt_update.name != db_prompt.name:
            if self.get_prompt_by_name(db, prompt_update.name):
                raise ValueError(f"Prompt with name '{prompt_update.name}' already exists.")

        update_data = prompt_update.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_prompt, key, value)
            
        try:
            db.commit()
            db.refresh(db_prompt)
            return db_prompt
        except IntegrityError:
            db.rollback()
            raise ValueError(f"Prompt with name '{prompt_update.name}' already exists.")

    def delete_prompt(self, db: Session, prompt_id: str, user_id: str):
        db_prompt = self.get_prompt(db, prompt_id)
        if db_prompt:
            db.delete(db_prompt)
            db.commit()
            return True
        return False

prompt_service = PromptService()
