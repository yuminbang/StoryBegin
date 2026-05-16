import sys
import os

# Add backend directory to path
backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(backend_path)

from app.core.database import SessionLocal
from app.models.admin import AIModel

def check_models():
    db = SessionLocal()
    try:
        models = db.query(AIModel).all()
        print(f"Total models: {len(models)}")
        for m in models:
            print(f"- Name: {m.name}, Active: {m.is_active}, User: {m.user_id}, API Key: {m.api_key[:5] if m.api_key else 'None'}...")
            
        active_model = db.query(AIModel).filter(AIModel.is_active == True).first()
        if active_model:
            print(f"\nFound active model: {active_model.name}")
        else:
            print("\nNo active model found in database!")
            
    finally:
        db.close()

if __name__ == "__main__":
    check_models()
