from sqlalchemy import delete, select

from app.models import Feedback, Issue
from app.pipeline import log_event

LABEL_PREFIX = "lazybot:"

def label_to_type(label, classes):
    if not label or not label.startswith(LABEL_PREFIX):
        return None
    name = label[len(LABEL_PREFIX):].replace("-", "_")
    return name if name in classes else None

def apply_lifecycle(session, repo, number, action, issue, label, type_classes):
    row = session.scalar(select(Issue).where(Issue.repo == repo, Issue.number == number))
    if row is None:
        return False

    if action == "deleted":
        session.execute(delete(Feedback).where(Feedback.issue_id == row.id))
        session.delete(row)
    elif action == "closed":
        row.state = "closed"
    elif action == "reopened":
        row.state = "open"
    elif action == "edited":
        # shortcut: title only; text and embedding are not recomputed after edits
        row.title = issue.get("title") or row.title
    elif action == "labeled":
        corrected = label_to_type(label, type_classes)
        if corrected is None or corrected == row.pred_type:
            return False
        session.add(Feedback(
            issue_id=row.id, field="type", predicted=row.pred_type, corrected=corrected, source="label",
        ))
        row.needs_review = False
    else:
        return False

    log_event(session, repo, number, action, {"label": label} if label else {})
    return True