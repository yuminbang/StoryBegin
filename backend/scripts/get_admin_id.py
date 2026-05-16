from app.core.database import SessionLocal
from app.models.user import User

def get_admin_id():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "yujingfeng").first()
        if user:
            print(f"ADMIN_ID={user.id}")
        else:
            print("User not found")
    finally:
        db.close()

if __name__ == "__main__":
    get_admin_id()
