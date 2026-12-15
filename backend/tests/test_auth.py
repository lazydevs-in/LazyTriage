from fastapi.testclient import TestClient

from app import auth, main

COOKIE = "__Secure-neon-auth.session_token=opaque"


class _Response:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        return self._body


def _route(session_body, accounts):
    def get(url, headers, timeout):
        assert headers["cookie"] == COOKIE
        if url.endswith("/get-session"):
            return _Response(200, session_body)
        if url.endswith("/list-accounts"):
            return _Response(200, accounts)
        raise AssertionError(url)

    return get


def test_auth_boundary(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    client = TestClient(main.app)

    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/me").status_code == 401
    assert client.post("/webhook", content=b"{}").status_code == 401

    monkeypatch.setattr(auth.httpx, "get", _route(None, []))
    assert client.get("/api/me", headers={"cookie": COOKIE}).status_code == 401

    github = [{"id": "acc_github", "providerId": "github"}]
    monkeypatch.setattr(
        auth.httpx, "get",
        _route({"session": {"id": "s"}, "user": {"id": "u1", "email": "admin@example.com"}}, github),
    )
    assert client.get("/api/me", headers={"cookie": COOKIE}).json() == {"user": "admin@example.com"}

    monkeypatch.setattr(
        auth.httpx, "get",
        _route({"session": {"id": "s"}, "user": {"id": "u2", "email": "stranger@example.com"}}, github),
    )
    opened = client.get("/api/me", headers={"cookie": COOKIE})
    assert opened.status_code == 200
    assert opened.json() == {"user": "stranger@example.com"}


def test_email_session_is_rejected(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    monkeypatch.setattr(
        auth.httpx, "get",
        _route(
            {"session": {"id": "s"}, "user": {"id": "u", "email": "old@example.com"}},
            [{"id": "acc_pw", "providerId": "credential"}],
        ),
    )
    client = TestClient(main.app)
    response = client.get("/api/me", headers={"cookie": COOKIE})
    assert response.status_code == 401
    assert response.json()["detail"] == "github login required"


def test_repos_use_the_github_account_id(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    from app import github

    monkeypatch.setattr(github, "app_slug", lambda *args, **kwargs: "lazybot")
    monkeypatch.setattr(github, "list_admin_repos", lambda token: [])
    seen = {}

    def post(url, headers, json, timeout):
        seen["json"] = json
        seen["origin"] = headers.get("origin")
        assert url.endswith("/get-access-token")
        return _Response(200, {"accessToken": "gho_test"})

    monkeypatch.setattr(
        auth.httpx, "get",
        _route(
            {"session": {"id": "s"}, "user": {"id": "u", "email": "dev@example.com"}},
            [{"id": "acc_github", "providerId": "github"}],
        ),
    )
    monkeypatch.setattr(auth.httpx, "post", post)
    client = TestClient(main.app)
    response = client.get("/api/github/repos", headers={"cookie": COOKIE})
    assert response.status_code == 200
    assert response.json() == []
    assert seen["json"] == {"accountId": "acc_github"}
    assert seen["origin"] == "http://127.0.0.1:3000"
    forwarded = client.get(
        "/api/github/repos",
        headers={"cookie": COOKIE, "origin": "http://localhost:3000"},
    )
    assert forwarded.status_code == 200
    assert seen["origin"] == "http://localhost:3000"


def test_github_token_lookup_failure_is_not_a_login_bounce(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    from app import github

    monkeypatch.setattr(github, "app_slug", lambda *args, **kwargs: "lazybot")

    def post(url, headers, json, timeout):
        assert json == {"accountId": "acc_github"}
        assert headers.get("origin") == "http://127.0.0.1:3000"
        return _Response(400, {"code": "ACCESS_TOKEN_NOT_FOUND", "message": "Access token not found"})

    monkeypatch.setattr(
        auth.httpx, "get",
        _route(
            {"session": {"id": "s"}, "user": {"id": "u", "email": "dev@example.com"}},
            [{"id": "acc_github", "providerId": "github"}],
        ),
    )
    monkeypatch.setattr(auth.httpx, "post", post)
    client = TestClient(main.app)
    response = client.get("/api/github/repos", headers={"cookie": COOKIE})
    assert response.status_code == 502
    assert response.json()["detail"] == "could not read the GitHub login"
