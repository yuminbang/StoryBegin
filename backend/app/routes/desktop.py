from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import get_settings
from app.models import admin
import jwt
from datetime import datetime

router = APIRouter()

from typing import Optional

class LicenseActivationRequest(BaseModel):
    license_key: str

class LicenseInfo(BaseModel):
    is_active: bool
    modules: list[str]
    expires_at: Optional[str]
    message: str

# In a real scenario, this would be the Public Key corresponding to the Web Admin's Private Key
# For this demo, we'll use the SECRET_KEY from config, assuming shared secret for simplicity
# or we can use the LICENSE_PUBLIC_KEY from settings

@router.post("/activate", response_model=LicenseInfo)
def activate_license(
    request: LicenseActivationRequest,
    db: Session = Depends(get_db)
):
    settings = get_settings()
    if not settings.IS_DESKTOP:
        raise HTTPException(status_code=400, detail="Not in Desktop Mode")

    try:
        # Verify the license key (assuming it's a JWT)
        # Use DESKTOP_SECRET_KEY for verification in desktop mode
        # This ensures consistency regardless of .env files
        
        payload = jwt.decode(
            request.license_key, 
            settings.DESKTOP_SECRET_KEY, 
            algorithms=["HS256"]
        )
        
        # Check expiration
        exp = payload.get("exp")
        if exp and datetime.utcfromtimestamp(exp) < datetime.utcnow():
            raise HTTPException(status_code=400, detail="License expired")
            
        modules = payload.get("modules", [])
        
        # Store license status in SystemConfig or a new table
        # We can reuse SystemConfig
        
        # Store license key
        _set_config(db, "desktop_license_key", request.license_key)
        # Store enabled modules
        _set_config(db, "desktop_enabled_modules", ",".join(modules))
        
        return LicenseInfo(
            is_active=True,
            modules=modules,
            expires_at=str(datetime.utcfromtimestamp(exp)) if exp else "Never",
            message="License activated successfully"
        )
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=400, detail="License expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=400, detail="Invalid license key")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/status", response_model=LicenseInfo)
def get_license_status(db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.IS_DESKTOP:
         # In Web mode, always active or handled differently
         return LicenseInfo(is_active=True, modules=["all"], expires_at=None, message="Web Mode")

    license_key = _get_config(db, "desktop_license_key")
    if not license_key:
        return LicenseInfo(is_active=False, modules=[], expires_at=None, message="No license found")
        
    # Re-verify
    try:
        payload = jwt.decode(license_key, settings.DESKTOP_SECRET_KEY, algorithms=["HS256"])
        modules = payload.get("modules", [])
        return LicenseInfo(
            is_active=True,
            modules=modules,
            expires_at=None, # Simplify
            message="Active"
        )
    except Exception:
         return LicenseInfo(is_active=False, modules=[], expires_at=None, message="Invalid License")

def _get_config(db: Session, key: str):
    item = db.query(admin.SystemConfig).filter(admin.SystemConfig.key == key).first()
    return item.value if item else None

def _set_config(db: Session, key: str, value: str):
    item = db.query(admin.SystemConfig).filter(admin.SystemConfig.key == key).first()
    if item:
        item.value = value
    else:
        item = admin.SystemConfig(key=key, value=value, description="Desktop License Config")
        db.add(item)
    db.commit()
