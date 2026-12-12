from datetime import datetime, timezone
from io import BytesIO

from openpyxl import Workbook

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe(value):
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return "'" + value
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _sheet(wb, title, header, rows):
    ws = wb.create_sheet(title)
    ws.append(header)
    for row in rows:
        ws.append([safe(v) for v in row])


def build_report(summary, models, issues, feedback):
    wb = Workbook(write_only=True)
    _sheet(wb, "Summary", ["metric", "value"], [
        ("generated at (UTC)", datetime.now(timezone.utc)),
        *((k, v) for k, v in summary.items() if k != "by_type"),
        *((f"type: {t}", n) for t, n in summary["by_type"].items()),
        *((f"model: {m['task']}", f"{m['version']} (threshold {m['threshold']})") for m in models["loaded"]),
        ("type agreement on reviewed issues", models["type_feedback"]["agreement"]),
    ])
    _sheet(wb, "Issues", [
        "repo", "number", "title", "state", "final type", "predicted type", "type conf",
        "severity", "team", "team reason", "needs review", "created (UTC)", "url",
    ], (
        (r.repo, r.number, r.title, r.state, r.corrected or r.pred_type, r.pred_type,
        r.type_conf, r.pred_severity, r.pred_team, r.team_reason, r.needs_review,
        r.created_at, f"https://github.com/{r.repo}/issues/{r.number}")
        for r in issues
    ))
    _sheet(wb, "Feedback", [
        "repo", "number", "field", "predicted", "corrected", "source", "created (UTC)",
    ], feedback)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()