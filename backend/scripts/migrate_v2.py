import sys
import os

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine
from sqlalchemy import text

def migrate_v2():
    with engine.connect() as connection:
        # 1. Add type column to tags if not exists
        try:
            print("Checking tags table...")
            # Simple check by trying to select it, if fails, add it
            try:
                connection.execute(text("SELECT type FROM tags LIMIT 1"))
                print("Column 'type' already exists in tags.")
            except:
                print("Adding 'type' column to tags table...")
                connection.execute(text("ALTER TABLE tags ADD COLUMN type VARCHAR(20) DEFAULT 'novel'"))
        except Exception as e:
            print(f"Error updating tags table: {e}")

        # 2. Drop materials table to recreate it with new schema
        try:
            print("Dropping materials table to reset schema...")
            connection.execute(text("DROP TABLE IF EXISTS materials"))
            print("Materials table dropped.")
        except Exception as e:
            print(f"Error dropping materials table: {e}")
            
        connection.commit()

if __name__ == "__main__":
    migrate_v2()
