from fastapi.testclient import TestClient
from app.models.user import User
from app.core.security import get_password_hash

def test_login_access_token(client: TestClient, db):
    # 1. Create a user manually in the DB
    password = "testpassword"
    hashed_password = get_password_hash(password)
    user = User(
        username="testuser",
        hashed_password=hashed_password,
        is_active=True,
        is_superuser=False
    )
    db.add(user)
    db.commit()

    # 2. Try to login
    response = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": password}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

def test_login_wrong_password(client: TestClient, db):
    # 1. Create a user
    password = "testpassword"
    hashed_password = get_password_hash(password)
    user = User(
        username="testuser2",
        hashed_password=hashed_password,
        is_active=True
    )
    db.add(user)
    db.commit()

    # 2. Try to login with wrong password
    response = client.post(
        "/api/auth/login",
        data={"username": "testuser2", "password": "wrongpassword"}
    )
    
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"

def test_read_users_me(client: TestClient, db):
    # 1. Create user
    password = "testpassword"
    hashed_password = get_password_hash(password)
    user = User(
        username="testuser3",
        hashed_password=hashed_password,
        is_active=True
    )
    db.add(user)
    db.commit()

    # 2. Login to get token
    login_response = client.post(
        "/api/auth/login",
        data={"username": "testuser3", "password": password}
    )
    token = login_response.json()["access_token"]

    # 3. Access protected route
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    assert response.json()["username"] == "testuser3"

def test_read_users_me_unauthorized(client: TestClient):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
