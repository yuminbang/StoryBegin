import sys
import os

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine
from sqlalchemy import text

def add_node_dimensions():
    with engine.connect() as connection:
        try:
            print("Adding width and height columns to world_map_nodes table...")
            # Add width column
            connection.execute(text("ALTER TABLE world_map_nodes ADD COLUMN width FLOAT DEFAULT 25.0"))
            # Add height column
            connection.execute(text("ALTER TABLE world_map_nodes ADD COLUMN height FLOAT DEFAULT 25.0"))
            
            connection.commit()
            print("Successfully added width and height columns.")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    add_node_dimensions()
