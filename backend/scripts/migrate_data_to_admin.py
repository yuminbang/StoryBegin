
import sys
import os

# Add parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.user import User
from app.models.author_style import AuthorStyle
from app.models.material import Material
from app.models.technique import Technique
from sqlalchemy import or_

def migrate_data(username):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if not user:
            print(f"User '{username}' not found!")
            return

        user_id = user.id
        print(f"Migrating data to user: {username} (ID: {user_id})")

        # 1. Author Styles
        styles = db.query(AuthorStyle).filter(or_(AuthorStyle.user_id == None, AuthorStyle.user_id == "")).all()
        print(f"Found {len(styles)} styles to migrate.")
        for style in styles:
            style.user_id = user_id
        
        # 2. Materials
        materials = db.query(Material).filter(or_(Material.user_id == None, Material.user_id == "")).all()
        print(f"Found {len(materials)} materials to migrate.")
        for material in materials:
            material.user_id = user_id

        # 3. Techniques
        techniques = db.query(Technique).filter(or_(Technique.user_id == None, Technique.user_id == "")).all()
        print(f"Found {len(techniques)} techniques to migrate.")
        for technique in techniques:
            technique.user_id = user_id

        db.commit()
        print("Migration completed successfully.")

    except Exception as e:
        print(f"An error occurred: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    # Correcting the typo from user input 'yujingfneg' to 'yujingfeng' based on existing user list
    target_user = "yujingfeng" 
    migrate_data(target_user)
