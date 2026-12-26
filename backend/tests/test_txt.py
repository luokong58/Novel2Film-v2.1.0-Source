"""All source files are synthetic and all database connections target pytest tmp_path."""

import asyncio
import codecs
import hashlib
import logging
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from urllib.parse import quote
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.api.txt import read_upload
from app.main import create_app
from app.services.txt import MAX_TXT_BYTES, TxtError, decode_txt

NAME = "雨 100% + 雾.TXT"
STORY = "　第一幕，潮水。\r\n\r\n\t桥下的灯\n夜行。\r尾声　 "
SPECIAL = STORY + "🌧️𠮷 e\u0301 ‘雪’ & <script>void 0</script>\n"
RAW = SPECIAL.encode("utf-8")
CASES = [
    ("utf-8", b"", SPECIAL),
    ("utf-8", codecs.BOM_UTF8, SPECIAL),
    ("gbk", b"", STORY),
    ("gb18030", b"", SPECIAL),
    ("utf-16-le", codecs.BOM_UTF16_LE, SPECIAL),
    ("utf-16-be", codecs.BOM_UTF16_BE, SPECIAL),
    ("utf-16-le", b"", SPECIAL),
    ("utf-16-be", b"", SPECIAL),
]


@pytest.fixture
def db(tmp_path):
    return tmp_path / "临时 导入.sqlite3"


@pytest.fixture
def client(db):
    with TestClient(create_app(db)) as c:
        yield c


def project(c):
    result = c.post("/api/projects", json={"name": "测试项目"})
    assert result.status_code == 201
    return result.json()["id"]


def url(pid):
    return f"/api/projects/{pid}/novel"


def send(c, pid, raw=RAW, *, action="preview", filename=NAME, encoding="auto", **headers):
    return c.post(url(pid) + "/txt/" + action, content=raw, headers={
        "Content-Type": "application/octet-stream", "X-File-Name": quote(filename, safe=""),
        "X-Text-Encoding": encoding, "X-Project-ID": pid, **headers,
    })


def preview(c, pid, raw=RAW, **kwargs):
    result = send(c, pid, raw, **kwargs)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    return result.json()


def confirm(c, pid, p, raw=RAW, title=" 雨声 ", **changes):
    headers = {"X-Preview-Token": p["preview_token"], "X-Novel-Title": quote(title), **changes}
    return send(c, pid, raw, action="confirm", encoding=p["encoding"], **headers)


def error(response, status, code):
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["message"]
    assert response.headers["cache-control"] == "no-store"


def snapshot(db):
    with closing(sqlite3.connect(db)) as con:
        return tuple(con.execute("SELECT * FROM " + table + " ORDER BY id").fetchall()
                     for table in ("projects", "novel_sources", "novel_versions"))


@pytest.mark.parametrize("encoding,bom,content", CASES)
def test_decoder_preserves_text(encoding, bom, content):
    decoded = decode_txt(bom + content.encode(encoding))
    assert decoded.encoding == encoding
    assert decoded.has_bom == bool(bom)
    assert decoded.content == content


@pytest.mark.parametrize("encoding,bom,content", CASES)
def test_import_encoding_round_trip(client, db, encoding, bom, content):
    pid = project(client)
    raw = bom + content.encode(encoding)
    before = snapshot(db)
    p = preview(client, pid, raw)
    assert p["project_id"] == pid and p["filename"] == NAME
    assert p["content"] == content and p["character_count"] == len(content)
    assert p["size_bytes"] == len(raw) and p["encoding"] == encoding
    assert p["has_bom"] == bool(bom) and len(p["preview_token"]) == 64
    assert snapshot(db) == before
    result = confirm(client, pid, p, raw)
    assert result.status_code == 201 and result.headers["cache-control"] == "no-store"
    novel = result.json()
    assert novel["title"] == "雨声" and novel["source_type"] == "txt"
    assert novel["origin"] == "original" and novel["current_version"] == 1
    assert novel["character_count"] == len(content) and novel["project_id"] == pid
    assert novel["created_at"] == novel["updated_at"]
    assert datetime.fromisoformat(novel["created_at"]).tzinfo is UTC
    assert client.get(f"/api/projects/{pid}").json()["updated_at"] == novel["updated_at"]
    headers = {"X-Project-ID": pid}
    assert client.get(url(pid), headers=headers).json() == [novel]
    assert "content" not in novel and "preview_token" not in novel
    for suffix in ("", "/content"):
        detail = client.get("/api/novel/" + novel["id"] + suffix, headers=headers).json()
        assert detail["content"] == content and detail["version_id"] == novel["version_id"]
        assert detail["content_hash"] == hashlib.sha256(content.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("encoding", ["utf-16-le", "utf-16-be", "gbk", "gb18030", "utf-8"])
def test_manual_encoding_even_when_auto_is_ambiguous(client, encoding):
    pid = project(client)
    raw = "春天".encode(encoding)
    p = preview(client, pid, raw, encoding=encoding)
    assert p["content"] == "春天" and p["encoding"] == encoding and not p["has_bom"]
    assert confirm(client, pid, p, raw).status_code == 201


@pytest.mark.parametrize("raw,code", [
    (b"", "EMPTY_TXT"),
    (codecs.BOM_UTF8, "EMPTY_TXT"),
    (" \u3000\t\n\u200b\ufeff".encode(), "EMPTY_TXT"),
    (b"\xff\x80\xff", "INVALID_TXT_ENCODING"),
    (codecs.BOM_UTF8 + STORY.encode("gbk"), "INVALID_TXT_ENCODING"),
    (codecs.BOM_UTF16_LE + b"\x01", "INVALID_TXT_ENCODING"),
    (codecs.BOM_UTF16_BE + b"\xd8\x00", "INVALID_TXT_ENCODING"),
    (codecs.BOM_UTF32_BE + b"X", "UNSUPPORTED_TXT_ENCODING"),
    (b"\x89PNG\r\n\x1a\n", "INVALID_TXT_CONTENT"),
    (b"PK\x03\x04foo", "INVALID_TXT_CONTENT"),
    (b"%PDF-1.7 file disguised as text", "INVALID_TXT_CONTENT"),
    (codecs.BOM_UTF8 + b"%PDF-1.7 test", "INVALID_TXT_CONTENT"),
    (b"\x01\x02\x03control", "INVALID_TXT_CONTENT"),
    (codecs.BOM_UTF8 + b"abc\0d", "INVALID_TXT_CONTENT"),
    ("坏\ufffd字符".encode(), "INVALID_TXT_CONTENT"),
    (b"ab\x00cd", "INVALID_TXT_ENCODING"),
])
def test_invalid_text_never_writes(client, db, raw, code):
    pid = project(client)
    before = snapshot(db)
    error(send(client, pid, raw), 422, code)
    assert snapshot(db) == before


@pytest.mark.parametrize("filename", [
    "a.pdf", "b.txt.exe", "../a.txt", r"C:\目录\a.txt", "/tmp/file.txt",
    "file.txt:more.txt", ".txt", "　.txt", "a\n.txt", "a\u202e.txt", "x" * 252 + ".txt",
])
def test_filename_is_strictly_a_basename(client, filename):
    pid = project(client)
    error(send(client, pid, filename=filename), 422, "INVALID_TXT_NAME")


def test_bad_headers_and_media(client):
    pid = project(client)
    error(send(client, pid, **{"X-File-Name": "%FF.txt"}), 422, "INVALID_TXT_HEADER")
    error(send(client, pid, **{"Content-Type": "application/json"}), 415, "INVALID_TXT_MEDIA")
    error(send(client, pid, encoding="latin-1"), 422, "INVALID_TXT_ENCODING")
    error(send(client, pid, codecs.BOM_UTF8 + RAW, encoding="gbk"), 422, "TXT_BOM_CONFLICT")
    error(send(client, pid, b"\x81", encoding="gbk"), 422, "INVALID_TXT_ENCODING")
    error(send(client, pid, **{"Content-Length": "1"}), 400, "TXT_READ_FAILED")
    error(send(client, pid, **{"Content-Length": "-1"}), 400, "INVALID_TXT_SIZE")


def test_limit_at_boundary_and_stream_without_content_length(client, db):
    pid = project(client)
    before = snapshot(db)
    chunk = b"a" * MAX_TXT_BYTES
    p = preview(client, pid, chunk)
    assert p["size_bytes"] == p["character_count"] == MAX_TXT_BYTES
    error(send(client, pid, chunk + b"a"), 413, "TXT_TOO_LARGE")
    error(send(client, pid, iter((chunk, b"x"))), 413, "TXT_TOO_LARGE")
    error(confirm(client, pid, p, chunk + b"x"), 413, "TXT_TOO_LARGE")
    assert snapshot(db) == before


def test_interrupted_read_and_chunk_overflow():
    async def run():
        for final, code in [
            ({"type": "http.disconnect"}, "TXT_READ_FAILED"),
            ({"type": "http.request", "body": b"X" * MAX_TXT_BYTES}, "TXT_TOO_LARGE"),
        ]:
            events = iter([{"type": "http.request", "body": b"abc", "more_body": True}, final])

            async def receive():
                return next(events)

            req = Request({"type": "http", "headers": [(b"content-type", b"application/octet-stream")]}, receive)
            with pytest.raises(TxtError) as caught:
                await read_upload(req, "a.txt")
            assert caught.value.code == code

    asyncio.run(run())


def test_cancel_repreview_and_missing_confirmation(client, db):
    pid = project(client)
    before = snapshot(db)
    preview(client, pid)
    preview(client, pid, encoding="utf-8")
    error(send(client, pid, action="confirm", encoding="utf-8"), 422, "INVALID_REQUEST")
    assert snapshot(db) == before


def test_receipt_binds_file_encoding_and_project(client, db):
    first, other = project(client), project(client)
    p = preview(client, first)
    before = snapshot(db)
    for result in (
        confirm(client, first, p, RAW + b"x"),
        confirm(client, first, p, filename="不同.txt"),
        confirm(client, first, p, **{"X-Text-Encoding": "gbk"}),
        confirm(client, first, p, **{"X-Preview-Token": "0" * 64}),
        confirm(client, other, p),
    ):
        error(result, 409, "TXT_PREVIEW_CHANGED")
    error(send(client, first, **{"X-Project-ID": other}), 404, "PROJECT_NOT_FOUND")
    error(confirm(client, first, p, **{"X-Project-ID": other}), 404, "PROJECT_NOT_FOUND")
    error(send(client, str(uuid4())), 404, "PROJECT_NOT_FOUND")
    error(send(client, first, **{"X-Project-ID": "no"}), 422, "INVALID_PROJECT_SCOPE")
    assert snapshot(db) == before
    created = confirm(client, first, p).json()
    assert client.get(url(other), headers={"X-Project-ID": other}).json() == []
    for suffix in ("", "/content"):
        error(client.get("/api/novel/" + created["id"] + suffix, headers={"X-Project-ID": other}),
              404, "NOVEL_NOT_FOUND")


@pytest.mark.parametrize("name", [" 　", "\u200b", "a\nb", "长" * 101])
def test_invalid_title(client, db, name):
    pid = project(client)
    before = snapshot(db)
    error(confirm(client, pid, preview(client, pid), title=name), 422, "INVALID_NOVEL_TITLE")
    assert snapshot(db) == before


def test_project_deleted_between_preview_and_confirm(client, db):
    pid = project(client)
    p = preview(client, pid)
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    error(confirm(client, pid, p), 404, "PROJECT_NOT_FOUND")
    assert snapshot(db) == ([], [], [])


def test_write_failure_rolls_back_and_logs_never_contain_text(client, db, caplog):
    caplog.set_level(logging.INFO)
    pid = project(client)
    original = {"title": "雨声", "content": "旧稿不可变。"}
    assert client.post(url(pid), json=original, headers={"X-Project-ID": pid}).status_code == 201
    before = snapshot(db)
    p = preview(client, pid)
    with closing(sqlite3.connect(db)) as con:
        con.execute("""CREATE TRIGGER stop_insert AFTER INSERT ON novel_versions
                       BEGIN SELECT RAISE(FAIL, 'test failure'); END""")
        failed = confirm(client, pid, p)
        error(failed, 503, "DATABASE_UNAVAILABLE")
        assert snapshot(db) == before
        con.execute("DROP TRIGGER stop_insert")
    assert confirm(client, pid, p).status_code == 201
    for private in ("第一幕，潮水", p["preview_token"], "test failure"):
        assert private not in caplog.text and private not in failed.text


def test_duplicate_imports_and_restart(db):
    with TestClient(create_app(db)) as client:
        pid = project(client)
        rows = [confirm(client, pid, preview(client, pid)).json() for _ in range(2)]
        assert rows[0]["id"] != rows[1]["id"]
        assert rows[0]["version_id"] != rows[1]["version_id"]
    with TestClient(create_app(db)) as client:
        headers = {"X-Project-ID": pid}
        assert {r["id"] for r in client.get(url(pid), headers=headers).json()} == {r["id"] for r in rows}
        for row in rows:
            detail = client.get("/api/novel/" + row["id"], headers=headers).json()
            assert detail["content"] == SPECIAL
            assert detail["source_type"] == "txt" and detail["current_version"] == 1
        with closing(sqlite3.connect(db)) as con:
            assert con.execute("PRAGMA foreign_key_check").fetchall() == []
            assert con.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def test_riff_prose_and_disguised_media():
    assert decode_txt(b"RIFF at the beach").content == "RIFF at the beach"
    with pytest.raises(TxtError) as caught:
        decode_txt(b"RIFF1234WAVEfake")
    assert caught.value.code == "INVALID_TXT_CONTENT"


def test_same_bytes_different_reading_requires_own_preview(client, db):
    pid = project(client)
    raw = "春天".encode("utf-16-le")
    before = snapshot(db)
    auto = preview(client, pid, raw)
    manual = preview(client, pid, raw, encoding="utf-16-le")
    assert not auto["has_bom"] and auto["content"] != manual["content"]
    assert manual["content"] == "春天"
    error(confirm(client, pid, auto, raw, **{"X-Text-Encoding": manual["encoding"]}),
          409, "TXT_PREVIEW_CHANGED")
    assert snapshot(db) == before
    novel = confirm(client, pid, manual, raw).json()
    detail = client.get("/api/novel/" + novel["id"], headers={"X-Project-ID": pid})
    assert detail.json()["content"] == "春天"
