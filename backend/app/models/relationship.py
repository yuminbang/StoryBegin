from sqlalchemy import Column, String, Text, ForeignKey
from sqlalchemy.orm import relationship
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Relationship(Base):
    __tablename__ = "relationships"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    source_character_id = Column(String(36), ForeignKey("characters.id"), nullable=False)
    target_character_id = Column(String(36), ForeignKey("characters.id"), nullable=False)
    relation_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    # Relationships
    source_character = relationship("Character", foreign_keys=[source_character_id], backref="relationships_as_source")
    target_character = relationship("Character", foreign_keys=[target_character_id], backref="relationships_as_target")
