from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Chapter(Base):
    __tablename__ = "chapters"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    volume_id = Column(String(36), ForeignKey("volumes.id"), nullable=False)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=True)
    word_count = Column(Integer, default=0)
    summary = Column(Text, nullable=True)
    content_hash = Column(String(64), nullable=True)
    status = Column(String(32), default="draft")
    pipeline_meta = Column(JSON, nullable=True)
    last_generated_at = Column(DateTime(timezone=True), nullable=True)
    order = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

    # Relationships
    volume = relationship("Volume", back_populates="chapters")
    versions = relationship(
        "ChapterVersion",
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="ChapterVersion.version_no.desc()",
    )


class ChapterVersion(Base):
    __tablename__ = "chapter_versions"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    chapter_id = Column(String(36), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True)
    novel_id = Column(String(36), nullable=False, index=True)
    version_no = Column(Integer, nullable=False, default=1)
    title = Column(String(255), nullable=True)
    content = Column(Text, nullable=False)
    word_count = Column(Integer, default=0)
    meta = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    chapter = relationship("Chapter", back_populates="versions")
