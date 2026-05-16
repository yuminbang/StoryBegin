from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta, datetime
from typing import Optional, Union, Dict
from app.core.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token, ACCESS_TOKEN_EXPIRE_MINUTES, get_current_active_user, get_public_key, decrypt_password, decrypt_rsa, encrypt_aes
from app.models.user import User, License
from app.schemas.user import UserCreate, Token, UserResponse

router = APIRouter()

import base64

@router.get("/me", response_model=Union[UserResponse, Dict[str, str]])
async def read_users_me(
    x_encrypted_key: Optional[str] = Header(None, alias="X-Encrypted-Key"),
    current_user: User = Depends(get_current_active_user)
):
    if x_encrypted_key:
        try:
            aes_key_b64 = decrypt_rsa(x_encrypted_key)
            # The result from decrypt_rsa is the base64 encoded AES key string (as bytes)
            # We need to decode it to get the raw 32-byte key
            aes_key = base64.b64decode(aes_key_b64)
            
            user_data = UserResponse.model_validate(current_user).model_dump(mode='json')
            encrypted_response = encrypt_aes(user_data, aes_key)
            return {"encrypted_data": encrypted_response}
        except Exception as e:
            print(f"Encryption failed: {e}")
            raise HTTPException(status_code=400, detail="Secure channel establishment failed")
            
    return current_user

@router.get("/public-key")
def get_rsa_public_key():
    return {"public_key": get_public_key()}

@router.post("/login", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # Decrypt password
    password = decrypt_password(form_data.password)
    
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/change-password", response_model=UserResponse)
def change_password(
    password_data: Dict[str, str], 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_active_user)
):
    new_password = password_data.get("new_password")
    if not new_password:
        raise HTTPException(status_code=400, detail="New password required")
        
    # Decrypt if sent encrypted? Assuming frontend encrypts it same way as login
    # But here we might receive it as JSON body.
    # Let's handle decryption if it looks encrypted
    new_password = decrypt_password(new_password)
        
    current_user.hashed_password = get_password_hash(new_password)
    current_user.is_initial_password = False
    db.commit()
    db.refresh(current_user)
    return current_user

@router.post("/register", response_model=UserResponse)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    # Registration is disabled for users. Only admins can create users.
    raise HTTPException(status_code=403, detail="Registration is disabled. Please contact administrator.")
