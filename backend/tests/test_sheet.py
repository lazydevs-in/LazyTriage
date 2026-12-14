from datetime import datetime, timedelta, timezone
from pathlib import Path

import gspread
import pytest

from app.sheet import SheetError, push, sync

IST = timezone(timedelta(hours=5, minutes=30))
TABLES = {"Issues": (["repo", "title", "created (UTC)", "team"], [
    ("o/r", '=HYPERLINK("http://evil")', datetime(2026, 12, 13, 3, 0, tzinfo=IST), None),
])}


class FakeWorksheet:
    def __init__(self):
        self.calls = []

    def resize(self, rows, cols):
        self.calls.append(("resize", rows, cols))

    def update(self, values, range_name, value_input_option):
        self.calls.append(("update", values, range_name, value_input_option))


class FakeBook:
    def __init__(self, permissions):
        self.permissions = permissions
        self.sheets = {}

    def list_permissions(self):
        return self.permissions

    def worksheet(self, title):
        if title not in self.sheets:
            raise gspread.WorksheetNotFound(title)
        return self.sheets[title]

    def add_worksheet(self, title, rows, cols):
        self.sheets[title] = FakeWorksheet()
        return self.sheets[title]


def test_push_writes_raw_values():
    book = FakeBook([{"type": "user", "emailAddress": "me@example.com"}])

    assert push(book, TABLES) == {"Issues": 1}

    resize, (_, values, start, option) = book.sheets["Issues"].calls
    assert resize == ("resize", 2, 4)
    assert (start, option) == ("A1", "RAW")
    assert values[1] == ["o/r", '=HYPERLINK("http://evil")', "2026-12-12 21:30:00", ""]


@pytest.mark.parametrize("kind", ["anyone", "domain", "group"])
def test_push_refuses_loose_sharing(kind):
    book = FakeBook([{"type": "user"}, {"type": kind}])

    with pytest.raises(SheetError) as err:
        push(book, TABLES)

    assert err.value.status == 409
    assert book.sheets == {}


def test_sync_error_hides_details(caplog):
    secret_path = Path("/very/secret/place/key.json")

    with pytest.raises(SheetError) as err:
        sync(secret_path, "a" * 44, TABLES)

    assert err.value.status == 502
    assert str(err.value) == "Google Sheet sync failed (FileNotFoundError)"
    assert "secret" not in caplog.text