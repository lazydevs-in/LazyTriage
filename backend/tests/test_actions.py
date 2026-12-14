import json

import httpx
import pytest

from app import github
from app.actions import NEEDS_TRIAGE, plan_actions
from app.duplicates import Duplicate
from app.pipeline import TriageResult
from app.predict import Prediction, Triage

def result(confident=True, team=None, dups=()):
    t = Triage(
        text="x", embedding=None,
        type=Prediction("feature_request", 0.93 if confident else 0.4, confident),
        severity=Prediction("medium", 0.8, True),
        team=team, team_score=1.0 if team else 0.1, team_reason="path rule" if team else "no match",
    )
    return TriageResult(issue=None, triage=t, duplicates=list(dups), dry_run=True)

def test_confident_with_team_and_duplicates():
    labels, comment = plan_actions(result(team="backend", dups=[Duplicate(12, "old", 0.84)]))
    assert labels == ["lazybot:feature-request"]
    assert "93% confident" in comment and "**backend**" in comment and "#12 (84%)" in comment

def test_unsure_without_extras_gets_only_needs_triage():
    assert plan_actions(result(confident=False)) == ([NEEDS_TRIAGE], None)

def test_add_labels_sends_token_and_labels():
    seen = {}
    def handler(request):
        seen.update(url=str(request.url), auth=request.headers["Authorization"], body=json.loads(request.content))
        return httpx.Response(200, json=[])

    with github.make_client("tok", transport=httpx.MockTransport(handler)) as gh:
        github.add_labels(gh, "o/r", 5, ["lazybot:bug"])
    assert seen == {
        "url": "https://api.github.com/repos/o/r/issues/5/labels",
        "auth": "Bearer tok",
        "body": {"labels": ["lazybot:bug"]},
    }

def test_set_issue_type_sends_name():
    seen = {}
    def handler(request):
        seen.update(method=request.method, url=str(request.url), body=json.loads(request.content))
        return httpx.Response(200, json={})

    with github.make_client("tok", transport=httpx.MockTransport(handler)) as gh:
        github.set_issue_type(gh, "o/r", 5, "Bug")
    assert seen == {
        "method": "PATCH",
        "url": "https://api.github.com/repos/o/r/issues/5",
        "body": {"type": "Bug"},
    }

def test_github_error_raises():
    transport = httpx.MockTransport(lambda request: httpx.Response(403))
    with github.make_client("tok", transport=transport) as gh, pytest.raises(httpx.HTTPStatusError):
        github.post_comment(gh, "o/r", 5, "hi")