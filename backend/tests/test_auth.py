from fastapi.testclient import TestClient

from app import auth, main

COOKIE = "__Secure-neon-auth.session_token=opaque"

class _Response:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        return self._body

def test_auth_boundary(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    client = TestClient(main.app)

    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/me").status_code == 401
    assert client.post("/webhook", content=b"{}").status_code == 401

    def no_session(url, headers, timeout):
        assert url == "https://auth.example.test/neondb/auth/get-session"
        assert headers["cookie"] == COOKIE
        return _Response(200, None)

    monkeypatch.setattr(auth.httpx, "get", no_session)
    assert client.get("/api/me", headers={"cookie": COOKIE}).status_code == 401

    def allowed(url, headers, timeout):
        return _Response(200, {"session": {"id": "s"}, "user": {"id": "u1", "email": "admin@example.com"}})

    monkeypatch.setattr(auth.httpx, "get", allowed)
    assert client.get("/api/me", headers={"cookie": COOKIE}).json() == {"user": "admin@example.com"}

    def stranger(url, headers, timeout):
        return _Response(200, {"session": {"id": "s"}, "user": {"id": "u2", "email": "stranger@example.com"}})

    monkeypatch.setattr(auth.httpx, "get", stranger)
    denied = client.get("/api/overview", headers={"cookie": COOKIE})
    assert denied.status_code == 403
    assert denied.json()["detail"] == "not allowed"