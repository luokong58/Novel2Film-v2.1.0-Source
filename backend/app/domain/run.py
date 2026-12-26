from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from uuid import UUID
from datetime import datetime
from app.domain.project import Base, UTCDateTime, utc_now


class Run(Base):
    __tablename__ = "studio_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[UUID] = mapped_column(
        ForeignKey("novel_versions.id", ondelete="CASCADE"), index=True
    )
    revision: Mapped[int]
    stage: Mapped[str]
    parent: Mapped[int]
    channel: Mapped[dict] = mapped_column(JSON)
    style: Mapped[str]
    status: Mapped[str]
    output: Mapped[list] = mapped_column(JSON, default=list)
    started: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    ended: Mapped[str | None]
