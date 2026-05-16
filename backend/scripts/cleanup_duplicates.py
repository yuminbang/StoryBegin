import sys
import os
from collections import defaultdict

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import SessionLocal
from app.models.admin import SystemConfig
from app.models.user import User

def cleanup():
    db = SessionLocal()
    try:
        # Find admin user
        admin_user = db.query(User).filter(User.username == "yujingfeng").first()
        admin_id = admin_user.id if admin_user else None
        print(f"Admin ID: {admin_id}")

        configs = db.query(SystemConfig).all()
        grouped = defaultdict(list)
        for c in configs:
            grouped[c.key].append(c)
            
        for key, items in grouped.items():
            if len(items) > 1:
                print(f"Resolving duplicates for key: {key}")
                
                # Strategy: 
                # 1. Keep item with admin_id if exists
                # 2. Else keep item with ANY user_id (if mixed with None)
                # 3. Else keep last created/updated
                
                keep_item = None
                
                # Check for admin
                if admin_id:
                    for item in items:
                        if item.user_id == admin_id:
                            keep_item = item
                            break
                
                # Fallback: Pick the first one (or last one)
                if not keep_item:
                    keep_item = items[0]
                
                print(f"  Keeping: ID={keep_item.id}, UserID={keep_item.user_id}, Value={keep_item.value}")
                
                for item in items:
                    if item.id != keep_item.id:
                        print(f"  Deleting: ID={item.id}, UserID={item.user_id}, Value={item.value}")
                        db.delete(item)
        
        db.commit()
        print("Cleanup completed.")
                
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    cleanup()
