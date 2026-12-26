from typing import Literal
from uuid import UUID

from pydantic import BaseModel

TxtEncoding = Literal["utf-8", "gbk", "gb18030", "utf-16-le", "utf-16-be"]
EncodingChoice = Literal["auto", TxtEncoding]


class TxtPreview(BaseModel):
    project_id: UUID
    filename: str
    size_bytes: int
    encoding: TxtEncoding
    has_bom: bool
    character_count: int
    content: str
    preview_token: str
