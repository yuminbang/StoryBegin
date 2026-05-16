from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    is_staff = Column(Boolean, default=False)
    is_initial_password = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)
    
    # Relationship with License
    license_binding = relationship("License", back_populates="bound_user", uselist=False)

class License(Base):
    __tablename__ = "licenses"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    key = Column(String(100), unique=True, index=True, nullable=False)
    permissions = Column(JSON, nullable=False) # modules, features, maxUsers, allowedIPs
    validity = Column(JSON, nullable=False) # type, totalDuration, usedDuration, startDate, expiryDate
    status = Column(String(20), default="unused") # unused, active, expired, revoked
    
    bound_user_id = Column(String(36), ForeignKey("users.id"), nullable=True, unique=True)
    bound_user = relationship("User", back_populates="license_binding")
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    created_by = Column(String(50), nullable=True)
