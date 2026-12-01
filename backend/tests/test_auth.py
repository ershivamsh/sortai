"""Authentication, role enforcement and demo-account tests."""

import uuid


def test_login_demo_collector(client, collector_headers):
    response = client.get("/api/auth/me", headers=collector_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "collector_demo"
    assert body["role"] == "collector"
    assert body["is_demo"] is True
    assert body["collector_profile"]["location_label"] == "Demo Ward, Demo City"


def test_login_wrong_password(client):
    response = client.post(
        "/api/auth/login", json={"username": "collector_demo", "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_rejects_garbage_token(client):
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer abc.def"})
    assert response.status_code == 401


def test_register_recycler_pending_verification(client):
    username = f"recycler_{uuid.uuid4().hex[:8]}"
    response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": "s3cure-pass",
            "display_name": "New Recycler",
            "role": "recycler",
            "company_name": "New Recycler Co",
        },
    )
    assert response.status_code == 201
    assert response.json()["role"] == "recycler"

    login = client.post("/api/auth/login", json={"username": username, "password": "s3cure-pass"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["recycler_profile"]["verification_status"] == "pending"


def test_register_privileged_role_forbidden(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": f"admin_{uuid.uuid4().hex[:6]}",
            "password": "s3cure-pass",
            "display_name": "Sneaky Admin",
            "role": "admin",
        },
    )
    assert response.status_code == 403


def test_register_duplicate_username_conflict(client):
    payload = {
        "username": f"duplicate_{uuid.uuid4().hex[:8]}",
        "password": "s3cure-pass",
        "display_name": "First",
        "role": "collector",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_admin_user_list_role_gated(client, admin_headers, collector_headers):
    ok = client.get("/api/admin/users", headers=admin_headers)
    assert ok.status_code == 200
    usernames = {u["username"] for u in ok.json()}
    assert "collector_demo" in usernames
    demo_users = [u for u in ok.json() if u["username"].endswith("_demo")]
    assert demo_users and all(u["is_demo"] for u in demo_users)

    denied = client.get("/api/admin/users", headers=collector_headers)
    assert denied.status_code == 403
    assert client.get("/api/admin/users").status_code == 401
