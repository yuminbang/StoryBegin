from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Character(Base):
    __tablename__ = "characters"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id"), nullable=False)
    
    name = Column(String(255), nullable=False)
    aliases = Column(JSON, default=list)  # List of strings
    gender = Column(String(50))
    initial_age = Column(String(50))
    current_age = Column(String(50))
    role = Column(String(50))
    faction = Column(String(100))
    description = Column(Text)
    avatar = Column(String(255), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Relationships
    novel = relationship("Novel", back_populates="characters")
