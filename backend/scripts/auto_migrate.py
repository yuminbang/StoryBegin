import sys
import os
import logging
import time
from sqlalchemy import text

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def wait_for_db(max_retries=30, interval=2):
    """Wait for database to be ready"""
    logger.info("Waiting for database connection...")
    for i in range(max_retries):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            logger.info("Database connection established.")
            return True
        except Exception as e:
            logger.warning(f"Database not ready yet (attempt {i+1}/{max_retries}): {e}")
            time.sleep(interval)
    logger.error("Could not connect to database after multiple retries.")
    return False

def run_migration(name, sql_commands):
    """
    Executes a list of SQL commands for a specific migration.
    Handles 'column already exists' errors gracefully.
    """
    logger.info(f"Running migration: {name}")
    with engine.connect() as connection:
        for sql in sql_commands:
            try:
                connection.execute(text(sql))
                connection.commit()
                logger.info(f"  Executed: {sql[:60]}...")
            except Exception as e:
                error_str = str(e).lower()
                if "duplicate column" in error_str or "already exists" in error_str:
                    logger.info(f"  Skipped (already exists): {sql[:60]}...")
                else:
                    logger.error(f"  Error executing {sql[:60]}...: {e}")
                    # We continue even if one fails, as subsequent ones might be independent or fixes
                    # But for critical errors this might be bad. For add column it's fine.

def check_and_add_column(table, column, definition):
    """
    Checks if a column exists, if not adds it.
    This is safer than blind ALTER TABLE.
    """
    with engine.connect() as connection:
        try:
            # Check for MySQL/PostgreSQL/SQLite compatibility
            # This query works for checking columns in most SQL dialects loosely or by exception
            connection.execute(text(f"SELECT {column} FROM {table} LIMIT 1"))
            logger.info(f"Column '{column}' in '{table}' already exists.")
        except Exception:
            logger.info(f"Adding column '{column}' to '{table}'...")
            try:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))
                connection.commit()
                logger.info(f"Successfully added column '{column}'.")
            except Exception as e:
                logger.error(f"Failed to add column: {e}")

def migrate_all():
    if not wait_for_db():
        sys.exit(1)

    # Force recreate tables (Destructive action requested by user)
    # This will drop all tables and recreate them from current models
    logger.warning("!!! FORCE RECREATING DATABASE TABLES (DATA WILL BE LOST) !!!")
    try:
        from scripts.recreate_tables import recreate_tables
        recreate_tables()
        logger.info("Database tables recreated successfully.")
        
        # After recreating tables, we MUST ensure the system default data exists
        # like the admin user 'yujingfeng', otherwise no one can login.
        # This is usually done in main.py on startup, but recreating tables might bypass it
        # if main.py only checks once. Let's explicitly trigger user seeding if possible.
        # However, main.py:create_tables_and_admin handles this.
        # Since uvicorn runs main:app AFTER this script, main.py's startup event should run.
        
    except Exception as e:
        logger.error(f"Failed to recreate tables: {e}")
        # We might want to exit here if recreation fails, as migration below might fail too
        # But let's proceed to migration just in case recreation was partial
    
    logger.info("Starting database auto-migration (just to be safe)...")

    # 1. AI Models: Add 'category' and 'alias'
    check_and_add_column("ai_models", "category", "VARCHAR(50) DEFAULT 'text'")
    check_and_add_column("ai_models", "alias", "VARCHAR(100)")

    # 2. Novels: Add 'outline', 'genres', 'user_id'
    check_and_add_column("novels", "outline", "JSON")
    check_and_add_column("novels", "genres", "JSON")
    check_and_add_column("novels", "user_id", "VARCHAR(36)")
    # Note: We should index user_id if we add it, but for simplicity we skip index creation in auto-script for now
    
    # 3. Chapters: Add 'summary', 'content_hash'
    check_and_add_column("chapters", "summary", "TEXT")
    check_and_add_column("chapters", "content_hash", "VARCHAR(64)")

    # 4. World Map Nodes: Add 'width', 'height', 'parent_id'
    check_and_add_column("world_map_nodes", "width", "FLOAT DEFAULT 25.0")
    check_and_add_column("world_map_nodes", "height", "FLOAT DEFAULT 25.0")
    check_and_add_column("world_map_nodes", "parent_id", "VARCHAR(36)")

    # 5. Tags: Add 'type'
    check_and_add_column("tags", "type", "VARCHAR(20) DEFAULT 'novel'")

    # 6. User ID columns for various tables (Multi-user support)
    tables_needing_user_id = [
        "author_styles", 
        "materials", 
        "techniques", 
        "prompt_templates",
        "tags",
        "system_configs" # SystemConfig might need special handling if PK issue not fixed
    ]
    
    for table in tables_needing_user_id:
        check_and_add_column(table, "user_id", "VARCHAR(36)")
    
    # 7. Fix System Configs Table (Separate handling for PK change)
    # We call the specialized script logic if needed, but for simplicity let's just ensure it runs safely
    # Check if 'id' column exists in system_configs, if not, it's the old schema
    try:
        with engine.connect() as connection:
            try:
                connection.execute(text("SELECT id FROM system_configs LIMIT 1"))
                logger.info("system_configs table already has 'id' column.")
            except Exception:
                logger.info("system_configs table needs migration (missing 'id' PK). Running fix_system_configs...")
                # Import here to avoid circular imports if any, or just call the function
                from scripts.fix_system_configs import fix_system_configs_pk
                try:
                    fix_system_configs_pk()
                except Exception as e:
                    logger.error(f"Failed to fix system_configs: {e}")
    except Exception as e:
        logger.error(f"Error checking system_configs: {e}")

    logger.info("Database auto-migration completed.")

if __name__ == "__main__":
    migrate_all()
