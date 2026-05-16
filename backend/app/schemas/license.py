from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

class LicensePermissions(BaseModel):
    modules: List[str] = []
    features: List[str] = []
    maxUsers: int = 1
    allowedIPs: List[str] = []

class LicenseValidity(BaseModel):
    type: str # usage_time, etc.
    totalDuration: int
    usedDuration: int = 0
    startDate: Optional[datetime] = None
    expiryDate: Optional[datetime] = None

class LicenseBase(BaseModel):
    key: str
    permissions: LicensePermissions
    validity: LicenseValidity
    status: str = "unused"

class LicenseCreate(BaseModel):
    permissions: LicensePermissions
    validity: LicenseValidity
    count: int = 1 # for batch generation

class LicenseUpdate(BaseModel):
    permissions: Optional[LicensePermissions] = None
    validity: Optional[LicenseValidity] = None
    status: Optional[str] = None

class LicenseResponse(LicenseBase):
    id: str
    bound_user_id: Optional[str] = None
    created_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True
