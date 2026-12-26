"""Preview receipts bind the exact upload to its project and chosen decoder."""

import hmac
import secrets
from dataclasses import dataclass, field
from hashlib import sha256
from uuid import UUID

from pydantic import ValidationError

from app.domain.novel import TITLE_LIMIT
from app.schemas.novel import NovelSummary, TxtNovelCreate
from app.schemas.txt import EncodingChoice, TxtEncoding, TxtPreview
from app.services.novels import NovelService
from app.services.txt import TxtError, check_filename, decode_txt

# Local, single-process app. Restart invalidates pending previews, not saved novels.
_PREVIEW_KEY = secrets.token_bytes(32)


@dataclass(frozen=True, slots=True)
class TxtUpload:
    filename: str
    data: bytes = field(repr=False)

    def _receipt(self, project_id: UUID, encoding: TxtEncoding) -> str:
        message = b"\0".join((
            project_id.bytes, self.filename.encode("utf-8"), encoding.encode("ascii"),
            sha256(self.data).digest(),
        ))
        return hmac.digest(_PREVIEW_KEY, message, "sha256").hex()

    def preview(self, project_id: UUID, choice: EncodingChoice) -> TxtPreview:
        check_filename(self.filename)
        result = decode_txt(self.data, choice)
        return TxtPreview(
            project_id=project_id, filename=self.filename, size_bytes=len(self.data),
            encoding=result.encoding, has_bom=result.has_bom, content=result.content,
            character_count=len(result.content), preview_token=self._receipt(project_id, result.encoding),
        )

    def confirm(self, service: NovelService, project_id: UUID, encoding: TxtEncoding,
                token: str, title: str) -> NovelSummary:
        check_filename(self.filename)
        if not token.isascii() or not hmac.compare_digest(self._receipt(project_id, encoding), token):
            raise TxtError("TXT_PREVIEW_CHANGED", "预览已失效或文件已变化，请重新预览后确认。", 409)
        decoded = decode_txt(self.data, encoding)
        try:
            novel = TxtNovelCreate(title=title, content=decoded.content)
        except ValidationError:
            raise TxtError("INVALID_NOVEL_TITLE", f"请输入 1–{TITLE_LIMIT} 个字符的有效小说名称。") from None
        return service.create(project_id, novel)
