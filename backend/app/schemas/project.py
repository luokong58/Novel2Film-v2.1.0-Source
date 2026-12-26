from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.project import DESCRIPTION_LIMIT, NAME_LIMIT


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=NAME_LIMIT)
    description: str | None = Field(default=None, max_length=DESCRIPTION_LIMIT)

    @field_validator("name")
    @classmethod
    def validate_name(cls, name: str) -> str:
        if not name.replace("\u200b", "").replace("\ufeff", "").strip():
            raise ValueError("Empty project name")
        if any(ord(char) < 32 for char in name):
            raise ValueError("Control character in project name")
        return name

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value and "\x00" in value:
            raise ValueError("Invalid description")
        return value or None


class ProjectUpdate(BaseModel):
    """Partial metadata update. An explicit null description clears the field."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=NAME_LIMIT)
    description: str | None = Field(default=None, max_length=DESCRIPTION_LIMIT)

    @field_validator("name")
    @classmethod
    def validate_name(cls, name: str | None) -> str | None:
        if name is None:
            raise ValueError("Project name cannot be null")
        if not name.replace("\u200b", "").replace("\ufeff", "").strip():
            raise ValueError("Empty project name")
        if any(ord(char) < 32 for char in name):
            raise ValueError("Control character in project name")
        return name

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value and "\x00" in value:
            raise ValueError("Invalid description")
        return value or None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "ProjectUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class ErrorInfo(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorInfo
