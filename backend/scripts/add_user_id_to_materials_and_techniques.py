
import sys
import os

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, engine
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError, OperationalError

def add_columns():
    with engine.connect() as connection:
        # Materials
        try:
            print("Attempting to add user_id column to materials table...")
            connection.execute(text("ALTER TABLE materials ADD COLUMN user_id VARCHAR(36)"))
            print("Column added to materials.")
        except (ProgrammingError, OperationalError) as e:
            if "Duplicate column name" in str(e):
                print("user_id column already exists in materials.")
            else:
                print(f"Error adding column to materials: {e}")

        try:
            print("Attempting to add index to materials...")
            connection.execute(text("CREATE INDEX ix_materials_user_id ON materials (user_id)"))
            print("Index added to materials.")
        except (ProgrammingError, OperationalError) as e:
            if "Duplicate key name" in str(e) or "already exists" in str(e):
                 print("Index already exists in materials.")
            else:
                print(f"Error adding index to materials: {e}")

        # Techniques
        try:
            print("Attempting to add user_id column to techniques table...")
            connection.execute(text("ALTER TABLE techniques ADD COLUMN user_id VARCHAR(36)"))
            print("Column added to techniques.")
        except (ProgrammingError, OperationalError) as e:
            if "Duplicate column name" in str(e):
                print("user_id column already exists in techniques.")
            else:
                print(f"Error adding column to techniques: {e}")

        try:
            print("Attempting to add index to techniques...")
            connection.execute(text("CREATE INDEX ix_techniques_user_id ON techniques (user_id)"))
            print("Index added to techniques.")
        except (ProgrammingError, OperationalError) as e:
            if "Duplicate key name" in str(e) or "already exists" in str(e):
                 print("Index already exists in techniques.")
            else:
                print(f"Error adding index to techniques: {e}")

if __name__ == "__main__":
    add_columns()
