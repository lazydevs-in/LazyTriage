from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

EMBED_DIM = 384  # all-MiniLM-L6-v2


class Issue(Base):
    __tablename__ = "issues"
    __table_args__ = (UniqueConstraint("repo", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    repo: Mapped[str] = mapped_column(String(200))  # "owner/name"
    number: Mapped[int]
    title: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)  # clean_text(title, body):
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBED_DIM))
    state: Mapped[str] = mapped_column(String(20), default="open")
    pred_type: Mapped[str | None] = mapped_column(String(50))
    type_conf: Mapped[float | None]
    pred_severity: Mapped[str | None] = mapped_column(String(50))
    severity_conf: Mapped[float | None]
    pred_team: Mapped[str | None] = mapped_column(String(100))
    team_score: Mapped[float | None]
    team_reason: Mapped[str | None] = mapped_column(String(50))  # "path rule" / "description" / "no teams"
    needs_review: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # GitHub's time, so only older issues are duplicate candidates
    triaged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id"))
    field: Mapped[str] = mapped_column(String(20))  # "type" / "severity" / "team"
    predicted: Mapped[str | None] = mapped_column(String(100))
    corrected: Mapped[str] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(String(20))  # "label" (on GitHub) / "dashboard"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RepoSettings(Base):
    __tablename__ = "repo_settings"

    repo: Mapped[str] = mapped_column(String(200), primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=True)
    dry_run: Mapped[bool] = mapped_column(default=True)  # safe default: log what the bot would do, touch nothing on GitHub
    dup_threshold: Mapped[float] = mapped_column(default=0.70)  # duplicates_v1.json default_threshold
    team_min_score: Mapped[float] = mapped_column(default=0.40)  # teams_v1.json default_min_score
    teams: Mapped[dict] = mapped_column(JSONB, default=dict)  # {"ui": "buttons, layout, css ..."}
    path_rules: Mapped[list] = mapped_column(JSONB, default=list)  # [["src/ui/*", "ui"], ...] in CODEOWNERS order
    sheet_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    sheet_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Install(Base):
    __tablename__ = "installs"
    __table_args__ = (UniqueConstraint("installation_id", "repo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    installation_id: Mapped[int]
    account_login: Mapped[str] = mapped_column(String(100))
    repo: Mapped[str] = mapped_column(String(200))  # "owner/name"
    email: Mapped[str | None] = mapped_column(String(320))  # Neon session email, set when they return from GitHub


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    repo: Mapped[str] = mapped_column(String(200))
    issue_number: Mapped[int | None]
    kind: Mapped[str] = mapped_column(String(50))  # "triaged", "closed", "label_feedback", "error" ...
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("task", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    task: Mapped[str] = mapped_column(String(20))  # "type" / "severity"
    version: Mapped[str] = mapped_column(String(20))  # "v1"
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)  # copied from the model's .json
    active: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())