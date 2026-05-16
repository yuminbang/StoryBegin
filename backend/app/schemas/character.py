from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class CharacterBase(BaseModel):
    name: str
    aliases: List[str] = []
    gender: Optional[str] = None
    initial_age: Optional[str] = None
    current_age: Optional[str] = None
    role: Optional[str] = None
    faction: Optional[str] = None
    description: Optional[str] = None
    avatar: Optional[str] = None

class CharacterCreate(CharacterBase):
    novel_id: str

class CharacterUpdate(CharacterBase):
    pass

class Character(CharacterBase):
    id: str
    novel_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
