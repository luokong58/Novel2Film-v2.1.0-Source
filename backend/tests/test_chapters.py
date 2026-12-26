"""Integration checks on real, isolated SQLite files and the complete HTTP stack."""

import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
from urllib.parse import quote
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.main import create_app

PRE = "  开卷 🌙\r\n"
MAIN = "第一章 潮汐\r\n" + "林间𠮷 e\u0301\t灯亮了。 " * 240 + "\n别处。\r"
LAST = "Chapter II: The Lake\n　最后的雪。\r\n"
STORY = PRE + MAIN + LAST
TABLES = ("projects", "novel_sources", "novel_versions", "novel_revisions",
          "novel_outlines", "novel_chapters", "text_segments")


@pytest.fixture
def db(tmp_path):
    return tmp_path / "章节视图 临时测试.sqlite3"


@pytest.fixture
def client(db):
    with TestClient(create_app(db)) as c:
        yield c


def snapshot(db):
    with closing(sqlite3.connect(db)) as con:
        return tuple(con.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall() for table in TABLES)


def ok(r, status=200):
    assert r.status_code == status, r.text[:240]
    assert r.headers["cache-control"] == "no-store"
    return r.json()


def reject(r, status, code=None):
    body = ok(r, status)
    assert body["error"]["message"]
    if code:
        assert body["error"]["code"] == code
    assert "private" not in r.text and "最后的雪" not in r.text


def project(c):
    return c.post("/api/projects", json={"name": "临时脚本"}).json()["id"]


def book(c, pid=None, story=STORY, txt=False):
    pid = pid or project(c)
    path = f"/api/projects/{pid}/novel"
    h = {"X-Project-ID": pid}
    if txt:
        raw = story.encode("utf-8-sig")
        h.update({"X-File-Name": quote("故事.txt"), "Content-Type": "application/octet-stream"})
        data = ok(c.post(path + "/txt/preview", headers=h, content=raw))
        h.update({"X-Text-Encoding": data["encoding"], "X-Preview-Token": data["preview_token"],
                  "X-Novel-Title": quote("故事")})
        return ok(c.post(path + "/txt/confirm", headers=h, content=raw), 201)
    return ok(c.post(path, headers=h, json={"title": "故事", "content": story}), 201)


def headers(n):
    return {"X-Project-ID": n["project_id"]}


def versions(n):
    return f"/api/novel/{n['id']}/versions"


def base(n):
    return versions(n) + "/" + n["version_id"]


def path(n):
    return base(n) + "/chapters"


def read(c, n):
    return ok(c.get(path(n), headers=headers(n)))


def update(c, n, rev=1, **fields):
    return c.patch(path(n), headers=headers(n), json=dict(expected_revision=rev, **fields))


def ref(c, n, item):
    return c.get(base(n) + "/references/" + item["id"], headers=headers(n))


def edit(c, n, body="第二章 独立的新稿\n甲乙丙"):
    return c.post(versions(n), headers=headers(n), json={"expected_version_id": n["version_id"], "content": body})


def verify(c, n, story):
    plan = read(c, n)
    assert plan["character_count"] == len(story)
    assert plan["version_id"] == n["version_id"]
    assert plan["project_id"] == n["project_id"]
    assert plan["novel_id"] == n["id"]
    ids = set()
    cursor = 0
    parts = []
    for chapter in plan["chapters"]:
        assert chapter["start"] == cursor
        for item in [chapter, *chapter["segments"]]:
            assert "content" not in item
            identifier = UUID(item["id"])
            assert identifier not in ids
            ids.add(identifier)
            detail = ok(ref(c, n, item))
            assert detail["id"] == item["id"] and detail["active"]
            assert detail["content"] == story[item["start"]:item["end"]]
            assert detail["kind"] == ("chapter" if "title" in item else "segment")
            if detail["kind"] == "segment":
                assert item["start"] == cursor and 0 < item["end"] - cursor <= plan["segment_size"]
                cursor = item["end"]
                parts.append(detail["content"])
        assert cursor == chapter["end"]
    assert cursor == len(story)
    assert "".join(parts) == story
    assert ok(c.get(base(n), headers=headers(n)))["content_hash"] == hashlib.sha256(story.encode()).hexdigest()
    return plan


@pytest.mark.parametrize("txt", [False, True])
def test_automatic_and_scoped_reads(client, db, txt):
    n = book(client, txt=txt)
    before = snapshot(db)
    plan = verify(client, n, STORY)
    assert plan["revision"] == 1 and plan["segment_size"] == 2000 and not plan["limited"]
    assert [ch["title"] for ch in plan["chapters"]] == ["卷首", "第一章 潮汐", "Chapter II: The Lake"]
    assert snapshot(db) == before
    assert ok(client.post(path(n), headers=headers(n))) == plan
    assert snapshot(db) == before


def test_manual_changes_keep_content_and_resolvable_ids(client, db):
    n = book(client)
    original = snapshot(db)[:4]
    initial = read(client, n)
    a, b, d = initial["chapters"]
    renamed = ok(update(client, n, action="rename", chapter_id=b["id"], title="　涨潮 "))
    assert renamed["chapters"][1] == {**b, "title": "涨潮"}
    assert ok(client.post(path(n), headers=headers(n))) == renamed
    split = ok(update(client, n, 2, action="split", chapter_id=b["id"], title="别处", offset=STORY.index("别处")))
    assert split == verify(client, n, STORY)
    assert split["chapters"][0] == a and split["chapters"][3] == d
    left, right = split["chapters"][1:3]
    assert left["title"] == "涨潮" and ok(ref(client, n, right))["content"] == "别处。\r"
    assert left["segments"][0]["id"] == b["segments"][0]["id"]
    assert not ok(ref(client, n, b))["active"] and ok(ref(client, n, b))["content"] == MAIN
    reject(update(client, n, 3, action="rename", chapter_id=b["id"], title="不能修改"), 404)
    merged = ok(update(client, n, 3, action="merge", chapter_id=left["id"]))
    assert merged["chapters"] == renamed["chapters"]
    assert not ok(ref(client, n, right))["active"]
    assert ok(ref(client, n, right))["content"] == "别处。\r"
    assert ok(ref(client, n, b))["active"]
    short = ok(update(client, n, 4, action="resegment", segment_size=200))
    assert short == verify(client, n, STORY)
    assert len(short["chapters"][1]["segments"]) > len(b["segments"])
    assert not ok(ref(client, n, b["segments"][0]))["active"]
    reset = ok(update(client, n, 5, action="detect"))
    assert reset["segment_size"] == 200 and reset["chapters"][1]["title"] == b["title"]
    assert reset["revision"] == 6
    assert snapshot(db)[:4] == original


@pytest.mark.parametrize("offset", [-1, 0, 1, PRE.index("\n"), len(PRE), len(STORY), 3.5, True, "2"])
def test_invalid_split_rollback(client, db, offset):
    n = book(client)
    before = snapshot(db)
    first = read(client, n)["chapters"][0]
    reject(update(client, n, action="split", chapter_id=first["id"], offset=offset, title="新章"), 422)
    assert snapshot(db) == before


@pytest.mark.parametrize("fields", [
    {"action": "rename", "title": "  "}, {"action": "rename", "title": "\u200b"},
    {"action": "rename", "title": "x" * 121}, {"action": "rename", "title": "x\ny"},
    {"action": "merge"}, {"action": "merge", "content": "private"},
    {"action": "split", "title": "缺少偏移"}, {"action": "renumber"},
    {"action": "resegment", "segment_size": 199}, {"action": "resegment", "segment_size": 8001},
    {"action": "resegment", "segment_size": True}, {"action": "resegment", "segment_size": 201.5},
])
def test_invalid_commands(client, db, fields):
    n = book(client)
    before = snapshot(db)
    command = dict(fields)
    if command["action"] in {"rename", "merge", "split"}:
        command["chapter_id"] = read(client, n)["chapters"][-1]["id"]
    reject(update(client, n, **command), 422)
    assert snapshot(db) == before


def test_project_novel_version_and_reference_isolation(client, db):
    a = book(client)
    b = book(client, pid=a["project_id"])
    other = book(client)
    ch = read(client, a)["chapters"][1]
    others = [{**a, "project_id": other["project_id"]}, {**a, "id": b["id"]},
              {**a, "version_id": other["version_id"]}, {**a, "version_id": str(uuid4())}]
    before = snapshot(db)
    for n in others:
        reject(client.get(path(n), headers=headers(n)), 404)
        reject(client.post(path(n), headers=headers(n)), 404)
        reject(update(client, n, action="detect"), 404)
        reject(ref(client, n, ch), 404)
        reject(ref(client, n, ch["segments"][0]), 404)
    for n in (other, b):
        reject(ref(client, n, ch), 404)
        reject(update(client, n, action="merge", chapter_id=ch["id"]), 404)
    reject(client.get(path(a)), 422, "INVALID_PROJECT_SCOPE")
    reject(client.get(path({**a, "version_id": "bad"}), headers=headers(a)), 422, "INVALID_VERSION_ID")
    reject(ref(client, a, {"id": "bad"}), 422, "INVALID_REFERENCE_ID")
    reject(client.patch(path(a), headers=headers(a), json={"action": "detect"}), 422)
    assert snapshot(db) == before


def test_edits_recovery_and_restart(db):
    with TestClient(create_app(db)) as c:
        a = book(c)
        ch = read(c, a)["chapters"][0]
        revised = ok(update(c, a, action="rename", chapter_id=ch["id"], title="手动改名"))
        b = ok(edit(c, a), 201)
        assert verify(c, b, b["content"])["revision"] == 1
        reject(update(c, a, 2, action="detect"), 409, "HISTORICAL_VERSION")
        reject(ref(c, b, ch), 404)
        restored = ok(c.post(base(a) + "/restore", headers=headers(a),
                             json={"expected_version_id": b["version_id"]}), 201)
        assert restored["current_version"] == 3
        assert restored["content"] == STORY
        plan = verify(c, restored, STORY)
        assert plan["chapters"][0]["id"] != ch["id"]
        assert plan["chapters"][0]["title"] == "卷首"
        assert read(c, a) == {**revised, "is_current": False}
        before = snapshot(db)
    with TestClient(create_app(db)) as c:
        assert verify(c, restored, STORY) == plan
        assert ok(ref(c, a, ch))["content"] == PRE
        assert read(c, b)["is_current"] is False
        assert snapshot(db) == before


def test_old_database_and_lazy_upgrade(db):
    with TestClient(create_app(db)) as c:
        a = book(c)
        b = ok(edit(c, a), 201)
    with closing(sqlite3.connect(db)) as con:
        # Reproduce a 0.6.0 schema in the temporary fixture.
        for table in reversed(TABLES[4:]):
            con.execute("DROP TABLE " + table)
    with TestClient(create_app(db)) as c:
        before = snapshot(db)
        for n in (a, b):
            assert read(c, n)["revision"] == 0 and not read(c, n)["chapters"]
        assert snapshot(db) == before
        for n in (a, b):
            saved = ok(c.post(path(n), headers=headers(n)))
            assert saved["revision"] == 1 and read(c, n) == saved
        assert before[:4] == snapshot(db)[:4]
        verify(c, a, STORY)


@pytest.mark.parametrize("failure", [
    "AFTER UPDATE ON novel_outlines", "AFTER UPDATE ON text_segments", "AFTER UPDATE ON novel_chapters",
    "AFTER INSERT ON novel_chapters", "AFTER INSERT ON text_segments",
])
def test_partial_change_is_rolled_back(client, db, failure):
    n = book(client)
    before = snapshot(db)
    ch = read(client, n)["chapters"][1]
    with closing(sqlite3.connect(db)) as con:
        con.execute(f"CREATE TRIGGER fail {failure} BEGIN SELECT RAISE(FAIL, 'private'); END")
        result = update(client, n, action="split", chapter_id=ch["id"], offset=STORY.index("别处"), title="新章")
        reject(result, 503, "DATABASE_UNAVAILABLE")
        assert snapshot(db) == before
        con.execute("DROP TRIGGER fail")
    assert verify(client, n, STORY)["revision"] == 1


@pytest.mark.parametrize("operation", ["paste", "edit", "restore"])
def test_new_version_and_structure_share_one_transaction(client, db, operation):
    a = book(client)
    b = ok(edit(client, a), 201)
    before = snapshot(db)
    with closing(sqlite3.connect(db)) as con:
        con.execute("CREATE TRIGGER fail AFTER INSERT ON text_segments BEGIN SELECT RAISE(FAIL, 'private'); END")
        if operation == "paste":
            result = client.post(f"/api/projects/{a['project_id']}/novel", headers=headers(a),
                                 json={"title": "甲", "content": STORY})
        elif operation == "edit":
            result = edit(client, b, STORY)
        else:
            result = client.post(base(a) + "/restore", headers=headers(a),
                                 json={"expected_version_id": b["version_id"]})
        reject(result, 503, "DATABASE_UNAVAILABLE")
        assert snapshot(db) == before
    assert read(client, b)["is_current"]


def test_stale_writers_cannot_replace_edits(client):
    n = book(client)
    barrier = Barrier(2)
    chapter = read(client, n)["chapters"][0]

    def writer(label):
        barrier.wait(timeout=5)
        return update(client, n, action="rename", title=label, chapter_id=chapter["id"])

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(writer, ["灯", "塔"]))
    assert sorted(r.status_code for r in results) == [200, 409]
    reject(next(r for r in results if r.status_code == 409), 409, "OUTLINE_CONFLICT")
    assert read(client, n) == ok(next(r for r in results if r.status_code == 200))


def test_constraints_deletion_and_foreign_keys(client, db):
    n = book(client)
    other = book(client)
    ch = read(client, n)["chapters"][0]
    ok(update(client, n, action="merge", chapter_id=ch["id"]))
    engine = client.app.state.engine
    for table in ("novel_chapters", "text_segments"):
        with pytest.raises(IntegrityError, match="immutable"), engine.begin() as conn:
            conn.execute(text(f"UPDATE {table} SET start=start+1"))
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text("UPDATE text_segments SET chapter_id=:id WHERE version_id=:v"),
                     {"id": UUID(ch["id"]).hex, "v": UUID(other["version_id"]).hex})
    assert client.delete("/api/projects/" + n["project_id"],
                         headers={**headers(n), "X-Confirm-Novel-Count": "1"}).status_code == 204
    with closing(sqlite3.connect(db)) as con:
        assert con.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
        for table in TABLES[4:]:
            assert not con.execute(f"SELECT * FROM {table} WHERE version_id=?",
                                   (UUID(n["version_id"]).hex,)).fetchall()
    verify(client, other, STORY)


def test_invalid_ranges_and_incomplete_structure(client, db):
    n = book(client)
    first, second, _ = read(client, n)["chapters"]
    engine = client.app.state.engine
    with pytest.raises(IntegrityError, match="outside version"), engine.begin() as conn:
        conn.execute(text("""INSERT INTO novel_chapters (id, version_id, title, start, end, active)
                             VALUES (:id, :version, '越界', 0, :end, 0)"""),
                     {"id": uuid4().hex, "version": UUID(n["version_id"]).hex, "end": len(STORY) + 1})
    with pytest.raises(IntegrityError, match="outside chapter"), engine.begin() as conn:
        conn.execute(text("UPDATE text_segments SET chapter_id=:target WHERE chapter_id=:source"),
                     {"target": UUID(first["id"]).hex, "source": UUID(second["id"]).hex})
    # Simulate a partially missing index. Don't allow an ordinary edit to
    # silently replace the surviving structure or change the version.
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM text_segments WHERE start=0"))
    before = snapshot(db)
    reject(client.get(path(n), headers=headers(n)), 503, "OUTLINE_INCOMPLETE")
    reject(update(client, n, action="detect"), 503, "OUTLINE_INCOMPLETE")
    assert snapshot(db) == before
    assert ok(client.get(base(n), headers=headers(n)))["content"] == STORY
