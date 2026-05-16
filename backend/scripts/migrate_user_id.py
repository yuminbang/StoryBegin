from sqlalchemy import text
from app.core.database import SessionLocal

def migrate_db():
    db = SessionLocal()
    try:
        # 1. Add column
        print("Adding user_id column...")
        try:
            db.execute(text("ALTER TABLE novels ADD COLUMN user_id VARCHAR(36)"))
            db.execute(text("CREATE INDEX ix_novels_user_id ON novels (user_id)"))
        except Exception as e:
            print(f"Column might already exist: {e}")

        # 2. Update existing records
        admin_id = "41cae3bd-4b75-4e37-aee6-2abd53befd2e"
        print(f"Updating existing novels to user_id={admin_id}...")
        result = db.execute(text(f"UPDATE novels SET user_id = '{admin_id}' WHERE user_id IS NULL"))
        print(f"Updated {result.rowcount} rows.")
        
        db.commit()
        print("Migration complete.")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    migrate_db()
