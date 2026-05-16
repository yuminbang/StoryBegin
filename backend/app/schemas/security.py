from pydantic import BaseModel
from typing import Optional, Dict, Any

class EncryptedPayload(BaseModel):
    encrypted_key: str
    encrypted_data: Optional[str] = None
