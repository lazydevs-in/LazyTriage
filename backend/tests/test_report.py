from datetime import datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace

from openpyxl import load_workbook

from app.report import build_report, safe

SUMMARY = {"issues": 1, "open": 1, "needs_review": 0, "cleared_rate": 1.0,
        "by_type": {"bug": 1}, "corrections": 1, "github_errors": 0}
MODELS = {"loaded": [{"task": "type", "version": "v1", "threshold": 0.62}],
        "type_feedback": {"agreement": None}}


def test_safe_blocks_formulas_and_strips_timezone():
    assert safe('=HYPERLINK("http://evil")') == '\'=HYPERLINK("http://evil")'
    assert safe("@SUM(A1)") == "'@SUM(A1)"
    assert safe("normal title") == "normal title"
    assert safe(0.9) == 0.9
    ist = timezone(timedelta(hours=5, minutes=30))
    assert safe(datetime(2026, 12, 13, 3, 0, tzinfo=ist)) == datetime(2026, 12, 12, 21, 30)


def test_build_report_sheets_and_final_type():
    issue = SimpleNamespace(
        repo="o/r", number=7, title="=cmd|' /C calc'!A0", state="open",
        pred_type="bug", type_conf=0.4, corrected="question", pred_severity="medium",
        pred_team=None, team_reason="no teams", needs_review=False,
        created_at=datetime(2026, 12, 13, tzinfo=timezone.utc),
    )
    feedback = [("o/r", 7, "type", "bug", "question", "dashboard", datetime.now(timezone.utc))]

    wb = load_workbook(BytesIO(build_report(SUMMARY, MODELS, [issue], feedback)))

    assert wb.sheetnames == ["Summary", "Issues", "Feedback"]
    header, row = list(wb["Issues"].values)
    data = dict(zip(header, row))
    assert data["title"].startswith("'=")
    assert data["final type"] == "question"
    assert data["url"] == "https://github.com/o/r/issues/7"
    assert wb["Feedback"].max_row == 2