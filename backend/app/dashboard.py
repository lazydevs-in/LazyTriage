import re
from typing import Annotated
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import distinct_on

from app import sheet
from app.auth import require_user
from app.config import get_settings
from app.db import get_session
from app.models import Event, Feedback, Issue, ModelVersion
from app.pipeline import get_repo_settings, log_event
from app.report import XLSX, build_report, report_tables

router = APIRouter(prefix="/api", dependencies=[Depends(require_user)])
DB = Annotated[Session, Depends(get_session)]
User = Annotated[str, Depends(require_user)]

TEAM_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,49}$")
SETTING_FIELDS = ("enabled", "dry_run", "dup_threshold", "team_min_score", "teams", "path_rules")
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

@router.get("/overview")
def overview(session: DB):
    total = _count(session, Issue)
    waiting = _count(session, Issue, Issue.needs_review.is_(True))
    latest = _latest_type_feedback()
    final_type = func.coalesce(latest.c.corrected, Issue.pred_type)
    by_type = session.execute(
        select(final_type, func.count())
        .select_from(Issue)
        .outerjoin(latest, latest.c.issue_id == Issue.id)
        .group_by(final_type)
    ).all()
    return {
        "issues": total,
        "open": _count(session, Issue, Issue.state == "open"),
        "needs_review": waiting,
        "cleared_rate": round((total - waiting) / total, 3) if total else None,
        "by_type": {t: n for t, n in by_type},
        "corrections": _count(session, Feedback),
        "github_errors": _count(session, Event, Event.kind == "github_error"),
    }


@router.get("/review")
def review_queue(
    session: DB,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    rows = session.scalars(
        select(Issue)
        .where(Issue.needs_review.is_(True), Issue.state == "open")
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
    repo = f"{owner}/{name}".lower()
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

    @field_validator("teams")
    @classmethod
    def check_teams(cls, teams):
        for team, description in (teams or {}).items():
            if not TEAM_NAME.match(team):
                raise ValueError(f"bad team name {team!r}: use a-z, 0-9, - or _")
            if not 1 <= len(description) <= 500:
                raise ValueError(f"description for {team} must be 1-500 characters")
        return teams


def _allowed_repo(owner, name):
    repo = f"{owner}/{name}".lower()
    if repo not in get_settings().allowed_repos:
        raise HTTPException(status_code=404, detail="repo not allowed")
    return repo


def _settings_out(s):
    return {"repo": s.repo, **{f: getattr(s, f) for f in SETTING_FIELDS}}


@router.get("/repos")
def list_repos(session: DB):
    rows = [get_repo_settings(session, r) for r in sorted(get_settings().allowed_repos)]
    out = [_settings_out(s) for s in rows]
    session.commit()
    return out


@router.patch("/repos/{owner}/{name}")
def update_repo(owner: str, name: str, body: SettingsPatch, session: DB, user: User):
    repo = _allowed_repo(owner, name)
    changes = body.model_dump(exclude_unset=True)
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
def models_info(request: Request, session: DB):
    m = request.app.state.models
    loaded = [
        {"task": task, "version": clf.version, "threshold": clf.threshold, "classes": list(clf.classes)}
        for task, clf in (("type", m.type_clf), ("severity", m.severity_clf))
    ]
    history = session.scalars(
        select(ModelVersion).order_by(ModelVersion.task, ModelVersion.created_at.desc())
    ).all()
    reviewed = _count(session, Feedback, Feedback.field == "type")
    agreed = _count(session, Feedback, Feedback.field == "type",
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
    limit: int = Query(50, ge=1, le=200),
    before_id: int | None = Query(None, ge=1),
    kind: str | None = Query(None, pattern=KIND),
):
    stmt = select(Event).order_by(Event.id.desc()).limit(limit)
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


def _report_inputs(request, session):
    latest = _latest_type_feedback()
    issues = session.execute(
        select(Issue.repo, Issue.number, Issue.title, Issue.state, Issue.pred_type,
            Issue.type_conf, latest.c.corrected, Issue.pred_severity, Issue.pred_team,
            Issue.team_reason, Issue.needs_review, Issue.created_at)
        .select_from(Issue)
        .outerjoin(latest, latest.c.issue_id == Issue.id)
        .order_by(Issue.repo, Issue.number)
        .limit(MAX_REPORT_ROWS)
    ).all()
    feedback = session.execute(
        select(Issue.repo, Issue.number, Feedback.field, Feedback.predicted,
            Feedback.corrected, Feedback.source, Feedback.created_at)
        .select_from(Feedback)
        .join(Issue, Issue.id == Feedback.issue_id)
        .order_by(Feedback.id)
        .limit(MAX_REPORT_ROWS)
    ).all()
    return overview(session), models_info(request, session), issues, feedback


@router.get("/report.xlsx")
def report(request: Request, session: DB):
    data = build_report(*_report_inputs(request, session))
    filename = f"lazytriage-report-{datetime.now(timezone.utc):%Y%m%d}.xlsx"
    return Response(data, media_type=XLSX, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    })


@router.post("/sheet-sync")
def sheet_sync(request: Request, session: DB):
    settings = get_settings()
    if not (settings.sheet_key_file and settings.sheet_id):
        raise HTTPException(status_code=503, detail="Google Sheet sync is not configured")
    tables = report_tables(*_report_inputs(request, session))

    try:
        rows = sheet.sync(settings.sheet_key_file, settings.sheet_id, tables)
    except sheet.SheetError as e:
        raise HTTPException(status_code=e.status, detail=str(e))
    return {
        "rows": rows,
        "synced_at": datetime.now(timezone.utc),
        "sheet_url": f"https://docs.google.com/spreadsheets/d/{settings.sheet_id}",
    }