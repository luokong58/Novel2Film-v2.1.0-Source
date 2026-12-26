"""Project media are immutable blobs, backed up with SQLite."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, JSON, LargeBinary, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.domain.project import Base, UTCDateTime, utc_now


class MediaAsset(Base):
    __tablename__ = "media_assets"
    __table_args__ = (
        CheckConstraint("size > 0 AND size = length(data)"),
        CheckConstraint("length(sha256) = 64"),
        CheckConstraint("kind IN ('character','scene','keyframe','clip','film')"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(16))
    mime: Mapped[str] = mapped_column(String(24))
    size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int]
    height: Mapped[int]
    seconds: Mapped[float | None]
    has_audio: Mapped[bool]
    origin: Mapped[str] = mapped_column(String(32))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
