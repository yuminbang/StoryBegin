import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "story_begin.db")

def add_column():
    print(f"Connecting to {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("ALTER TABLE writing_tasks ADD COLUMN title VARCHAR(200)")
        print("Column 'title' added successfully.")
    except sqlite3.OperationalError as e:
        print(f"Error (maybe column exists): {e}")
        
    conn.commit()
    conn.close()

if __name__ == "__main__":
    add_column()