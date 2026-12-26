from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

ProviderName = Literal["mock", "manual-kling", "manual-seedance", "kling", "seedance"]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    run_id: int = Field(ge=1, strict=True)
    revision: int = Field(ge=1, strict=True)
    ref: UUID
    provider: ProviderName = "mock"
    prompt: str = Field(min_length=1, max_length=8000)
    seconds: int = Field(ge=1, le=15, strict=True)
    reference_id: UUID | None = None


class RunTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent: bool = Field(default=False, strict=True)


class AttachClip(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_id: UUID


class AssemblyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    run_id: int = Field(ge=1, strict=True)
    revision: int = Field(ge=1, strict=True)
    title: str = Field(min_length=1,max_length=100)
    task_ids: list[UUID] = Field(min_length=1,max_length=20)
