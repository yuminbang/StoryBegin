import sys
import os

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine
from sqlalchemy import text

def add_parent_id_column():
    with engine.connect() as connection:
        try:
            print("Adding parent_id column to world_map_nodes table...")
            # Add column
            connection.execute(text("ALTER TABLE world_map_nodes ADD COLUMN parent_id VARCHAR(36) NULL"))
            # Add foreign key constraint
            connection.execute(text("ALTER TABLE world_map_nodes ADD CONSTRAINT fk_world_map_nodes_parent FOREIGN KEY (parent_id) REFERENCES world_map_nodes(id) ON DELETE SET NULL"))
            
            connection.commit()
            print("Successfully added parent_id column.")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    add_parent_id_column()
