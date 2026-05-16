from datetime import datetime, timedelta
from typing import Optional
import jwt
from jwt.exceptions import PyJWTError
import bcrypt
from passlib.context import CryptContext
from fastapi.security import OAuth2PasswordBearer
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.core.config import get_settings
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
import os
import base64
import json

# Patch for passlib with bcrypt >= 4.0.0
if not hasattr(bcrypt, '__about__'):
    class About:
        __version__ = bcrypt.__version__
    bcrypt.__about__ = About()

settings = get_settings()

# Use pbkdf2_sha256 to avoid bcrypt version compatibility issues
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    settings = get_settings()
    
    # Desktop Mode Bypass
    if settings.IS_DESKTOP:
        # Check if license is active
        from app.models import admin
        license_key_item = db.query(admin.SystemConfig).filter(admin.SystemConfig.key == "desktop_license_key").first()
        if not license_key_item:
             # If no license, allow specific routes? Or return a limited user?
             # For simplicity, we return a "guest" user or raising "License Required" is handled in frontend.
             # But the user asked for "no user concept", so we return a default superuser-like object
             pass
        
        # Return a dummy user that has full access
        # Ensure this user exists in DB or create a mock object
        # It is better to query the DB for the default admin user seeded in init_db, or create a specific desktop user
        user = db.query(User).filter(User.username == "desktop_user").first()
        if not user:
             # Create on the fly if missing (should be seeded)
             user = User(
                username="desktop_user",
                hashed_password="nopassword",
                is_active=True,
                is_superuser=True,
                is_staff=True
             )
             db.add(user)
             db.commit()
             db.refresh(user)
        return user

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except PyJWTError:
        raise credentials_exception
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)):
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

async def get_current_admin_user(current_user: User = Depends(get_current_active_user)):
    if not (current_user.is_superuser or current_user.is_staff):
        raise HTTPException(status_code=403, detail="Not enough privileges")
    return current_user

# RSA Keys Management
KEYS_DIR = "keys"
PRIVATE_KEY_PATH = os.path.join(KEYS_DIR, "private.pem")
PUBLIC_KEY_PATH = os.path.join(KEYS_DIR, "public.pem")

def generate_keys():
    if not os.path.exists(KEYS_DIR):
        os.makedirs(KEYS_DIR)
        
    if not os.path.exists(PRIVATE_KEY_PATH) or not os.path.exists(PUBLIC_KEY_PATH):
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        
        pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        with open(PRIVATE_KEY_PATH, 'wb') as f:
            f.write(pem)
            
        public_key = private_key.public_key()
        pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        with open(PUBLIC_KEY_PATH, 'wb') as f:
            f.write(pem)

def get_public_key():
    if not os.path.exists(PUBLIC_KEY_PATH):
        generate_keys()
    with open(PUBLIC_KEY_PATH, "rb") as key_file:
        return key_file.read().decode('utf-8')

def decrypt_password(encrypted_password: str) -> str:
    try:
        # Check if password is not encrypted (heuristic: too short for RSA 2048 or doesn't look like base64)
        if len(encrypted_password) < 100: 
             return encrypted_password
             
        encrypted_data = base64.b64decode(encrypted_password)
        
        if not os.path.exists(PRIVATE_KEY_PATH):
            generate_keys()
            
        with open(PRIVATE_KEY_PATH, "rb") as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(),
                password=None
            )
            
        original_message = private_key.decrypt(
            encrypted_data,
            padding.PKCS1v15()
        )
        return original_message.decode('utf-8')
    except Exception as e:
        print(f"Decryption failed: {e}")
        return encrypted_password

def decrypt_rsa(encrypted_data_b64: str) -> bytes:
    """Decrypts RSA encrypted data (base64) using server private key."""
    try:
        encrypted_data = base64.b64decode(encrypted_data_b64)
        if not os.path.exists(PRIVATE_KEY_PATH):
            generate_keys()
            
        with open(PRIVATE_KEY_PATH, "rb") as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(),
                password=None
            )
            
        return private_key.decrypt(
            encrypted_data,
            padding.PKCS1v15()
        )
    except Exception as e:
        print(f"RSA Decryption failed: {e}")
        raise HTTPException(status_code=400, detail="Encryption error")

def encrypt_aes(data: dict, key: bytes) -> str:
    """Encrypts dict data using AES-CBC."""
    try:
        iv = os.urandom(16)
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
        encryptor = cipher.encryptor()
        
        # Convert data to json string and pad
        plaintext = json.dumps(data).encode('utf-8')
        
        # PKCS7 Padding
        block_size = 16
        pad_len = block_size - (len(plaintext) % block_size)
        plaintext += bytes([pad_len] * pad_len)
        
        ciphertext = encryptor.update(plaintext) + encryptor.finalize()
        
        # Return iv + ciphertext as base64
        return base64.b64encode(iv + ciphertext).decode('utf-8')
    except Exception as e:
        print(f"AES Encryption failed: {e}")
        raise HTTPException(status_code=500, detail="Encryption failed")

def decrypt_aes(encrypted_data_b64: str, key: bytes) -> dict:
    """Decrypts AES-CBC encrypted data."""
    try:
        data = base64.b64decode(encrypted_data_b64)
        iv = data[:16]
        ciphertext = data[16:]
        
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
        decryptor = cipher.decryptor()
        
        padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        
        # Unpad
        pad_len = padded_plaintext[-1]
        plaintext = padded_plaintext[:-pad_len]
        
        return json.loads(plaintext.decode('utf-8'))
    except Exception as e:
        print(f"AES Decryption failed: {e}")
        raise HTTPException(status_code=400, detail="Decryption error")
