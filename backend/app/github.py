import threading
import time
from urllib.parse import quote

import httpx
import jwt

API = "https://api.github.com"
_app_slug: str | None = None
_slug_lock = threading.Lock()

def app_jwt(app_id: str, private_key_pem: str, now: int | None = None) -> str:
    if not str(app_id).strip():
        raise RuntimeError("GITHUB_APP_ID is required")
    issued = int(time.time()) if now is None else int(now)
    payload = {"iat": issued - 60, "exp": issued + 540, "iss": str(app_id).strip()}
    try:
        token = jwt.encode(payload, private_key_pem, algorithm="RS256")
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise RuntimeError("could not sign the GitHub App JWT") from exc
    return token

def _app_headers(assertion: str) -> dict:
    return {
        "Authorization": f"Bearer {assertion}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "lazybot",
    }


def app_slug(app_id: str, private_key_pem: str, transport: httpx.BaseTransport | None = None) -> str:
    global _app_slug
    if _app_slug:
        return _app_slug
    with _slug_lock:
        if _app_slug:
            return _app_slug
        assertion = app_jwt(app_id, private_key_pem)
        with httpx.Client(base_url=API, timeout=10, transport=transport, headers=_app_headers(assertion)) as client:
            response = client.get("/app")
            response.raise_for_status()
            body = response.json()
        slug = body.get("slug") if isinstance(body, dict) else None
        if not isinstance(slug, str) or not slug.strip():
            raise RuntimeError("GitHub app response had no slug")
        _app_slug = slug.strip()
        return _app_slug


def installation_token(app_id: str, private_key_pem: str, installation_id: str, transport: httpx.BaseTransport | None = None) -> str:
    if not str(installation_id).strip():
        raise RuntimeError("GITHUB_INSTALLATION_ID is required")
    assertion = app_jwt(app_id, private_key_pem)
    with httpx.Client(base_url=API, timeout=10, transport=transport, headers=_app_headers(assertion)) as client:
        response = client.post(f"/app/installations/{str(installation_id).strip()}/access_tokens")
        response.raise_for_status()
        body = response.json()
    token = body.get("token") if isinstance(body, dict) else None
    if not isinstance(token, str) or not token:
        raise RuntimeError("GitHub installation token response had no token")
    return token

def list_issues(token: str, repo: str, limit: int, transport: httpx.BaseTransport | None = None) -> list:
    cap = max(1, min(int(limit), 100))
    with make_client(token, transport=transport) as client:
        response = client.get(f"/repos/{repo}/issues", params={
            "state": "all",
            "per_page": cap,
            "sort": "created",
            "direction": "desc",
        })
        response.raise_for_status()
        body = response.json()
    if not isinstance(body, list):
        return []
    return body[:cap]


def install_url(slug: str, owner_id: int, repo_id: int, repo: str) -> str:
    return (
        f"https://github.com/apps/{slug}/installations/new/permissions"
        f"?target_id={owner_id}&repository_ids[]={repo_id}&state={quote(repo, safe='')}"
    )

def list_admin_repos(token: str, transport: httpx.BaseTransport | None = None) -> list[dict]:
    found = []
    with make_client(token, transport=transport) as client:
        for page in range(1, 4):
            response = client.get("/user/repos", params={
                "per_page": 100,
                "page": page,
                "affiliation": "owner,organization_member",
            })
            response.raise_for_status()
            batch = response.json()
            if not isinstance(batch, list) or not batch:
                break
            for repo in batch:
                permissions = repo.get("permissions") or {}
                owner = repo.get("owner") or {}
                if permissions.get("admin") and repo.get("full_name") and repo.get("id") and owner.get("id"):
                    found.append({
                        "full_name": repo["full_name"],
                        "id": repo["id"],
                        "owner_id": owner["id"],
                    })
            if len(batch) < 100:
                break
    return found

def make_client(token: str, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        base_url=API,
        timeout=10,
        transport=transport,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "lazybot",
        },
    )

def add_labels(client: httpx.Client, repo: str, number: int, labels: list[str]) -> None:
    client.post(f"/repos/{repo}/issues/{number}/labels", json={"labels": labels}).raise_for_status()

def set_issue_type(client: httpx.Client, repo: str, number: int, issue_type: str) -> None:
    client.patch(f"/repos/{repo}/issues/{number}", json={"type": issue_type}).raise_for_status()

def post_comment(client: httpx.Client, repo: str, number: int, body: str) -> None:
    client.post(f"/repos/{repo}/issues/{number}/comments", json={"body": body}).raise_for_status()