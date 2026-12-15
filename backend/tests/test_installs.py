from sqlalchemy import select

from app.installs import apply_event, claim
from app.models import Install


def test_install_add_and_delete(session):
    apply_event(session, "installation", {
        "action": "created",
        "installation": {"id": 9, "account": {"login": "octo"}},
        "repositories": [{"full_name": "Octo/App"}],
    })
    session.flush()
    assert session.scalar(select(Install.repo).where(Install.installation_id == 9)) == "octo/app"

    apply_event(session, "installation_repositories", {
        "action": "added",
        "installation": {"id": 9, "account": {"login": "octo"}},
        "repositories_added": [{"full_name": "octo/other"}],
    })
    session.flush()
    names = set(session.scalars(select(Install.repo).where(Install.installation_id == 9)))
    assert names == {"octo/app", "octo/other"}

    apply_event(session, "installation_repositories", {
        "action": "removed",
        "installation": {"id": 9, "account": {"login": "octo"}},
        "repositories_removed": [{"full_name": "octo/other"}],
    })
    apply_event(session, "installation", {
        "action": "deleted",
        "installation": {"id": 9, "account": {"login": "octo"}},
    })
    session.flush()
    assert session.scalar(select(Install.id).where(Install.installation_id == 9)) is None


def test_claim_ties_email(session):
    apply_event(session, "installation", {
        "action": "created",
        "installation": {"id": 4, "account": {"login": "octo"}},
        "repositories": [{"full_name": "octo/app"}],
    })
    session.flush()
    claim(session, "person@example.com", 4, None)
    session.flush()
    row = session.scalar(select(Install).where(Install.installation_id == 4))
    assert row.email == "person@example.com"
