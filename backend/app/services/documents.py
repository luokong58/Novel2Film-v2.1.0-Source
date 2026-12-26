import io, zipfile, re, secrets, hmac
from defusedxml.ElementTree import fromstring
from app.services.segmentation import detect_chapters
from app.services.chapters import ChapterError
from app.schemas.novel import Document

KEY = secrets.token_bytes(32)
LIMIT = 4 * 1024**2


def word(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        if (
            len(names) > 1000
            or len(set(names)) != len(names)
            or sum(x.file_size for x in z.infolist()) > 24 * 1024**2
            or any(
                "vbaproject" in n.lower() or ".." in n or n.startswith("/")
                for n in names
            )
        ):
            raise ValueError
        if "word/document.xml" not in names or "[Content_Types].xml" not in names:
            raise ValueError
        root = fromstring(z.read("word/document.xml"), forbid_dtd=True)
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        body = root.find(w + "body")
        lines = []
        hints = {}
        pos = 0
        for p in body.iter(w + "p"):
            line = "".join(
                (e.text or "")
                if e.tag == w + "t"
                else "\t"
                if e.tag == w + "tab"
                else "\n"
                if e.tag in (w + "br", w + "cr")
                else ""
                for e in p.iter()
            )
            style = p.find(w + "pPr/" + w + "pStyle")
            if (
                style is not None
                and re.fullmatch(
                    r"(?:Heading|标题)\s*[1-3]", style.get(w + "val", ""), re.I
                )
                and 0 < len(line.strip()) <= 120
            ):
                hints[pos] = line.strip()
            lines.append(line)
            pos += len(line) + 1
        return "\n".join(lines), hints


def parse(data, kind):
    if kind == "pdf":
        import subprocess, sys

        if getattr(sys, "frozen", False):
            from app.services.pdf_worker import extract_isolated

            return extract_isolated(data), {}
        return subprocess.run(
            [sys.executable, "-m", "app.services.pdf_worker"],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=6,
        ).stdout.decode(), {}
    if kind == "docx":
        return word(data)
    raise ValueError


def import_document(service, project, data, kind, title, token):
    if token is None:
        service.require_project(project)
    try:
        content, hints = parse(data, kind)
        if len(content) > LIMIT:
            raise ValueError
        doc = Document(title=title, content=content, source_type=kind)
    except Exception:
        raise ChapterError(
            422,
            "DOCUMENT_INVALID",
            "无法提取有效正文，请检查文件格式、加密状态和大小。扫描件需先做 OCR。",
        ) from None
    starts, limited = detect_chapters(content)
    if hints and not limited:
        merged = dict(starts) if starts != [(0, "全文")] else {}
        merged.update(hints)
        if 0 not in merged:
            merged[0] = "卷首"
        if len(merged) <= 5000:
            starts = sorted(merged.items())
    signature = hmac.digest(KEY, project.bytes + kind.encode() + data, "sha256").hex()
    if token is None:
        return dict(
            content=content,
            token=signature,
            characters=len(content),
            chapters=len(starts),
        )
    if not token.isascii() or not hmac.compare_digest(signature, token):
        raise ChapterError(409, "PREVIEW_CHANGED", "文件或项目变化，请重新预览。")
    return service.create(project, doc, headings=(starts, limited))
