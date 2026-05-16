import sys
import os

# Add backend directory to path
backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(backend_path)

from sqlalchemy import text
from app.core.database import engine, Base
from app.models.novel import Novel
from app.models.chapter import Chapter
from app.models.agent_workflow import WritingTask, AgentProfile

def fix_schema():
    print("Dropping 'writing_tasks' and 'agent_profiles' tables...")
    try:
        with engine.connect() as connection:
            connection.execute(text("DROP TABLE IF EXISTS writing_tasks"))
            connection.execute(text("DROP TABLE IF EXISTS agent_profiles"))
            connection.commit()
        print("Dropped tables successfully.")
    except Exception as e:
        print(f"Error dropping tables: {e}")

    print("Re-creating tables...")
    try:
        # Re-create tables
        Base.metadata.create_all(bind=engine)
        print("Re-created tables successfully.")
    except Exception as e:
        print(f"Error re-creating tables: {e}")

if __name__ == "__main__":
    fix_schema()
