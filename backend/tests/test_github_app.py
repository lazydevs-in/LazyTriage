import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app import github

def _pem():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return key, pem.decode()

def test_app_jwt_and_missing_install_id_fails_closed():
    key, pem = _pem()
    token = github.app_jwt("12345", pem, now=1_700_000_000)
    header = jwt.get_unverified_header(token)
    payload = jwt.decode(token, key.public_key(), algorithms=["RS256"], options={"verify_exp": False})
    assert header["alg"] == "RS256"
    assert payload["iss"] == "12345"
    assert payload["iat"] == 1_700_000_000 - 60
    assert payload["exp"] == 1_700_000_000 + 540

    def refuse(request):
        raise AssertionError(f"GitHub was called: {request.method} {request.url}")

    with pytest.raises(RuntimeError, match="GITHUB_INSTALLATION_ID"):
        github.installation_token("12345", "not-a-key", "  ", transport=httpx.MockTransport(refuse))


def test_app_slug_reads_get_app_and_caches():
    github._app_slug = None
    _, pem = _pem()
    calls = []

    def handler(request):
        calls.append(request.url.path)
        assert request.headers["authorization"].startswith("Bearer ")
        return httpx.Response(200, json={"slug": "lazybot"})

    transport = httpx.MockTransport(handler)
    try:
        assert github.app_slug("12345", pem, transport=transport) == "lazybot"
        assert github.app_slug("999", "not-a-key", transport=transport) == "lazybot"
        assert calls == ["/app"]
    finally:
        github._app_slug = None


def test_list_issues_requests_a_capped_page():
    def handler(request):
        assert request.url.params["per_page"] == "30"
        assert request.url.params["state"] == "all"
        assert request.url.params["sort"] == "created"
        return httpx.Response(200, json=[{"number": 1}, {"number": 2}, {"number": 3}])

    issues = github.list_issues("tok", "o/r", 30, transport=httpx.MockTransport(handler))
    assert [item["number"] for item in issues] == [1, 2, 3]

    def capped(request):
        assert request.url.params["per_page"] == "100"
        return httpx.Response(200, json=[])

    assert github.list_issues("tok", "o/r", 500, transport=httpx.MockTransport(capped)) == []