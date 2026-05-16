import os
import sys
import uvicorn
from pathlib import Path

# Set environment variables for Desktop Mode BEFORE importing app
os.environ["IS_DESKTOP"] = "true"

# Determine data directory
if getattr(sys, 'frozen', False):
    # Running as compiled exe
    application_path = Path(sys.executable).parent
else:
    # Running from source
    application_path = Path(__file__).parent.parent

# Set SQLite Database Path
# Use user's home directory to ensure write permissions
data_dir = Path.home() / ".storybegin"
data_dir.mkdir(exist_ok=True)
db_path = data_dir / "storybegin_desktop.db"
os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"

# Now import the FastAPI app
from main import app

if __name__ == "__main__":
    # In desktop mode, we want to run on a specific port, e.g., 8000
    # and bind to localhost only
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
