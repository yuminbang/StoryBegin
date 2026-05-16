from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from typing import List, Optional, Union, Dict, Any
from datetime import datetime
import uuid
import secrets

from app.core.database import get_db
from app.core.security import get_current_admin_user, decrypt_rsa, encrypt_aes
from app.models.user import License, User
from app.schemas.license import LicenseCreate, LicenseResponse, LicenseUpdate

router = APIRouter()

import base64

@router.get("/", response_model=Union[List[LicenseResponse], Dict[str, str]])
def get_licenses(
    skip: int = 0, 
    limit: int = 100, 
    x_encrypted_key: Optional[str] = Header(None, alias="X-Encrypted-Key"),
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_admin_user)
):
    licenses = db.query(License).offset(skip).limit(limit).all()
    
    if x_encrypted_key:
        try:
            aes_key_b64 = decrypt_rsa(x_encrypted_key)
            aes_key = base64.b64decode(aes_key_b64)
            
            # Convert to list of dicts using Pydantic schema
            licenses_data = [LicenseResponse.model_validate(l).model_dump(mode='json') for l in licenses]
            encrypted_response = encrypt_aes(licenses_data, aes_key)
            return {"encrypted_data": encrypted_response}
        except Exception as e:
            print(f"Encryption failed: {e}")
            raise HTTPException(status_code=400, detail="Secure channel establishment failed")
            
    return licenses

@router.post("/", response_model=Union[List[LicenseResponse], Dict[str, str]])
def create_license(
    license_in: LicenseCreate, 
    x_encrypted_key: Optional[str] = Header(None, alias="X-Encrypted-Key"),
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_admin_user)
):
    created_licenses = []
    for _ in range(license_in.count):
        # Generate format XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX (32 chars)
        # Using token_hex(16) gives 32 hex chars
        raw_key = secrets.token_hex(16).upper()
        key_parts = [raw_key[i:i+8] for i in range(0, 32, 8)]
        key = "-".join(key_parts)
        
        # Check uniqueness (unlikely collision but good practice)
        while db.query(License).filter(License.key == key).first():
             raw_key = secrets.token_hex(16).upper()
             key_parts = [raw_key[i:i+8] for i in range(0, 32, 8)]
             key = "-".join(key_parts)
             
        db_license = License(
            key=key,
            permissions=license_in.permissions.model_dump(),
            validity=license_in.validity.model_dump(),
            status="unused",
            created_by=current_user.username
        )
        db.add(db_license)
        created_licenses.append(db_license)
    
    db.commit()
    for l in created_licenses:
        db.refresh(l)
        
    if x_encrypted_key:
        try:
            aes_key_b64 = decrypt_rsa(x_encrypted_key)
            aes_key = base64.b64decode(aes_key_b64)
            
            licenses_data = [LicenseResponse.model_validate(l).model_dump(mode='json') for l in created_licenses]
            encrypted_response = encrypt_aes(licenses_data, aes_key)
            return {"encrypted_data": encrypted_response}
        except Exception as e:
            print(f"Encryption failed: {e}")
            # Fallback or raise? Raise is safer.
            raise HTTPException(status_code=400, detail="Secure channel establishment failed")
            
    return created_licenses

@router.put("/{license_id}", response_model=LicenseResponse)
def update_license(license_id: str, license_in: LicenseUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin_user)):
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Only superuser can update licenses")
        
    db_license = db.query(License).filter(License.id == license_id).first()
    if not db_license:
        raise HTTPException(status_code=404, detail="License not found")
    
    # Update logic - mainly validity
    if license_in.validity:
        new_validity = license_in.validity.model_dump()
        # Merge with existing? Or replace? 
        # If user extends duration, we need to recalculate expiryDate if it's active
        if db_license.status == 'active' and db_license.validity.get('startDate'):
            start_date = datetime.fromisoformat(db_license.validity['startDate'])
            if new_validity.get('totalDuration'):
                new_expiry = start_date + timedelta(days=new_validity['totalDuration'])
                new_validity['startDate'] = db_license.validity['startDate']
                new_validity['expiryDate'] = new_expiry.isoformat()
                
        db_license.validity = new_validity
        
    if license_in.permissions:
        db_license.permissions = license_in.permissions.model_dump()
        
    db.commit()
    db.refresh(db_license)
    return db_license

@router.delete("/{license_id}")
def revoke_license(license_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin_user)):
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Only superuser can delete licenses")
        
    db_license = db.query(License).filter(License.id == license_id).first()
    if not db_license:
        raise HTTPException(status_code=404, detail="License not found")
    
    db_license.status = "revoked"
    db.commit()
    return {"message": "License revoked"}
