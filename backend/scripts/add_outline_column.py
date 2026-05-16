import sys
import os

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine
from sqlalchemy import text

def add_outline_column():
    with engine.connect() as connection:
        try:
            print("Adding outline column to novels table...")
            connection.execute(text("ALTER TABLE novels ADD COLUMN outline JSON"))
            
            connection.commit()
            print("Successfully added outline column.")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    add_outline_column()
