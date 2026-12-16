import re
from typing import Annotated
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import distinct_on

from app import github, sheet
from app.auth import github_user_token, request_origin, require_user
from app.config import get_settings
from app.db import get_session
from app.installs import claim, installation_id_in, user_repos
from app.webhook import backfill_existing
from app.models import Event, Feedback, Install, Issue, ModelVersion, RepoSettings
from app.pipeline import get_repo_settings, log_event
from app.report import XLSX, build_report, report_tables

router = APIRouter(prefix="/api", dependencies=[Depends(require_user)])
DB = Annotated[Session, Depends(get_session)]
User = Annotated[str, Depends(require_user)]

TEAM_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,49}$")
SETTING_FIELDS = ("enabled", "dry_run", "dup_threshold", "team_min_score", "teams", "path_rules", "sheet_url")
Glob = Annotated[str, Field(min_length=1, max_length=200)]
TeamName = Annotated[str, Field(min_length=1, max_length=50)]


def _count(session, model, *where):
    return session.scalar(select(func.count()).select_from(model).where(*where))

def _latest_type_feedback():
    return (
        select(Feedback.issue_id, Feedback.corrected)
        .ext(distinct_on(Feedback.issue_id))
        .where(Feedback.field == "type")
        .order_by(Feedback.issue_id, Feedback.id.desc())
        .subquery()
    )

def _empty_overview():
    return {
        "issues": 0, "open": 0, "needs_review": 0, "cleared_rate": None,
        "by_type": {}, "corrections": 0, "github_errors": 0, "installed": 0,
    }

def _feedback_count(session, repos, *extra):
    if not repos:
        return 0
    return session.scalar(
        select(func.count()).select_from(Feedback)
        .join(Issue, Issue.id == Feedback.issue_id)
        .where(Issue.repo.in_(repos), *extra)
    )

@router.get("/overview")
def overview(session: DB, user: User):
    repos = user_repos(session, user)
    if not repos:
        return _empty_overview()
    mine = Issue.repo.in_(repos)
    total = _count(session, Issue, mine)
    waiting = _count(session, Issue, mine, Issue.needs_review.is_(True))
    latest = _latest_type_feedback()
    final_type = func.coalesce(latest.c.corrected, Issue.pred_type)
    by_type = session.execute(
        select(final_type, func.count())
        .select_from(Issue)
        .outerjoin(latest, latest.c.issue_id == Issue.id)
        .where(mine)
        .group_by(final_type)
    ).all()
    return {
        "issues": total,
        "open": _count(session, Issue, mine, Issue.state == "open"),
        "needs_review": waiting,
        "cleared_rate": round((total - waiting) / total, 3) if total else None,
        "by_type": {t: n for t, n in by_type},
        "corrections": _feedback_count(session, repos),
        "github_errors": _count(session, Event, Event.repo.in_(repos), Event.kind == "github_error"),
        "installed": len(repos),
    }


@router.get("/review")
def review_queue(
    session: DB,
    user: User,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    repos = user_repos(session, user)
    if not repos:
        return []
    rows = session.scalars(
        select(Issue)
        .where(Issue.repo.in_(repos), Issue.needs_review.is_(True), Issue.state == "open")
        .order_by(Issue.type_conf.asc(), Issue.number.asc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        {
            "repo": i.repo,
            "number": i.number,
            "title": i.title,
            "type": i.pred_type,
            "type_conf": round(i.type_conf, 3) if i.type_conf is not None else None,
            "severity": i.pred_severity,
            "team": i.pred_team,
            "url": f"https://github.com/{i.repo}/issues/{i.number}",
        }
        for i in rows
    ]


class ReviewBody(BaseModel):
    type: str = Field(min_length=1, max_length=50)


@router.post("/issues/{owner}/{name}/{number}/review")
def review_issue(owner: str, name: str, number: int, body: ReviewBody,
                request: Request, session: DB, user: User):
    repo = _allowed_repo(session, user, owner, name)
    if body.type not in request.app.state.models.type_clf.classes:
        raise HTTPException(status_code=422, detail="unknown type")
    issue = session.scalar(
        select(Issue)
        .where(Issue.repo == repo, Issue.number == number)
        .with_for_update()
    )
    if issue is None:
        raise HTTPException(status_code=404, detail="issue not found")
    if not issue.needs_review:
        raise HTTPException(status_code=409, detail="already reviewed")

    predicted = issue.pred_type
    session.add(Feedback(
        issue_id=issue.id, field="type",
        predicted=predicted, corrected=body.type, source="dashboard",
    ))
    issue.needs_review = False
    log_event(session, repo, number, "reviewed",
            {"type": body.type, "predicted": predicted, "by": user})
    session.commit()
    return {"repo": repo, "number": number, "type": body.type,
            "changed": body.type != predicted}



class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool | None = None
    dry_run: bool | None = None
    dup_threshold: float | None = Field(None, ge=0, le=1)
    team_min_score: float | None = Field(None, ge=0, le=1)
    teams: dict[str, str] | None = Field(None, max_length=50)
    path_rules: list[tuple[Glob, TeamName]] | None = Field(None, max_length=200)
    sheet_url: str | None = Field(None, max_length=500)

    @field_validator("sheet_url")
    @classmethod
    def check_sheet(cls, value):
        if value is None or not value.strip():
            return "" if value is not None else value
        sheet.sheet_id_from_url(value)
        return value.strip()

    @field_validator("teams")
    @classmethod
    def check_teams(cls, teams):
        for team, description in (teams or {}).items():
            if not TEAM_NAME.match(team):
                raise ValueError(f"bad team name {team!r}: use a-z, 0-9, - or _")
            if not 1 <= len(description) <= 500:
                raise ValueError(f"description for {team} must be 1-500 characters")
        return teams


def _allowed_repo(session, user, owner, name):
    repo = f"{owner}/{name}".lower()
    found = session.scalar(select(Install.id).where(Install.repo == repo, Install.email == user))
    if found is None:
        raise HTTPException(status_code=404, detail="repo not allowed")
    return repo


def _settings_out(s):
    out = {"repo": s.repo, **{f: getattr(s, f) for f in SETTING_FIELDS}, "sheet_error": s.sheet_error}
    out["sheet_url"] = s.sheet_url or ""
    return out


@router.get("/repos")
def list_repos(session: DB, user: User):
    rows = [get_repo_settings(session, r) for r in user_repos(session, user)]
    out = [_settings_out(s) for s in rows]
    session.commit()
    return out


@router.patch("/repos/{owner}/{name}")
def update_repo(owner: str, name: str, body: SettingsPatch, session: DB, user: User):
    repo = _allowed_repo(session, user, owner, name)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("sheet_url") == "":
        changes["sheet_url"] = None
    if not changes or None in changes.values():
        raise HTTPException(status_code=422, detail="send at least one field, none of them null")

    s = get_repo_settings(session, repo)
    teams = changes.get("teams", s.teams) or {}
    rules = changes.get("path_rules", s.path_rules) or []
    unknown = {team for _, team in rules} - set(teams)
    if unknown:
        raise HTTPException(status_code=422, detail=f"path rules use unknown teams: {sorted(unknown)}")

    for field, value in changes.items():
        setattr(s, field, value)
    log_event(session, repo, None, "settings_changed", {"fields": sorted(changes), "by": user})
    out = _settings_out(s)
    session.commit()
    return out

KIND = r"^[a-z_]{1,50}$"


@router.get("/models")
def models_info(request: Request, session: DB, user: User):
    m = request.app.state.models
    loaded = [
        {"task": task, "version": clf.version, "threshold": clf.threshold, "classes": list(clf.classes)}
        for task, clf in (("type", m.type_clf), ("severity", m.severity_clf))
    ]
    history = session.scalars(
        select(ModelVersion).order_by(ModelVersion.task, ModelVersion.created_at.desc())
    ).all()
    repos = user_repos(session, user)
    reviewed = _feedback_count(session, repos, Feedback.field == "type")
    agreed = _feedback_count(session, repos, Feedback.field == "type",
                            Feedback.predicted == Feedback.corrected)
    return {
        "loaded": loaded,
        "history": [
            {"task": v.task, "version": v.version, "metrics": v.metrics,
            "active": v.active, "created_at": v.created_at}
            for v in history
        ],

        "type_feedback": {
            "reviewed": reviewed,
            "agreed": agreed,
            "agreement": round(agreed / reviewed, 3) if reviewed else None,
        },
    }


@router.get("/activity")
def activity(
    session: DB,
    user: User,
    limit: int = Query(50, ge=1, le=200),
    before_id: int | None = Query(None, ge=1),
    kind: str | None = Query(None, pattern=KIND),
):
    repos = user_repos(session, user)
    if not repos:
        return {"events": [], "next_before_id": None}
    stmt = select(Event).where(Event.repo.in_(repos)).order_by(Event.id.desc()).limit(limit)
    if before_id is not None:
        stmt = stmt.where(Event.id < before_id)
    if kind is not None:
        stmt = stmt.where(Event.kind == kind)
    rows = session.scalars(stmt).all()
    return {
        "events": [
            {"id": e.id, "repo": e.repo, "issue_number": e.issue_number,
            "kind": e.kind, "detail": e.detail, "created_at": e.created_at}
            for e in rows
        ],
        "next_before_id": rows[-1].id if len(rows) == limit else None,
    }

MAX_REPORT_ROWS = 50_000


def _report_inputs(request, session, user, only_repo=None):
    repos = [only_repo] if only_repo else user_repos(session, user)
    latest = _latest_type_feedback()
    issues = []
    feedback = []
    if repos:
        issues = session.execute(
            select(Issue.repo, Issue.number, Issue.title, Issue.state, Issue.pred_type,
                Issue.type_conf, latest.c.corrected, Issue.pred_severity, Issue.pred_team,
                Issue.team_reason, Issue.needs_review, Issue.created_at)
            .select_from(Issue)
            .outerjoin(latest, latest.c.issue_id == Issue.id)
            .where(Issue.repo.in_(repos))
            .order_by(Issue.repo, Issue.number)
            .limit(MAX_REPORT_ROWS)
        ).all()
        feedback = session.execute(
            select(Issue.repo, Issue.number, Feedback.field, Feedback.predicted,
                Feedback.corrected, Feedback.source, Feedback.created_at)
            .select_from(Feedback)
            .join(Issue, Issue.id == Feedback.issue_id)
            .where(Issue.repo.in_(repos))
            .order_by(Feedback.id)
            .limit(MAX_REPORT_ROWS)
        ).all()
    return overview(session, user), models_info(request, session, user), issues, feedback


@router.get("/report.xlsx")
def report(request: Request, session: DB, user: User):
    data = build_report(*_report_inputs(request, session, user))
    filename = f"lazytriage-report-{datetime.now(timezone.utc):%Y%m%d}.xlsx"
    return Response(data, media_type=XLSX, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    })


@router.post("/sheet-sync")
def sheet_sync(request: Request, session: DB, user: User):
    settings = get_settings()
    if not settings.sheet_key_file:
        raise HTTPException(status_code=503, detail="Google Sheet sync is not configured")
    linked = []
    for repo in user_repos(session, user):
        row = session.get(RepoSettings, repo)
        if row is not None and row.sheet_url:
            linked.append(row)
    if not linked:
        raise HTTPException(status_code=503, detail="no sheet linked")
    rows = {}
    last_url = None
    errors = []
    for row in linked:
        tables = report_tables(*_report_inputs(request, session, user, only_repo=row.repo))
        try:
            rows = sheet.sync(settings.sheet_key_file, sheet.sheet_id_from_url(row.sheet_url), tables)
            row.sheet_error = None
            last_url = row.sheet_url
        except sheet.SheetError as exc:
            row.sheet_error = str(exc)
            errors.append(str(exc))
    session.commit()
    if errors and last_url is None:
        raise HTTPException(status_code=502, detail=errors[0])
    return {
        "rows": rows,
        "synced_at": datetime.now(timezone.utc),
        "sheet_url": last_url,
        "errors": errors,
    }


class ClaimBody(BaseModel):
    installation_id: int = Field(ge=1)
    repo: str | None = Field(None, max_length=200)


@router.get("/github/repos")
def github_repos(request: Request):
    settings = get_settings()
    try:
        slug = github.app_slug(settings.github_app_id, settings.github_app_private_key)
    except (httpx.HTTPError, RuntimeError):
        raise HTTPException(status_code=502, detail="could not read the GitHub App")
    token = github_user_token(request.headers.get("cookie") or "", request_origin(request))
    try:
        repos = github.list_admin_repos(token)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="could not list GitHub repositories")
    return [
        {"full_name": repo["full_name"], "install_url": github.install_url(slug, repo["owner_id"], repo["id"], repo["full_name"])}
        for repo in repos
    ]


@router.get("/github/installation")
def github_installation(session: DB, repo: str = Query(min_length=1, max_length=200)):
    name = repo.strip()
    if name.count("/") != 1 or name.startswith("/") or name.endswith("/"):
        raise HTTPException(status_code=422, detail="repo must be owner/name")
    return {"installation_id": installation_id_in(session, name)}


@router.post("/installs/claim")
def claim_install(body: ClaimBody, session: DB, user: User, request: Request, background: BackgroundTasks):
    claim(session, user, body.installation_id, body.repo)
    session.commit()
    repo = (body.repo or "").strip().lower()
    if "/" in repo:
        background.add_task(backfill_existing, request.app.state.models, body.installation_id, repo)
    return {"ok": True}


@router.get("/sheet-account")
def sheet_account():
    path = get_settings().sheet_key_file
    email = sheet.service_account_email(path) if path else None
    return {"email": email}