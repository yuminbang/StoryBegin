import sys
import os

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine
from sqlalchemy import text

def add_alias_column():
    with engine.connect() as connection:
        try:
            print("Attempting to add 'alias' column to ai_models table...")
            # Note: This syntax works for PostgreSQL and MySQL. 
            # SQLite supports ADD COLUMN as well in newer versions.
            connection.execute(text("ALTER TABLE ai_models ADD COLUMN alias VARCHAR(100)"))
            connection.commit()
            print("Successfully added 'alias' column.")
        except Exception as e:
            # Check for "column already exists" error to avoid false alarms
            error_str = str(e).lower()
            if "duplicate column" in error_str or "already exists" in error_str:
                print("'alias' column already exists. No changes needed.")
            else:
                print(f"Error adding column: {e}")

if __name__ == "__main__":
    add_alias_column()
