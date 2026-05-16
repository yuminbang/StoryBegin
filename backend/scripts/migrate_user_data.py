from sqlalchemy import text
from app.core.database import SessionLocal

def migrate_user_data():
    db = SessionLocal()
    admin_id = "41cae3bd-4b75-4e37-aee6-2abd53befd2e"
    
    tables = ["tags", "ai_models", "prompt_templates", "system_configs"]
    
    try:
        for table in tables:
            print(f"Migrating table {table}...")
            
            # 1. Add user_id column
            try:
                db.execute(text(f"ALTER TABLE {table} ADD COLUMN user_id VARCHAR(36)"))
                db.execute(text(f"CREATE INDEX ix_{table}_user_id ON {table} (user_id)"))
            except Exception as e:
                print(f"Column might already exist in {table}: {e}")

            # 2. Update existing records
            print(f"Updating existing {table} to user_id={admin_id}...")
            result = db.execute(text(f"UPDATE {table} SET user_id = '{admin_id}' WHERE user_id IS NULL"))
            print(f"Updated {result.rowcount} rows in {table}.")
            
            # 3. Handle Constraints (Optional/Complex)
            # For sqlite/mysql simple migration, we might skip complex constraint dropping via raw SQL 
            # unless strictly necessary. SQLAlchemy models will enforce it going forward.
            # However, existing UNIQUE constraints (like on 'name') are now global.
            # ideally we should drop them and add composite unique index (user_id, name).
            # But doing this raw in varied DBs (sqlite vs mysql) is error prone.
            # We will rely on application logic for now, or attempt best effort.
            
        db.commit()
        print("Migration complete.")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    migrate_user_data()
