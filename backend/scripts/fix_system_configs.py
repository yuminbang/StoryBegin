import sys
import os

# Ensure backend path is in sys.path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy import text
from app.core.database import SessionLocal
import uuid

def fix_system_configs_pk():
    db = SessionLocal()
    try:
        print("Recreating system_configs table with proper PK...")
        
        # 1. Rename old table
        try:
            db.execute(text("ALTER TABLE system_configs RENAME TO system_configs_old"))
        except Exception as e:
            print(f"Table might not exist or already renamed: {e}")

        # 2. Create new table
        # Note: syntax might vary slightly between SQLite/MySQL but standard SQL mostly works
        # Assuming MySQL or SQLite
        create_sql = """
        CREATE TABLE system_configs (
            id VARCHAR(36) PRIMARY KEY,
            user_id VARCHAR(36),
            `key` VARCHAR(100),
            value VARCHAR(255) NOT NULL,
            description VARCHAR(255),
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
        db.execute(text(create_sql))
        db.execute(text("CREATE INDEX ix_system_configs_user_id ON system_configs (user_id)"))
        db.execute(text("CREATE INDEX ix_system_configs_key ON system_configs (`key`)")) # escaped key

        # 3. Copy data
        # We need to generate UUIDs for existing rows.
        # SQLite doesn't have UUID() function easily available in all versions, 
        # so let's read and insert in python.
        
        rows = db.execute(text("SELECT * FROM system_configs_old")).fetchall()
        print(f"Migrating {len(rows)} config rows...")
        
        for row in rows:
            # row is tuple-like. Map columns based on old schema: key, value, description, updated_at, user_id
            # We assume user_id was added in previous migration.
            # We need to map by name if possible, or index.
            # Old schema: key(0), value(1), description(2), updated_at(3), user_id(4) (appended)
            
            # Use mappings() to be safe if available in this sqlalchemy version, else index
            # row._mapping['key']
            
            # Let's try to construct insert
            new_id = str(uuid.uuid4())
            # Use parameter binding
            # Check if user_id exists in row, otherwise use None or default
            user_id_val = getattr(row, 'user_id', None)
            
            db.execute(
                text("INSERT INTO system_configs (id, user_id, `key`, value, description, updated_at) VALUES (:id, :user_id, :key, :value, :description, :updated_at)"),
                {
                    "id": new_id,
                    "user_id": user_id_val,
                    "key": row.key,
                    "value": row.value,
                    "description": row.description,
                    "updated_at": row.updated_at
                }
            )

        # 4. Drop old table
        db.execute(text("DROP TABLE system_configs_old"))
        
        db.commit()
        print("System Configs table fixed.")
        
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    fix_system_configs_pk()
