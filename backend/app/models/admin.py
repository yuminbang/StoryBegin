from sqlalchemy import Column, String, Integer, Boolean, DateTime, Float, Text, JSON
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Tag(Base):
    __tablename__ = "tags"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    name = Column(String(50), index=True) # Removed unique=True global constraint
    color = Column(String(20), default="blue")
    type = Column(String(20), default="novel") # 'novel' or 'material'
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AIModel(Base):
    __tablename__ = "ai_models"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    name = Column(String(100), index=True)
    alias = Column(String(100), nullable=True) # Added alias
    base_url = Column(String(255), nullable=True)
    api_key = Column(String(255), nullable=True) # In real app, encrypt this
    temperature = Column(Float, default=0.7)
    top_p = Column(Float, default=1.0)
    max_tokens = Column(Integer, nullable=True)
    enable_thinking = Column(Boolean, default=False)
    category = Column(String(50), default="text") # 'text' or 'image'
    is_active = Column(Boolean, default=False) # Changed default to False
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

class PromptTemplate(Base):
    __tablename__ = "prompt_templates"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    name = Column(String(100), index=True) # Removed unique=True global constraint
    content = Column(Text, nullable=True) # Deprecated, kept for migration safety if needed, or remove
    zh_content = Column(Text, nullable=True) # Chinese version
    en_content = Column(Text, nullable=True) # English version
    active_language = Column(String(10), default="zh") # 'zh' or 'en'
    description = Column(String(255), nullable=True)
    tags = Column(JSON, nullable=True) # List of strings
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

class SystemConfig(Base):
    __tablename__ = "system_configs"

    # Changed PK to be composite logicaly, but for simplicity we keep key as PK if we assume user_id is part of query
    # However, SQLAlchmey needs a PK. 
    # Since we can't easily change PK in existing table without drop/create, 
    # We will treat 'key' as unique PER USER in application logic.
    # But wait, if multiple users have 'auto_save', key='auto_save' will conflict on PK.
    # We MUST change PK or add ID.
    # For now, let's assume we use a UUID id for SystemConfig if we want full multi-tenancy on same keys.
    # OR, we prefix keys with user_id? No, that's messy.
    # Let's add an ID column and make it PK.
    
    # Actually, simpler approach for now without complex migration: 
    # We will just add user_id. But 'key' is PK. This will crash if User B tries to insert 'auto_save'.
    # We must fix SystemConfig model.
    
    # Since we already ran migration to add user_id, existing rows are fine.
    # But new rows will fail.
    # Let's redefine model to use a synthetic ID, or Composite PK.
    
    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    key = Column(String(100), index=True)
    value = Column(String(255), nullable=False)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
