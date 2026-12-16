import argparse
import hashlib
import hmac
import json
import sys
import urllib.request
import urllib.error

from datetime import datetime, timezone
from pathlib import Path
from dotenv import dotenv_values

REPO = "lazydevs-in/LazyTriage"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _api_port() -> str:
    raw = (dotenv_values(ENV_FILE).get("API_PORT") or "8000").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= 65535:
        sys.exit("API_PORT must be a port from 1 to 65535")
    return raw


URL = f"http://127.0.0.1:{_api_port()}/webhook"


def read_secret():
    secret = dotenv_values(ENV_FILE).get("GITHUB_WEBHOOK_SECRET")
    if not secret:
        sys.exit("GITHUB_WEBHOOK_SECRET is missing from .env")
    return secret

def main():
    p = argparse.ArgumentParser()
    p.add_argument("number", type=int)
    p.add_argument("--action", default="opened")
    p.add_argument("--title", default="App crashes when clicking save")
    p.add_argument("--label")
    a = p.parse_args()

    payload = {
        "action": a.action,
        "repository": {"full_name": REPO},
        "issue": {
            "number": a.number,
            "title": a.title,
            "body": "Stack trace attached",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    }

    if a.label:
        payload["label"] = {"name": a.label}

    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(
        read_secret().encode(), body, hashlib.sha256
    ).hexdigest()

    req = urllib.request.Request(URL, data=body, headers={
        "X-GitHub-Event": "issues",
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    })

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({})
    )

    try:
        with opener.open(req, timeout=10) as r:
            print(r.status, r.read().decode())
    except urllib.error.HTTPError as e:
        print(e.code, e.read().decode())
    except urllib.error.URLError as e:
        sys.exit(f"Backend not reachable at {URL} ({e.reason}). Is uvicorn running?")

if __name__ == "__main__":
    main()