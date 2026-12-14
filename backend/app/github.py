import httpx

API = "https://api.github.com"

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