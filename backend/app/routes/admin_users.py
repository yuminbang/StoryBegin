from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta

from app.core.database import get_db
from app.core.security import get_current_admin_user, get_password_hash
from app.models.user import User, License
from app.schemas.user import UserCreate, UserResponse, UserUpdate

router = APIRouter()

@router.get("/", response_model=List[UserResponse])
def get_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin_user)):
    query = db.query(User)
    
    # If not superuser, filter out superusers
    if not current_user.is_superuser:
        query = query.filter(User.is_superuser == False)
        
    users = query.offset(skip).limit(limit).all()
    return users

@router.post("/", response_model=UserResponse)
def create_user(user_in: UserCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin_user)):
    if db.query(User).filter(User.username == user_in.username).first():
        raise HTTPException(status_code=400, detail="Username already registered")
    
    # Logic for creating admins (is_staff)
    if user_in.is_staff:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Only superuser can create admins")
        # Admins don't need a license
    else:
        # Regular users need a license
        if not user_in.license_key:
             raise HTTPException(status_code=400, detail="License Key required for regular users")
             
        # Check License
        license_obj = db.query(License).filter(License.key == user_in.license_key).first()
        if not license_obj:
            raise HTTPException(status_code=400, detail="Invalid License Key")
        if license_obj.status != "unused":
            raise HTTPException(status_code=400, detail="License Key already used")
    
    hashed_password = get_password_hash(user_in.password)
    db_user = User(
        username=user_in.username,
        hashed_password=hashed_password,
        is_active=True,
        is_superuser=False,
        is_staff=user_in.is_staff or False,
        is_initial_password=True
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    # Bind License if provided (regular user)
    if not user_in.is_staff and user_in.license_key:
        license_obj = db.query(License).filter(License.key == user_in.license_key).first()
        license_obj.status = "active"
        license_obj.bound_user_id = db_user.id
        
        # Update validity
        validity = dict(license_obj.validity)
        validity['startDate'] = datetime.utcnow().isoformat()
        if validity.get('type') == 'usage_time' and validity.get('totalDuration'):
            validity['expiryDate'] = (datetime.utcnow() + timedelta(days=validity['totalDuration'])).isoformat()
        license_obj.validity = validity
        
        db.commit()
        db.refresh(db_user)
        
    return db_user

@router.put("/{user_id}", response_model=UserResponse)
def update_user(user_id: str, user_in: UserUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Prevent regular admins from editing superusers
    if user.is_superuser and not current_user.is_superuser:
         raise HTTPException(status_code=403, detail="Cannot edit superuser")

    if user_in.password:
        user.hashed_password = get_password_hash(user_in.password)
        # If admin resets password, set is_initial_password to True again? 
        # Usually if admin resets it, user must change it again.
        user.is_initial_password = True
    if user_in.is_active is not None:
        user.is_active = user_in.is_active
    if user_in.is_superuser is not None:
        if not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Not allowed")
        user.is_superuser = user_in.is_superuser
    if user_in.is_staff is not None:
        if not current_user.is_superuser:
             raise HTTPException(status_code=403, detail="Not allowed")
        user.is_staff = user_in.is_staff
        
    db.commit()
    db.refresh(user)
    return user

@router.delete("/{user_id}")
def delete_user(user_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_admin_user)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Should we release the license?
    if user.license_binding:
        user.license_binding.status = "unused" # or revoked?
        user.license_binding.bound_user_id = None
        user.license_binding.validity['startDate'] = None
        user.license_binding.validity['expiryDate'] = None
        # Reset validity?
    
    db.delete(user)
    db.commit()
    return {"message": "User deleted"}
