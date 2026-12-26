"""A video task snapshots a specific validated shot and records every attempt."""
from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import ForeignKey, JSON, String, Text, Uuid, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.domain.project import Base, UTCDateTime, utc_now


class VideoTask(Base):
    __tablename__ = "video_tasks"
    __table_args__ = (
        CheckConstraint("seconds BETWEEN 1 AND 15"),
        CheckConstraint("ordinal >= 1"),
        CheckConstraint("length(trim(prompt)) BETWEEN 1 AND 8000"),
        CheckConstraint("status IN ('draft','running','awaiting_import','succeeded','failed','canceled','unknown','remote_queued','remote_running','remote_ready','abandoned')"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    version_id: Mapped[UUID] = mapped_column(ForeignKey("novel_versions.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("studio_runs.id", ondelete="CASCADE"))
    revision: Mapped[int]
    ref: Mapped[UUID] = mapped_column(Uuid)
    ordinal: Mapped[int]
    shot: Mapped[dict] = mapped_column(JSON)
    prompt: Mapped[str] = mapped_column(Text)
    seconds: Mapped[int]
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(32), default="draft")
    error: Mapped[str | None] = mapped_column(String(300))
    remote_id: Mapped[str | None] = mapped_column(String(150))
    reference_id: Mapped[UUID | None] = mapped_column(ForeignKey("media_assets.id", ondelete="SET NULL"))
    reference_snapshot: Mapped[dict | None] = mapped_column(JSON)
    output_id: Mapped[UUID | None] = mapped_column(ForeignKey("media_assets.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)
