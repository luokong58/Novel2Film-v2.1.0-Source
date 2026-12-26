from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, StringConstraints

from app.schemas.novel import Origin, validate_text, validate_title


class VersionBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version_id: UUID


class EditVersion(VersionBase):
    content: Annotated[str, AfterValidator(validate_text)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200),
                    AfterValidator(validate_title)] | None = None


class VersionSummary(BaseModel):
    novel_id: UUID
    project_id: UUID
    version_id: UUID
    version_number: int
    created_at: AwareDatetime
    character_count: int
    content_hash: str
    source_type: Literal["paste", "txt", "docx", "pdf"]
    origin: Origin
    is_current: bool
    note: str
    restored_from_number: int | None


class VersionDetail(VersionSummary):
    content: str


class DiffBlock(BaseModel):
    kind: Literal["equal", "insert", "delete", "replace"]
    before: str
    after: str


class VersionComparison(BaseModel):
    project_id: UUID
    novel_id: UUID
    from_id: UUID
    to_id: UUID
    blocks: list[DiffBlock]
    coarse: bool
