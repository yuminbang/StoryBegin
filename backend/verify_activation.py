import os
import sys
from fastapi.testclient import TestClient

# Add backend directory to sys.path
backend_path = os.path.dirname(os.path.abspath(__file__))
sys.path.append(backend_path)

# Mock environment for Desktop Mode
os.environ["IS_DESKTOP"] = "true"
os.environ["DATABASE_URL"] = "sqlite:///./test_desktop.db"

# Import app after setting env vars
from main import app, init_db
from app.core.config import get_settings
from generate_desktop_license import generate_license

def test_activation():
    # Initialize DB for test
    init_db()
    
    with TestClient(app) as client:
        # Generate a valid license
        license_key = generate_license()
        print(f"Generated Key: {license_key}")
        
        # Test Activation
        response = client.post("/api/desktop/activate", json={"license_key": license_key})
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
        
        if response.status_code == 200:
            print("✅ Verification Passed!")
        else:
            print("❌ Verification Failed!")

if __name__ == "__main__":
    test_activation()
