from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.novel import validate_title
from app.services.segmentation import DEFAULT_SIZE, MAX_SIZE, MIN_SIZE, TITLE_LIMIT


class Span(BaseModel):
    id: UUID
    start: int
    end: int


class ChapterInfo(Span):
    title: str
    segments: list[Span]


class Outline(BaseModel):
    revision: int = 0  # Legacy versions have no persisted structure yet.
    segment_size: int = DEFAULT_SIZE
    limited: bool = False
    chapters: list[ChapterInfo] = Field(default_factory=list)


class VersionScope(BaseModel):
    project_id: UUID
    novel_id: UUID
    version_id: UUID
    version_number: int
    is_current: bool
    character_count: int


class VersionOutline(VersionScope, Outline):
    pass


class Reference(Span):
    project_id: UUID
    novel_id: UUID
    version_id: UUID
    kind: Literal["chapter", "segment"]
    active: bool
    content: str


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(strict=True, ge=1)


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_LIMIT),
                  AfterValidator(validate_title)]


class Rename(Change):
    action: Literal["rename"]
    chapter_id: UUID
    title: Title


class Split(Change):
    action: Literal["split"]
    chapter_id: UUID
    offset: int = Field(strict=True, gt=0)
    title: Title


class Merge(Change):
    action: Literal["merge"]
    chapter_id: UUID


class Resegment(Change):
    action: Literal["resegment"]
    segment_size: int = Field(strict=True, ge=MIN_SIZE, le=MAX_SIZE)


class Detect(Change):
    action: Literal["detect"]


OutlineChange = Annotated[Rename | Split | Merge | Resegment | Detect, Field(discriminator="action")]
