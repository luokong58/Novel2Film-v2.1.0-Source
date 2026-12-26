from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, ConfigDict, StringConstraints,
)

from app.domain.novel import BLANKS, TITLE_LIMIT


def validate_text(value: str) -> str:
    if not value.strip(BLANKS) or "\0" in value:
        raise ValueError("Empty text or NUL character")
    return value  # Preserve the exact Unicode sequence, including all whitespace.


def validate_title(value: str) -> str:
    if any(ord(char) < 32 for char in value):
        raise ValueError("Control character in title")
    return validate_text(value)


class NovelInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_LIMIT),
                     AfterValidator(validate_title)]
    content: Annotated[str, AfterValidator(validate_text)]


class NovelCreate(NovelInput):
    source_type: Literal["paste"] = "paste"


class TxtNovelCreate(NovelInput):
    source_type: Literal["txt"] = "txt"


Origin = Literal["original", "user_edit", "restore"]


class VersionInfo(BaseModel):
    id: UUID
    project_id: UUID
    version_id: UUID
    current_version: int
    character_count: int
    origin: Origin


class NovelSummary(VersionInfo):
    title: str
    source_type: Literal["paste", "txt", "docx", "pdf"]
    created_at: AwareDatetime
    updated_at: AwareDatetime


class NovelContent(VersionInfo):
    content_hash: str
    content: str


class NovelDetail(NovelSummary, NovelContent):
    pass

class Document(NovelInput):
    source_type: Literal["docx", "pdf"]
