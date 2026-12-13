import pytest
from fastapi.testclient import TestClient

from app import auth, main
from app.auth import hash_password, verify_password
from conftest import TEST_PASSWORD


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    auth._fails.clear()
    yield TestClient(main.app)  # no "with": no DB or models needed
    auth._fails.clear()


def login(client, password=TEST_PASSWORD, username="admin"):
    return client.post("/api/login", json={"username": username, "password": password})


def test_hash_round_trip():
    stored = hash_password("a-long-password")
    assert verify_password("a-long-password", stored)
    assert not verify_password("wrong-password", stored)
    assert not verify_password("anything", "not-a-hash")


def test_me_requires_login(client):
    assert client.get("/api/me").status_code == 401


def test_login_sets_cookie_and_me_works(client):
    r = login(client)
    assert r.status_code == 200
    assert "httponly" in r.headers["set-cookie"].lower()
    assert client.get("/api/me").json() == {"user": "admin"}


def test_wrong_password_and_tampered_cookie_are_rejected(client):
    assert login(client, password="wrong-password").status_code == 401
    client.cookies.set(auth.COOKIE, "forged.value.here")
    assert client.get("/api/me").status_code == 401


def test_logout_ends_session(client):
    login(client)
    client.post("/api/logout")
    assert client.get("/api/me").status_code == 401


def test_lockout_after_five_failures(client):
    for _ in range(5):
        assert login(client, password="wrong-password").status_code == 401
    assert login(client).status_code == 429  

def test_expired_cookie_is_rejected(client, monkeypatch):
    login(client)
    monkeypatch.setattr(auth, "MAX_AGE", -1)
    assert client.get("/api/me").status_code == 401

def test_signed_cookie_for_another_user_is_rejected(client):
    client.cookies.set(auth.COOKIE, auth._serializer().dumps({"user": "mallory"}))
    assert client.get("/api/me").status_code == 401

def test_lockout_window_expires(client):
    auth._fails["203.0.113.5"].extend([0.0] * auth.MAX_FAILS)
    assert auth._too_many_failures("203.0.113.5", 10.0)
    assert not auth._too_many_failures("203.0.113.5", auth.WINDOW + 1.0)