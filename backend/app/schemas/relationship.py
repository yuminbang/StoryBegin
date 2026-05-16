from pydantic import BaseModel
from typing import Optional

class RelationshipBase(BaseModel):
    source_character_id: str
    target_character_id: str
    relation_type: str
    description: Optional[str] = None

class RelationshipCreate(RelationshipBase):
    pass

class RelationshipUpdate(BaseModel):
    relation_type: Optional[str] = None
    description: Optional[str] = None

class RelationshipResponse(RelationshipBase):
    id: str

    class Config:
        from_attributes = True
