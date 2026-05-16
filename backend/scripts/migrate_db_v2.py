import sys
import os
from sqlalchemy import create_engine, text

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from app.core.config import get_settings

def migrate():
    settings = get_settings()
    print(f"Connecting to DB: {settings.DATABASE_URL}")
    engine = create_engine(settings.DATABASE_URL)
    
    with engine.connect() as conn:
        # Check if column exists
        try:
            # Try to add column directly, if it fails, it might exist
            conn.execute(text("ALTER TABLE ai_models ADD COLUMN category VARCHAR(50) DEFAULT 'text'"))
            conn.commit()
            print("Migration successful.")
        except Exception as e:
            if "Duplicate column name" in str(e) or "duplicate column name" in str(e):
                print("Column 'category' already exists.")
            else:
                print(f"Migration failed: {e}")

if __name__ == "__main__":
    migrate()
