from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import require_user
from app.db import get_session
from app.models import Event, Feedback, Issue
from app.pipeline import log_event

router = APIRouter(prefix="/api", dependencies=[Depends(require_user)])
DB = Annotated[Session, Depends(get_session)]
User = Annotated[str, Depends(require_user)]

def _count(session, model, *where):
    return session.scalar(select(func.count()).select_from(model).where(*where))


@router.get("/overview")
def overview(session: DB):
    total = _count(session, Issue)
    waiting = _count(session, Issue, Issue.needs_review.is_(True))
    by_type = session.execute(
        select(Issue.pred_type, func.count()).group_by(Issue.pred_type)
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
            "type_conf": round(i.type_conf, 3),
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
        issue_id=issue.id,
        field="type",
        predicted=issue.pred_type,
        corrected=body.type,
        source="dashboard",
    ))
    issue.needs_review = False
    log_event(session, repo, number, "reviewed",
            {"type": body.type, "predicted": predicted, "by": user})
    session.commit()
    return {"repo": repo, "number": number, "type": body.type,
            "changed": body.type != predicted}