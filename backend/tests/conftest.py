import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import MagicMock, AsyncMock
import os
import sys

# Add backend to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Mock init_db and scheduler before importing app
import main
main.init_db = MagicMock()
main.summary_scheduler.start = AsyncMock()

from app.core.database import Base, get_db
from main import app

# Setup Test DB
# Use SQLite in-memory database for speed and isolation
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def db():
    """
    Creates a fresh database for each test.
    """
    # Create tables
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        # Drop tables to ensure clean state for next test
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db):
    """
    TestClient with overridden database dependency.
    """
    def override_get_db():
        try:
            yield db
        finally:
            pass 
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

@pytest.fixture(scope="function")
def auth_headers(client, db):
    """
    Creates a user, logs in, and returns the auth headers.
    """
    from app.models.user import User
    from app.core.security import get_password_hash
    
    password = "testpassword"
    username = "testuser_auth"
    
    user = User(
        username=username,
        hashed_password=get_password_hash(password),
        is_active=True
    )
    db.add(user)
    db.commit()
    
    # Login
    response = client.post(
        "/api/auth/login",
        data={"username": username, "password": password}
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
