"""Import all mapped classes before creating the application schema."""

from app.domain.chapters import Chapter, NovelOutline, TextSegment
from app.domain.novel import NovelRevision, NovelSource, NovelVersion
from app.domain.project import Base, Project

__all__ = ["Base", "Project", "NovelSource", "NovelVersion", "NovelRevision", "NovelOutline", "Chapter", "TextSegment"]

from app.domain.media import MediaAsset

from app.domain.video import VideoTask
