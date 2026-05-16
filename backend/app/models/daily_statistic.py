from sqlalchemy import Column, String, Integer, Date, ForeignKey
from sqlalchemy.orm import relationship
from ..core.database import Base
import uuid
from datetime import date

def generate_uuid():
    return str(uuid.uuid4())

class DailyStatistic(Base):
    __tablename__ = "daily_statistics"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id"), nullable=False)
    date = Column(Date, default=date.today, index=True)
    word_count = Column(Integer, default=0)

    # Relationships
    novel = relationship("Novel", back_populates="daily_statistics")
