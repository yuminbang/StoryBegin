import jwt
import datetime
from app.core.config import get_settings

def generate_license(modules=["novel", "character"], days=365):
    settings = get_settings()
    secret_key = settings.DESKTOP_SECRET_KEY
    
    payload = {
        "sub": "desktop_user",
        "modules": modules,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(days=days),
        "iat": datetime.datetime.utcnow()
    }
    
    token = jwt.encode(payload, secret_key, algorithm="HS256")
    return token

if __name__ == "__main__":
    print("Generating Desktop License...")
    token = generate_license()
    print("\nLicense Key:\n")
    print(token)
    print("\nCopy this key to the desktop app activation screen.")
