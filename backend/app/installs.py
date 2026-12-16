from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.models import Install


def installation_id_in(session: Session, repo: str) -> int | None:
    name = (repo or "").strip().lower()
    if "/" not in name:
        return None
    return session.scalar(
        select(Install.installation_id).where(Install.repo == name).order_by(Install.id).limit(1)
    )


def installation_id_for(repo: str) -> int | None:
    with Session(get_engine()) as session:
        return installation_id_in(session, repo)


def user_repos(session: Session, email: str) -> list[str]:
    return list(session.scalars(
        select(Install.repo).where(Install.email == email).order_by(Install.repo)
    ))


def _known_email(session, installation_id: int) -> str | None:
    return session.scalar(
        select(Install.email).where(Install.installation_id == installation_id, Install.email.is_not(None)).limit(1)
    )


def upsert_repos(session, installation_id: int, account_login: str, repos: list[str]) -> None:
    email = _known_email(session, installation_id)
    for repo in repos:
        name = repo.lower()
        row = session.scalar(
            select(Install).where(Install.installation_id == installation_id, Install.repo == name)
        )
        if row is None:
            session.add(Install(
                installation_id=installation_id,
                account_login=account_login,
                repo=name,
                email=email,
            ))
        else:
            row.account_login = account_login or row.account_login
            if email and not row.email:
                row.email = email


def remove_installation(session, installation_id: int) -> None:
    session.execute(delete(Install).where(Install.installation_id == installation_id))


def remove_repos(session, installation_id: int, repos: list[str]) -> None:
    names = [repo.lower() for repo in repos]
    if not names:
        return
    session.execute(
        delete(Install).where(Install.installation_id == installation_id, Install.repo.in_(names))
    )


def claim(session, email: str, installation_id: int, repo: str | None) -> None:
    rows = session.scalars(select(Install).where(Install.installation_id == installation_id)).all()
    if rows:
        for row in rows:
            row.email = email
        return
    if not repo or "/" not in repo:
        return
    name = repo.strip().lower()
    session.add(Install(
        installation_id=installation_id,
        account_login=name.split("/", 1)[0],
        repo=name,
        email=email,
    ))


def _names(payload, key: str) -> list[str]:
    items = payload.get(key) or []
    if not isinstance(items, list):
        return []
    return [str(item["full_name"]) for item in items if isinstance(item, dict) and item.get("full_name")]


def apply_event(session, event: str, payload: dict) -> None:
    installation = payload.get("installation") or {}
    if not isinstance(installation, dict) or not isinstance(installation.get("id"), int):
        return
    installation_id = installation["id"]
    account = installation.get("account") or {}
    login = str(account.get("login") or "")
    action = str(payload.get("action") or "")
    if event == "installation" and action == "deleted":
        remove_installation(session, installation_id)
        return
    if event == "installation" and action in {"created", "new_permissions_accepted", "unsuspend"}:
        upsert_repos(session, installation_id, login, _names(payload, "repositories"))
        return
    if event == "installation_repositories" and action == "added":
        upsert_repos(session, installation_id, login, _names(payload, "repositories_added"))
    elif event == "installation_repositories" and action == "removed":
        remove_repos(session, installation_id, _names(payload, "repositories_removed"))
