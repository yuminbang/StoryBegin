from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from .license import LicenseResponse

class UserBase(BaseModel):
    username: str
    
class UserCreate(UserBase):
    password: str
    license_key: Optional[str] = None # Optional for creating admins without license
    is_staff: Optional[bool] = False
    verification_code: Optional[str] = None

class UserUpdate(BaseModel):
    password: Optional[str] = None
    is_active: Optional[bool] = None
    is_superuser: Optional[bool] = None
    is_staff: Optional[bool] = None

class UserResponse(UserBase):
    id: str
    is_active: bool
    is_superuser: bool
    is_staff: bool = False
    is_initial_password: bool = False
    created_at: datetime
    last_login: Optional[datetime] = None
    license_binding: Optional[LicenseResponse] = None

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
