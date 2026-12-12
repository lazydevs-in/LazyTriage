from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.duplicates import Duplicate, find_duplicates
from app.models import Event, Issue, RepoSettings
from app.predict import Triage, triage


@dataclass(frozen=True)
class TriageResult:
    issue: Issue
    triage: Triage
    duplicates: list[Duplicate]
    dry_run: bool


def get_repo_settings(session, repo):
    session.execute(insert(RepoSettings).values(repo=repo).on_conflict_do_nothing(index_elements=["repo"]))
    return session.get(RepoSettings, repo)


def log_event(session, repo, number, kind, detail):
    session.add(Event(repo=repo, issue_number=number, kind=kind, detail=detail))


def triage_issue(session, models, repo, number, title, body, created_at):
    settings = get_repo_settings(session, repo)
    if not settings.enabled:
        log_event(session, repo, number, "skipped", {"reason": "repo disabled"})
        return None
    if session.scalar(select(Issue.id).where(Issue.repo == repo, Issue.number == number)) is not None:
        return None

    t = triage(models, title, body, settings)
    dups = find_duplicates(
        session, repo, number, t.text, t.embedding, created_at, models.duplicates, settings.dup_threshold
    )
    issue = Issue(
        repo=repo,
        number=number,
        title=title,
        text=t.text,
        embedding=t.embedding,
        created_at=created_at,
        pred_type=t.type.label,
        type_conf=t.type.confidence,
        pred_severity=t.severity.label,
        severity_conf=t.severity.confidence,
        pred_team=t.team,
        team_score=t.team_score,
        team_reason=t.team_reason,
        needs_review=not t.type.confident,
    )
    session.add(issue)
    session.flush()
    log_event(session, repo, number, "triaged", {
        "type": t.type.label,
        "type_conf": t.type.confidence,
        "severity": t.severity.label,
        "team": t.team,
        "needs_review": issue.needs_review,
        "duplicates": [{"number": d.number, "score": float(d.score)} for d in dups],
    })
    return TriageResult(issue, t, dups, settings.dry_run)