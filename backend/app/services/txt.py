"""Strict decoding of bounded TXT uploads. No files, database, or request logging."""

import codecs
import re
from dataclasses import dataclass

from app.domain.novel import BLANKS
from app.schemas.txt import EncodingChoice, TxtEncoding

MAX_TXT_BYTES = 4 * 1024 * 1024
BOMS: tuple[tuple[bytes, TxtEncoding], ...] = (
    (codecs.BOM_UTF8, "utf-8"),
    (codecs.BOM_UTF16_LE, "utf-16-le"),
    (codecs.BOM_UTF16_BE, "utf-16-be"),
)
# Many common binary types can decode successfully as a legacy code page.
BINARY_PREFIXES = (
    b"%PDF-", b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08", b"\xd0\xcf\x11\xe0",
    b"\x89PNG", b"\xff\xd8\xff", b"GIF87a", b"GIF89a", b"\x1f\x8b", b"\x7fELF",
    b"Rar!\x1a", b"7z\xbc\xaf\x27\x1c", b"SQLite format 3\x00",
)
# Permit tab, line endings and form feed. Never silently drop or replace bytes.
NON_TEXT = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f\ufffd\ufffe\uffff]")


class TxtError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        self.code = code
        self.message = message
        self.status = status
        super().__init__(message)


def check_size(size: int) -> None:
    if size > MAX_TXT_BYTES:
        raise TxtError("TXT_TOO_LARGE", "TXT 文件不能超过 4 MiB。", 413)


def check_filename(filename: str) -> None:
    if (len(filename) > 255 or not filename.lower().endswith(".txt")
            or not filename[:-4].strip(BLANKS + ".")
            or re.search(r'[/\\:*?"<>|\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]', filename)):
        raise TxtError("INVALID_TXT_NAME", "请选择文件名有效的 .txt 文件，不能包含路径。")


@dataclass(frozen=True, slots=True)
class DecodedTxt:
    content: str
    encoding: TxtEncoding
    has_bom: bool


def _decode(data: bytes, encoding: TxtEncoding, has_bom: bool) -> DecodedTxt:
    content = data.decode(encoding, errors="strict")
    if NON_TEXT.search(content) or content.lstrip(BLANKS).startswith("%PDF-"):
        raise TxtError("INVALID_TXT_CONTENT", "检测到异常字符或非文本内容，请检查文件和编码。")
    if not content.strip(BLANKS):
        raise TxtError("EMPTY_TXT", "文件没有正文，请选择含有效文字的 TXT 文件。")
    return DecodedTxt(content, encoding, has_bom)


def _candidates(data: bytes) -> tuple[TxtEncoding, ...]:
    if b"\x00" not in data:
        # GBK is a subset for most Chinese prose. Prefer the narrower decoder.
        return ("utf-8", "gbk", "gb18030")
    # Without a BOM, infer UTF-16 only with aligned evidence (ASCII or line
    # breaks). All-Chinese UTF-16 can be ambiguous: allow explicit byte order.
    if len(data) % 2 == 0:
        even, odd = data[::2].count(0), data[1::2].count(0)
        if odd > 2 * even and (odd >= 2 or b"\n\x00" in data or b"\r\x00" in data):
            return ("utf-16-le",)
        if even > 2 * odd and (even >= 2 or b"\x00\n" in data or b"\x00\r" in data):
            return ("utf-16-be",)
    return ()


def decode_txt(data: bytes, choice: EncodingChoice = "auto") -> DecodedTxt:
    check_size(len(data))
    if not data:
        raise TxtError("EMPTY_TXT", "文件为空，请重新选择。")
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        raise TxtError("UNSUPPORTED_TXT_ENCODING", "不支持 UTF-32，请另存为 UTF-8 后重试。")
    riff = data.startswith(b"RIFF") and data[8:12] in (b"WAVE", b"AVI ", b"WEBP")
    if data.startswith(BINARY_PREFIXES) or riff:
        raise TxtError("INVALID_TXT_CONTENT", "检测到其他文件格式，请上传纯文本 TXT。")

    for prefix, encoding in BOMS:
        if not data.startswith(prefix):
            continue
        if choice not in ("auto", encoding):
            raise TxtError("TXT_BOM_CONFLICT", "所选编码与文件 BOM 标记冲突，请选择自动识别。")
        try:
            return _decode(data[len(prefix):], encoding, True)
        except UnicodeDecodeError:
            # A damaged BOM-marked document must never fall through to GBK.
            raise TxtError("INVALID_TXT_ENCODING", "正文与 BOM 标记不符或文件不完整。") from None

    candidates = _candidates(data) if choice == "auto" else (choice,)
    for encoding in candidates:
        try:
            return _decode(data, encoding, False)
        except UnicodeDecodeError:
            continue
    raise TxtError("INVALID_TXT_ENCODING", "无法按当前编码读取纯文本，请切换编码或检查文件是否损坏。")
