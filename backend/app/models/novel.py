from sqlalchemy import Column, String, Integer, Text, DateTime, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Novel(Base):
    __tablename__ = "novels"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    title = Column(String(255), index=True)
    synopsis = Column(Text, nullable=True)
    expected_word_count = Column(Integer, default=0)
    genre = Column(String(50), nullable=True) # Kept for backward compatibility if needed, but we use genres list now
    genres = Column(JSON, default=list) # Store list of strings
    outline = Column(JSON, nullable=True)
    cover_image = Column(String(255), nullable=True)
    status = Column(String(50), default="连载中")
    current_words = Column(Integer, default=0)
    current_chapters = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
    user_id = Column(String(36), index=True, nullable=True) # Temporarily nullable for migration

    # Relationships
    volumes = relationship("Volume", back_populates="novel", cascade="all, delete-orphan", order_by="Volume.order")
    characters = relationship("Character", back_populates="novel", cascade="all, delete-orphan")
    world_maps = relationship("WorldMap", back_populates="novel", cascade="all, delete-orphan")
    world_categories = relationship("WorldCategory", back_populates="novel", cascade="all, delete-orphan")
    daily_statistics = relationship("DailyStatistic", back_populates="novel", cascade="all, delete-orphan")
    # materials = relationship("Material", back_populates="novel", cascade="all, delete-orphan") # Removed relationship as Material no longer has foreign key to Novel
