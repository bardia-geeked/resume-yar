def test_signup_and_me(client):
    res = client.post(
        "/api/auth/signup",
        json={"email": "ali@example.com", "password": "secret123"},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "ali@example.com"


def test_login(client):
    client.post("/api/auth/signup", json={"email": "ali@example.com", "password": "secret123"})
    res = client.post("/api/auth/login", json={"email": "ali@example.com", "password": "secret123"})
    assert res.status_code == 200
    assert "access_token" in res.json()


def test_duplicate_signup(client):
    payload = {"email": "ali@example.com", "password": "secret123"}
    client.post("/api/auth/signup", json=payload)
    res = client.post("/api/auth/signup", json=payload)
    assert res.status_code == 409


def test_login_wrong_password(client):
    client.post("/api/auth/signup", json={"email": "ali@example.com", "password": "secret123"})
    res = client.post("/api/auth/login", json={"email": "ali@example.com", "password": "wrongpass"})
    assert res.status_code == 401


def test_me_requires_auth(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
