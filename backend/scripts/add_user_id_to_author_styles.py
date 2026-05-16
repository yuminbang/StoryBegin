
import sys
import os

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError, OperationalError

def add_column():
    with engine.connect() as connection:
        try:
            print("Attempting to add user_id column to author_styles table...")
            connection.execute(text("ALTER TABLE author_styles ADD COLUMN user_id VARCHAR(36)"))
            print("Column added.")
        except (ProgrammingError, OperationalError) as e:
            if "Duplicate column name" in str(e):
                print("user_id column already exists.")
            else:
                print(f"Error adding column: {e}")

        try:
            print("Attempting to add index...")
            connection.execute(text("CREATE INDEX ix_author_styles_user_id ON author_styles (user_id)"))
            print("Index added.")
        except (ProgrammingError, OperationalError) as e:
            if "Duplicate key name" in str(e) or "already exists" in str(e):
                 print("Index already exists.")
            else:
                print(f"Error adding index: {e}")

if __name__ == "__main__":
    add_column()
