import sys
import os

# Add backend directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import engine, Base
# Import ALL models to ensure they are registered with Base.metadata
from app.models import (
    user, 
    novel, 
    character, 
    chapter, 
    world, 
    material, 
    technique, 
    author_style,
    relationship,
    admin,
    daily_statistic
)

def recreate_tables():
    print("Dropping all existing tables...")
    Base.metadata.drop_all(bind=engine)
    print("All tables dropped.")
    
    print("Creating tables with fresh schema...")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully.")

if __name__ == "__main__":
    recreate_tables()
