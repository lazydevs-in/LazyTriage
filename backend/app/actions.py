import logging

import httpx
from sqlalchemy.orm import Session

from app import github
from app.config import get_settings
from app.db import get_engine
from app.pipeline import log_event

logger = logging.getLogger(__name__)
NEEDS_TRIAGE = "lazybot:needs-triage"
# names from the org's issue types; docs and question have no matching type
GITHUB_ISSUE_TYPE = {
    "lazybot:bug": "Bug",
    "lazybot:feature-request": "Feature",
}

def plan_actions(result):
    t = result.triage
    if t.type.confident:
        labels = [f"lazybot:{t.type.label.replace('_', '-')}"]
    else:
        labels = [NEEDS_TRIAGE]

    extra = []
    if t.team:
        extra.append(f"- Suggested team: **{t.team}** ({t.team_reason})")
    if result.duplicates:
        related = ", ".join(f"#{d.number} ({d.score:.0%})" for d in result.duplicates)
        extra.append(f"- Possibly related issues: {related}")
    if not extra:
        return labels, None

    head = [
        f"- Type: {t.type.label} ({t.type.confidence:.0%} confident)" if t.type.confident
        else "- Type: unsure, a maintainer will review",
        f"- Suggested severity: {t.severity.label}",
    ]
    comment = (
        "**lazybot triage**\n\n" + "\n".join(head + extra)
        + "\n\n_Automatic suggestions. Maintainers can change labels at any time._"
    )
    return labels, comment

def apply_actions(repo, number, labels, comment):
    detail = {"labels": labels, "commented": False}
    kind = "applied"
    try:
        # shortcut: one HTTP client per event; share one from lifespan if traffic grows
        with github.make_client(get_settings().github_token) as gh:
            if labels:
                github.add_labels(gh, repo, number, labels)
                issue_type = next((GITHUB_ISSUE_TYPE[label] for label in labels if label in GITHUB_ISSUE_TYPE), None)
                if issue_type:
                    github.set_issue_type(gh, repo, number, issue_type)
                    detail["issue_type"] = issue_type
            if comment:
                github.post_comment(gh, repo, number, comment)
                detail["commented"] = True
    except httpx.HTTPError as e:
        kind = "github_error"
        detail["error"] = type(e).__name__
        if isinstance(e, httpx.HTTPStatusError):
            detail["status"] = e.response.status_code
        logger.warning("github write failed for %s#%s: %s", repo, number, detail)
    with Session(get_engine()) as session, session.begin():
        log_event(session, repo, number, kind, detail)