from fastapi.testclient import TestClient

def test_create_novel(client: TestClient, auth_headers):
    response = client.post(
        "/api/novels/",
        headers=auth_headers,
        data={
            "title": "My Test Novel",
            "synopsis": "A story about testing",
            "status": "连载中",
            "expected_word_count": 100000
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "My Test Novel"
    assert data["synopsis"] == "A story about testing"
    assert "id" in data

def test_get_novels(client: TestClient, auth_headers):
    # Create a novel first
    client.post(
        "/api/novels/",
        headers=auth_headers,
        data={"title": "Novel 1"}
    )
    client.post(
        "/api/novels/",
        headers=auth_headers,
        data={"title": "Novel 2"}
    )

    response = client.get("/api/novels/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 2
    titles = [n["title"] for n in data]
    assert "Novel 1" in titles
    assert "Novel 2" in titles

def test_get_novel_detail(client: TestClient, auth_headers):
    # Create
    create_res = client.post(
        "/api/novels/",
        headers=auth_headers,
        data={"title": "Detail Test"}
    )
    novel_id = create_res.json()["id"]

    # Get
    response = client.get(f"/api/novels/{novel_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == novel_id
    assert response.json()["title"] == "Detail Test"

def test_update_novel(client: TestClient, auth_headers):
    # Create
    create_res = client.post(
        "/api/novels/",
        headers=auth_headers,
        data={"title": "Original Title"}
    )
    novel_id = create_res.json()["id"]

    # Update
    response = client.put(
        f"/api/novels/{novel_id}",
        headers=auth_headers,
        data={"title": "Updated Title"}
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Title"

    # Verify get
    get_res = client.get(f"/api/novels/{novel_id}", headers=auth_headers)
    assert get_res.json()["title"] == "Updated Title"

def test_delete_novel(client: TestClient, auth_headers):
    # Create
    create_res = client.post(
        "/api/novels/",
        headers=auth_headers,
        data={"title": "To Delete"}
    )
    novel_id = create_res.json()["id"]

    # Delete
    response = client.delete(f"/api/novels/{novel_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["ok"] is True

    # Verify gone
    get_res = client.get(f"/api/novels/{novel_id}", headers=auth_headers)
    assert get_res.status_code == 404
