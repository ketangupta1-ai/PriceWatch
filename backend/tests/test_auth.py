from conftest import PASSWORD, URL, new_client, register

from app.config import Settings
from app.main import create_app


def test_users_cannot_touch_each_others_products(app, client, outbox):
    pid = client.post("/api/products", json={"url": URL, "selector": ".price"}).json()["id"]
    other = register(app, outbox, "other@example.com")
    assert other.get("/api/products").json() == []
    assert other.get(f"/api/products/{pid}").status_code == 404
    assert other.patch(f"/api/products/{pid}", json={"target": "1"}).status_code == 404
    assert other.delete(f"/api/products/{pid}").status_code == 404
    assert other.post(f"/api/products/{pid}/check").status_code == 404


def test_login_logout(app, client):
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    wrong = {"email": "me@example.com", "password": "nope"}
    assert client.post("/api/auth/login", json=wrong).status_code == 401
    right = {"email": "ME@example.com", "password": PASSWORD}
    assert client.post("/api/auth/login", json=right).status_code == 200
    assert client.get("/api/auth/me").json()["verified"] is True


def test_login_is_rate_limited(app, client):
    body = {"email": "me@example.com", "password": "nope"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(9)]
    assert codes[-1] == 429


def test_password_reset_ends_old_sessions(app, client, outbox):
    visitor = new_client(app)
    assert visitor.post("/api/auth/forgot", json={"email": "me@example.com"}).status_code == 200
    token = outbox[-1][2].split("token=")[1].split()[0]
    body = {"token": token, "password": "a-brand-new-password"}
    assert visitor.post("/api/auth/reset", json=body).status_code == 200
    assert visitor.post("/api/auth/reset", json=body).status_code == 400  # single use
    assert client.get("/api/auth/me").status_code == 401


def test_weak_password_duplicate_and_missing_header(app, client):
    short = {"email": "new@example.com", "password": "short"}
    assert client.post("/api/auth/register", json=short).status_code == 422
    again = {"email": "me@example.com", "password": PASSWORD}
    assert new_client(app).post("/api/auth/register", json=again).status_code == 409
    response = client.post("/api/auth/logout", headers={"X-Requested-With": ""})
    assert response.status_code == 403
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_first_start_creates_the_database_folder(tmp_path):
    path = tmp_path / "new" / "folder" / "app.db"
    create_app(Settings(_env_file=None, database_url=f"sqlite:///{path.as_posix()}", run_scheduler=False))
    assert path.is_file()
