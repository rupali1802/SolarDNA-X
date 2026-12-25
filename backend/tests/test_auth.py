def test_login_success(client, admin_user):
    resp = client.post("/api/v1/auth/login", json={"email": "admin@test.local", "password": "TestPass123!"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["role"] == "ADMIN"
    assert "access_token" in body


def test_login_wrong_password(client, admin_user):
    resp = client.post("/api/v1/auth/login", json={"email": "admin@test.local", "password": "wrong-password"})
    assert resp.status_code == 401


def test_login_unknown_user_on_empty_database(client):
    resp = client.post("/api/v1/auth/login", json={"email": "nobody@test.local", "password": "whatever123"})
    assert resp.status_code == 401


def test_me_requires_token(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_with_valid_token(client, admin_headers):
    resp = client.get("/api/v1/auth/me", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "admin@test.local"


def test_me_rejects_garbage_token(client):
    resp = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401
