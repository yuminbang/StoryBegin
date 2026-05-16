import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine
from sqlalchemy import text

def add_chapter_summary_columns():
    with engine.connect() as connection:
        try:
            print("Adding summary and content_hash columns to chapters table...")
            # Check if columns exist first to avoid error if re-running (optional but good practice, though simple try-catch works too)
            # We'll just try to add and catch specific error or just let it fail if exists.
            # But "Error: (1060, "Duplicate column name 'summary'")" is common.
            
            try:
                connection.execute(text("ALTER TABLE chapters ADD COLUMN summary TEXT NULL"))
                print("Added summary column.")
            except Exception as e:
                print(f"Could not add summary column (might exist): {e}")

            try:
                connection.execute(text("ALTER TABLE chapters ADD COLUMN content_hash VARCHAR(64) NULL"))
                print("Added content_hash column.")
            except Exception as e:
                print(f"Could not add content_hash column (might exist): {e}")
            
            connection.commit()
            print("Finished schema update.")
        except Exception as e:
            print(f"Fatal Error: {e}")

if __name__ == "__main__":
    add_chapter_summary_columns()
