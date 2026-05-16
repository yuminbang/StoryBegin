import os
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.user import User
from app.core.security import verify_password, get_password_hash

def verify_admin():
    admin_username = os.getenv("STORYBEGIN_ADMIN_USERNAME", "admin")
    admin_password = os.getenv("STORYBEGIN_ADMIN_PASSWORD")
    if not admin_password:
        print("❌ STORYBEGIN_ADMIN_PASSWORD is not set.")
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == admin_username).first()
        if not user:
            print(f"❌ User '{admin_username}' NOT found in database!")
            # Attempt to create if missing (though main.py should have done it)
            print("   Attempting to create user...")
            new_user = User(
                username=admin_username,
                hashed_password=get_password_hash(admin_password),
                is_active=True,
                is_superuser=True
            )
            db.add(new_user)
            db.commit()
            print(f"✅ User '{admin_username}' created.")
            return

        print(f"✅ User '{admin_username}' found. ID: {user.id}")
        print(f"   Is Active: {user.is_active}")
        print(f"   Is Superuser: {user.is_superuser}")
        
        # Test password
        is_valid = verify_password(admin_password, user.hashed_password)
        if is_valid:
            print("✅ Admin password is CORRECT.")
        else:
            print("❌ Admin password is INCORRECT.")
            print(f"   Stored Hash: {user.hashed_password}")
            # Reset password
            print("   Resetting password...")
            user.hashed_password = get_password_hash(admin_password)
            db.commit()
            print("✅ Admin password reset.")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    verify_admin()
