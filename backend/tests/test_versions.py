"""Version API, database invariants and exact, read-only comparison."""

import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from threading import Barrier
from urllib.parse import quote
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import open_database
from app.domain import Base, NovelSource, NovelVersion, Project
from app.main import create_app
from app.services.version_diff import compare_text

V1 = "　第一幕。\r\n旧码头 🌊\r灯未灭。\n\n　 𝄞 e\u0301\t"
V2 = "　第一幕。\r\n旧码头 🌊\r灯已灭。\n\n　 𝄞 e\u0301\t"
V3 = "第三稿，雪。<script>throw Error()</script>\n"


@pytest.fixture
def db(tmp_path):
    return tmp_path / "版本管理 复测.sqlite3"


@pytest.fixture
def client(db):
    with TestClient(create_app(db)) as c:
        yield c


def success(r, status=200):
    assert r.status_code == status, r.text[:180]
    assert r.headers["cache-control"] == "no-store"
    return r.json()


def error(r, status, code):
    assert r.status_code == status
    assert r.json()["error"]["code"] == code
    assert r.json()["error"]["message"]
    assert r.headers["cache-control"] == "no-store"
    assert "第一幕" not in r.text and "private" not in r.text


def project(c):
    return c.post("/api/projects", json={"name": "改编测试"}).json()["id"]


def scope(n):
    return {"X-Project-ID": n["project_id"]}


def book(c, pid=None, txt=False):
    pid = pid or project(c)
    url = f"/api/projects/{pid}/novel"
    h = {"X-Project-ID": pid}
    if not txt:
        return success(c.post(url, headers=h, json={"title": "幻灯", "content": V1}), 201)
    raw = V1.encode("utf-8-sig")
    h.update({"X-File-Name": quote("幻灯.txt"), "Content-Type": "application/octet-stream"})
    p = success(c.post(url + "/txt/preview", headers=h, content=raw))
    h.update({"X-Novel-Title": quote("幻灯"), "X-Text-Encoding": p["encoding"],
              "X-Preview-Token": p["preview_token"]})
    return success(c.post(url + "/txt/confirm", headers=h, content=raw), 201)


def root(n):
    return f"/api/novel/{n['id']}/versions"


def history(c, n):
    return success(c.get(root(n), headers=scope(n)))


def current(c, n):
    return success(c.get(f"/api/novel/{n['id']}", headers=scope(n)))


def detail(c, n):
    return success(c.get(root(n) + "/" + n["version_id"], headers=scope(n)))


def edit(c, n, content=V2, **extra):
    return c.post(root(n), headers=scope(n), json={
        "expected_version_id": n["version_id"], "content": content, **extra,
    })


def restore(c, n, target, **extra):
    return c.post(root(n) + "/" + target["version_id"] + "/restore", headers=scope(n),
                  json={"expected_version_id": n["version_id"], **extra})


def compare(c, n, a, b):
    return c.get(root(n) + "/compare", headers=scope(n),
                 params={"from_id": a["version_id"], "to_id": b["version_id"]})


def snapshot(db):
    with closing(sqlite3.connect(db)) as conn:
        return tuple(conn.execute("SELECT * FROM " + t + " ORDER BY rowid").fetchall()
                     for t in ("projects", "novel_sources", "novel_versions", "novel_revisions"))


@pytest.mark.parametrize("txt", [False, True])
def test_v1_edit_edit_restore_and_metadata(client, db, txt):
    a = book(client, txt=txt)
    source = "txt" if txt else "paste"
    b = success(edit(client, a, note="  调整灯光  "), 201)
    c = success(edit(client, b, V3), 201)
    d = success(restore(client, c, a), 201)
    rows = history(client, a)
    assert current(client, a) == d
    assert d["current_version"] == 4 and d["origin"] == "restore"
    assert d["source_type"] == source and d["content"] == V1
    assert [v["version_number"] for v in rows] == [4, 3, 2, 1]
    assert [v["is_current"] for v in rows] == [True, False, False, False]
    assert [v["restored_from_number"] for v in rows] == [1, None, None, None]
    assert [v["note"] for v in rows] == ["恢复自 V1", "用户编辑", "调整灯光", "从 TXT 文件导入" if txt else "直接粘贴原文"]
    assert [v["origin"] for v in rows] == ["restore", "user_edit", "user_edit", "original"]
    assert len({v["version_id"] for v in rows}) == 4
    for meta, novel, body in zip(reversed(rows), (a, b, c, d), (V1, V2, V3, V1), strict=True):
        assert "content" not in meta
        assert meta["novel_id"] == a["id"] and meta["project_id"] == a["project_id"]
        assert meta["version_id"] == novel["version_id"] and meta["source_type"] == source
        assert meta["content_hash"] == hashlib.sha256(body.encode()).hexdigest()
        assert meta["character_count"] == len(body)
        assert datetime.fromisoformat(meta["created_at"]).tzinfo is UTC
        assert meta["created_at"] == novel["updated_at"]
        assert detail(client, novel) == {**meta, "content": body}
    assert client.get("/api/projects/" + a["project_id"]).json()["updated_at"] == d["updated_at"]
    assert client.get("/api/projects/" + a["project_id"] + "/novel", headers=scope(a)).json()[0]["origin"] == "restore"
    assert success(client.get(f"/api/novel/{a['id']}/content", headers=scope(a)))["content"] == V1
    before = snapshot(db)
    assert all(block["kind"] == "equal" for block in success(compare(client, d, a, d))["blocks"])
    assert before == snapshot(db)


@pytest.mark.parametrize("value", ["", "\r\n\t ", "\u200b\ufeff　", "\x00", "a\0b", None, 1])
def test_invalid_body(client, db, value):
    a = book(client)
    before = snapshot(db)
    error(edit(client, a, value), 422, "INVALID_NOVEL_CONTENT")
    assert before == snapshot(db)


@pytest.mark.parametrize("field,code", [
    ({"note": " "}, "INVALID_VERSION_NOTE"), ({"note": "注" * 201}, "INVALID_VERSION_NOTE"),
    ({"note": "a\nb"}, "INVALID_VERSION_NOTE"), ({"version_number": 10}, "INVALID_REQUEST"),
    ({"origin": "restore"}, "INVALID_REQUEST"), ({"content_hash": "ignored"}, "INVALID_REQUEST"),
    ({"expected_version_id": "bad"}, "INVALID_VERSION_ID"),
])
def test_invalid_edit_metadata(client, db, field, code):
    a = book(client)
    before = snapshot(db)
    error(edit(client, a, **field), 422, code)
    assert before == snapshot(db)


def test_invalid_paths_scope_and_missing_ids(client):
    n = book(client)
    error(client.get(root(n)), 422, "INVALID_PROJECT_SCOPE")
    error(client.get(root(n) + "/bad", headers=scope(n)), 422, "INVALID_VERSION_ID")
    error(client.get(root(n) + "/compare", headers=scope(n)), 422, "INVALID_VERSION_ID")
    error(client.post(root(n), headers=scope(n), json={"content": V2}), 422, "INVALID_VERSION_ID")
    error(client.get(root(n) + "/" + str(uuid4()), headers=scope(n)), 404, "NOVEL_NOT_FOUND")
    absent = {**n, "id": str(uuid4())}
    error(client.get(root(absent), headers=scope(n)), 404, "NOVEL_NOT_FOUND")
    error(edit(client, absent), 404, "NOVEL_NOT_FOUND")


def test_isolate_novel_and_project(client, db):
    a = book(client)
    b = success(edit(client, a), 201)
    same = book(client, a["project_id"])
    other = book(client)
    before = snapshot(db)
    for foreign in (same, other):
        error(client.get(root(a) + "/" + foreign["version_id"], headers=scope(a)), 404, "NOVEL_NOT_FOUND")
        error(compare(client, a, foreign, b), 404, "NOVEL_NOT_FOUND")
        error(compare(client, a, a, foreign), 404, "NOVEL_NOT_FOUND")
        error(restore(client, b, foreign), 404, "NOVEL_NOT_FOUND")
    bad = {**b, "project_id": other["project_id"]}
    error(client.get(root(b), headers=scope(other)), 404, "NOVEL_NOT_FOUND")
    error(client.get(root(a) + "/" + a["version_id"], headers=scope(other)), 404, "NOVEL_NOT_FOUND")
    error(edit(client, bad), 404, "NOVEL_NOT_FOUND")
    error(restore(client, bad, a), 404, "NOVEL_NOT_FOUND")
    error(compare(client, bad, a, b), 404, "NOVEL_NOT_FOUND")
    assert snapshot(db) == before


def test_cancel_view_and_compare_are_read_only(client, db):
    a = book(client)
    b = success(edit(client, a), 201)
    before = snapshot(db)
    current(client, a)
    history(client, a)
    detail(client, a)
    diff = success(compare(client, b, a, b))
    assert [block["kind"] for block in diff["blocks"]] == ["equal", "replace", "equal"]
    assert "".join(x["before"] for x in diff["blocks"]) == V1
    assert "".join(x["after"] for x in diff["blocks"]) == V2
    assert snapshot(db) == before


def test_no_forged_restores_or_stale_writes(client, db):
    a = book(client)
    b = success(edit(client, a), 201)
    c = success(edit(client, b, V3), 201)
    before = snapshot(db)
    error(restore(client, c, a, content="伪造"), 422, "INVALID_REQUEST")
    error(restore(client, c, c), 409, "VERSION_CONFLICT")
    error(restore(client, b, a), 409, "VERSION_CONFLICT")
    error(edit(client, a), 409, "VERSION_CONFLICT")
    assert snapshot(db) == before
    d = success(restore(client, c, b), 201)
    assert d["content"] == V2 and detail(client, d)["restored_from_number"] == 2


@pytest.mark.parametrize("action", ["edit", "restore"])
@pytest.mark.parametrize("failure", ["AFTER INSERT ON novel_versions", "AFTER INSERT ON novel_revisions",
                                     "AFTER UPDATE ON novel_sources", "AFTER UPDATE ON projects"])
def test_full_rollback(client, db, action, failure):
    a = book(client)
    b = success(edit(client, a), 201)
    before = snapshot(db)
    with closing(sqlite3.connect(db)) as con:
        con.execute(f"CREATE TRIGGER fail {failure} BEGIN SELECT RAISE(FAIL, 'private'); END")
        response = edit(client, b, V3) if action == "edit" else restore(client, b, a)
        error(response, 503, "DATABASE_UNAVAILABLE")
        con.execute("DROP TRIGGER fail")
    assert snapshot(db) == before
    assert current(client, b) == b
    assert success(restore(client, b, a), 201)["current_version"] == 3


def test_edit_restore_race(client):
    a = book(client)
    b = success(edit(client, a), 201)
    barrier = Barrier(2)

    def write(i):
        barrier.wait(timeout=5)
        return edit(client, b, V3) if i else restore(client, b, a)

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(write, [0, 1]))
    assert sorted(r.status_code for r in results) == [201, 409]
    assert current(client, a) == next(r.json() for r in results if r.status_code == 201)
    rows = history(client, a)
    assert [r["version_number"] for r in rows] == [3, 2, 1]
    assert sum(r["is_current"] for r in rows) == 1
    assert detail(client, a)["content"] == V1 and detail(client, b)["content"] == V2


def test_guards_and_project_cascade(client, db):
    a = book(client)
    b = success(edit(client, a), 201)
    success(restore(client, b, a), 201)
    engine = client.app.state.engine
    for sql in ("UPDATE novel_versions SET content='更改' WHERE version_number=1",
                "UPDATE novel_revisions SET note='更改'"):
        with pytest.raises(IntegrityError, match="immutable"), engine.begin() as conn:
            conn.execute(text(sql))
    assert client.delete("/api/projects/" + a["project_id"],
                         headers={**scope(a), "X-Confirm-Novel-Count": "1"}).status_code == 204
    assert snapshot(db) == ([], [], [], [])


def test_restart(db):
    with TestClient(create_app(db)) as c:
        a = book(c, txt=True)
        b = success(edit(c, a), 201)
        d = success(restore(c, b, a), 201)
        saved = history(c, d)
    with TestClient(create_app(db)) as c:
        assert history(c, d) == saved
        assert current(c, d) == d
        assert detail(c, b)["content"] == V2
        with closing(sqlite3.connect(db)) as con:
            assert con.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert not con.execute("PRAGMA foreign_key_check").fetchall()


def test_additive_upgrade_keeps_legacy_edits(db):
    engine = open_database(db)
    Base.metadata.create_all(engine, tables=[Project.__table__, NovelSource.__table__, NovelVersion.__table__])
    time = datetime.now(UTC)
    with Session(engine) as s, s.begin():
        project = Project(name="旧项目", created_at=time, updated_at=time)
        s.add(project)
        s.flush()
        source = NovelSource(project_id=project.id, title="旧作", source_type="txt", created_at=time, updated_at=time)
        s.add(source)
        s.flush()
        for number, body in enumerate((V1, V2), 1):
            s.add(NovelVersion(novel_source_id=source.id, version_number=number, character_count=len(body),
                               content_hash=hashlib.sha256(body.encode()).hexdigest(), content=body,
                               created_at=time, is_current=number == 2))
        n = {"id": str(source.id), "project_id": str(project.id)}
        ids = set(s.scalars(select(NovelVersion.id)))
    engine.dispose()
    with TestClient(create_app(db)) as c:
        rows = history(c, n)
        assert {UUID(v["version_id"]) for v in rows} == ids
        assert [v["origin"] for v in rows] == ["user_edit", "original"]
        assert snapshot(db)[-1] == []
        # A forged link to V1 with different text must also fail at the storage layer.
        with pytest.raises(IntegrityError, match="Invalid restore source"), c.app.state.engine.begin() as conn:
            conn.execute(text("""INSERT INTO novel_revisions(version_id, note, restored_from_number)
                                 SELECT id, '伪造', 1 FROM novel_versions WHERE version_number=2"""))
        assert snapshot(db)[-1] == []
        r = success(restore(c, current(c, n), rows[1]), 201)
        assert r["content"] == V1 and r["current_version"] == 3


@pytest.mark.parametrize("a,b,kinds", [
    ("开头\n删去\r\n尾声", "开头\n尾声", ["equal", "delete", "equal"]),
    ("甲\r\n丙", "甲\r\n乙🌙\n丙", ["equal", "insert", "equal"]),
    ("桥\n海\r\n", "桥\n海\n", ["equal", "replace"]),
    ("一样", "一样", ["equal"]),
    ("雾\n旧\n岸\n删\n街\n村", "雾\n新\n岸\n街\n增\n村",
     ["equal", "replace", "equal", "delete", "equal", "insert", "equal"]),
])
def test_diff_operations(a, b, kinds):
    blocks, coarse = compare_text(a, b)
    assert not coarse and [d.kind for d in blocks] == kinds
    assert "".join(d.before for d in blocks) == a
    assert "".join(d.after for d in blocks) == b


@pytest.mark.parametrize("repeat", ["风" * 350_000, "海\n" * 50_000, "雪\r\n" * 2500, "湖\u2028" * 30_000],
                         ids=["long-line", "many-lines", "repetitive", "line-separators"])
def test_large_diff_lossless(repeat):
    a, b = "起\n" + repeat + "终", "序\n" + repeat + "尾"
    blocks, coarse = compare_text(a, b)
    assert coarse
    assert "".join(d.before for d in blocks) == a
    assert "".join(d.after for d in blocks) == b


def test_long_single_line_diff_preserves_sides():
    side = "江" * 175_000
    blocks, coarse = compare_text(side + "旧" + side, side + "新" + side)
    assert coarse
    assert [(b.kind, b.before, b.after) for b in blocks] == [
        ("equal", side, side), ("replace", "旧", "新"), ("equal", side, side)]
