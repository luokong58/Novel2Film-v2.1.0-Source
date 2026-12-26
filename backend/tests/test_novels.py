import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.novel import NovelSource, NovelVersion
from app.domain.project import Project
from app.main import create_app
from app.repositories.novels import NovelRepository
from app.services.novels import NovelService, VersionConflict

TEXT = "  第一段\r\n\t船驶向雾里。🌧️\n\n第二段 e\u0301　\n "
BODY = {"title": "  雾港  ", "content": TEXT, "source_type": "paste"}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "临时 原文.sqlite3")) as c:
        yield c


def project(c):
    r = c.post("/api/projects", json={"name": "试写"})
    assert r.status_code == 201
    return r.json()["id"]


def path(pid):
    return f"/api/projects/{pid}/novel"


def scope(pid):
    return {"X-Project-ID": pid}


def save(c, pid, **changes):
    r = c.post(path(pid), headers=scope(pid), json={**BODY, **changes})
    assert r.status_code == 201, r.text
    assert r.headers["cache-control"] == "no-store"
    return r.json()


def read(c, pid, novel, suffix=""):
    r = c.get(f"/api/novel/{novel['id']}{suffix}", headers=scope(pid))
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    return r.json()


def listing(c, pid):
    r = c.get(path(pid), headers=scope(pid))
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    return r.json()


def error(r, status, code):
    assert r.status_code == status
    assert set(r.json()) == {"error"}
    assert r.json()["error"]["code"] == code
    assert r.json()["error"]["message"]


def test_create_list_read_exact_original(client):
    pid = project(client)
    assert listing(client, pid) == []
    novel = save(client, pid)
    assert UUID(novel["id"]).version == UUID(novel["version_id"]).version == 4
    assert novel["project_id"] == pid
    assert novel["title"] == "雾港"
    assert novel["source_type"] == "paste"
    assert novel["current_version"] == 1 and novel["origin"] == "original"
    assert datetime.fromisoformat(novel["created_at"]).tzinfo is UTC
    assert novel["created_at"] == novel["updated_at"]
    assert client.get(f"/api/projects/{pid}").json()["updated_at"] == novel["created_at"]
    assert "content" not in novel and "content_hash" not in novel
    assert listing(client, pid) == [novel]
    detail = read(client, pid, novel)
    assert detail == {**novel, "content": TEXT, "content_hash": hashlib.sha256(TEXT.encode()).hexdigest()}
    content = read(client, pid, novel, "/content")
    assert content["content"] == TEXT
    assert content["character_count"] == len(TEXT)
    assert content["content_hash"] == detail["content_hash"]
    assert content["version_id"] == novel["version_id"]
    assert "title" not in content


@pytest.mark.parametrize("value", ["", "  ", "\n\t　", "\u200b\ufeff", "a\0b", None, 12])
def test_bad_content(client, value):
    pid = project(client)
    r = client.post(path(pid), headers=scope(pid), json={"title": "书", "content": value})
    error(r, 422, "INVALID_NOVEL_CONTENT")
    assert listing(client, pid) == []


@pytest.mark.parametrize(("changes", "code"), [
    ({"title": "　\u200b"}, "INVALID_NOVEL_TITLE"),
    ({"title": "书" * 101}, "INVALID_NOVEL_TITLE"),
    ({"source_type": "ai"}, "INVALID_SOURCE_TYPE"),
    ({"source_type": "txt"}, "INVALID_SOURCE_TYPE"),
    ({"is_current": False}, "INVALID_REQUEST"),
    ({"project_id": str(uuid4())}, "INVALID_REQUEST"),
    ({"version_number": 42}, "INVALID_REQUEST"),
])
def test_reject_bad_metadata(client, changes, code):
    pid = project(client)
    r = client.post(path(pid), headers=scope(pid), json={**BODY, **changes})
    error(r, 422, code)
    assert "第一段" not in r.text
    assert listing(client, pid) == []


def test_missing_project_and_novel(client):
    pid = str(uuid4())
    error(client.post(path(pid), headers=scope(pid), json=BODY), 404, "PROJECT_NOT_FOUND")
    error(client.get(path(pid), headers=scope(pid)), 404, "PROJECT_NOT_FOUND")
    pid = project(client)
    for suffix in ("", "/content"):
        error(client.get(f"/api/novel/{uuid4()}{suffix}", headers=scope(pid)), 404, "NOVEL_NOT_FOUND")


@pytest.mark.parametrize(("url", "code"), [
    ("/api/projects/invalid/novel", "INVALID_PROJECT_ID"),
    ("/api/novel/not-an-id", "INVALID_NOVEL_ID"),
    ("/api/novel/not-an-id/content", "INVALID_NOVEL_ID"),
])
def test_invalid_id(client, url, code):
    error(client.get(url, headers=scope(project(client))), 422, code)


def test_scope_required_and_cannot_be_overridden_in_url(client):
    a, b = project(client), project(client)
    first = save(client, a, content="甲的原文")
    second = save(client, b, content="乙的原文")
    assert listing(client, a) == [first]
    assert listing(client, b) == [second]
    error(client.get(path(b), headers=scope(a)), 404, "PROJECT_NOT_FOUND")
    error(client.post(path(b), headers=scope(a), json=BODY), 404, "PROJECT_NOT_FOUND")
    assert listing(client, b) == [second]
    for suffix in ("", "/content"):
        url = f"/api/novel/{second['id']}{suffix}?project_id={b}"
        for headers in ({}, scope("bad")):
            error(client.get(url, headers=headers), 422, "INVALID_PROJECT_SCOPE")
        r = client.get(url, headers=scope(a))
        error(r, 404, "NOVEL_NOT_FOUND")
        assert "乙的原文" not in r.text
    error(client.get(path(a)), 422, "INVALID_PROJECT_SCOPE")
    error(client.post(path(a), json=BODY), 422, "INVALID_PROJECT_SCOPE")


def test_same_title_distinct_sources(client):
    pid = project(client)
    a, b = save(client, pid), save(client, pid, content="另一份")
    assert a["id"] != b["id"] and a["version_id"] != b["version_id"]
    assert {n["id"] for n in listing(client, pid)} == {a["id"], b["id"]}
    assert read(client, pid, a)["content"] == TEXT
    assert read(client, pid, b)["content"] == "另一份"


def test_upgrade_existing_projects_and_restart(tmp_path: Path):
    db = tmp_path / "原项目.sqlite3"
    engine = create_engine(f"sqlite:///{db}")
    Project.__table__.create(engine)
    pid = uuid4()
    with Session(engine) as s, s.begin():
        now = datetime.now(UTC)
        s.add(Project(id=pid, name="旧项目", created_at=now, updated_at=now))
    assert inspect(engine).get_table_names() == ["projects"]
    engine.dispose()
    pid = str(pid)
    with TestClient(create_app(db)) as first:
        assert first.get(f"/api/projects/{pid}").json()["name"] == "旧项目"
        novel = save(first, pid)
        detail = read(first, pid, novel)
    with TestClient(create_app(db)) as second:
        assert listing(second, pid) == [novel]
        assert read(second, pid, novel) == detail
        assert second.get("/api/health").status_code == 200
        with second.app.state.engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA foreign_key_check").all() == []
            assert conn.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"


def test_forced_version_failure_rolls_back_source_and_timestamp(client):
    pid = project(client)
    before = client.get(f"/api/projects/{pid}").json()
    engine = client.app.state.engine
    with engine.begin() as conn:
        conn.execute(text("""CREATE TRIGGER no_version AFTER INSERT ON novel_versions
                             BEGIN SELECT RAISE(FAIL, 'private error'); END"""))
    r = client.post(path(pid), headers=scope(pid), json=BODY)
    error(r, 503, "DATABASE_UNAVAILABLE")
    assert "private" not in r.text and "第一段" not in r.text
    with engine.begin() as conn:
        for table in (NovelSource, NovelVersion):
            assert conn.scalar(select(func.count()).select_from(table)) == 0
        conn.execute(text("DROP TRIGGER no_version"))
    assert before == client.get(f"/api/projects/{pid}").json()
    assert save(client, pid)["current_version"] == 1


def test_database_guards_and_immutability(client):
    pid = project(client)
    novel = save(client, pid)
    engine = client.app.state.engine
    with engine.connect() as conn, engine.connect() as second:
        for c in (conn, second):
            assert c.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    with Session(engine) as s:
        old = s.get(NovelVersion, UUID(novel["version_id"]))
        values = {k: getattr(old, k) for k in ("novel_source_id", "content", "character_count",
                                               "content_hash", "created_at", "is_current", "version_number")}
    for changes in (
        {"version_number": 2},  # second current
        {"is_current": False},  # duplicate number
        {"version_number": 0, "is_current": False},
        {"novel_source_id": uuid4()},
        {"version_number": 2, "is_current": False, "character_count": 1},
        {"version_number": 2, "is_current": False, "content": "　\t", "character_count": 2},
    ):
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(NovelVersion.__table__.insert().values(**{**values, **changes}))
    with pytest.raises(IntegrityError, match="immutable"), engine.begin() as conn:
        conn.execute(text("UPDATE novel_versions SET content = content"))
    assert read(client, pid, novel)["content"] == TEXT


def append(engine, pid, novel, content):
    with Session(engine) as s:
        return NovelService(NovelRepository(s)).append_user_edit(
            UUID(pid), UUID(novel["id"]), UUID(novel["version_id"]), content
        )


def test_revision_failure_restores_current_and_does_not_leak(client):
    pid, other = project(client), project(client)
    novel = save(client, pid)
    engine = client.app.state.engine
    with pytest.raises(VersionConflict):
        append(engine, other, novel, "另一项目")
    with engine.begin() as conn:
        conn.execute(text("""CREATE TRIGGER fail_v2 BEFORE INSERT ON novel_versions
                             BEGIN SELECT RAISE(ABORT, 'reject v2'); END"""))
    with pytest.raises(IntegrityError):
        append(engine, pid, novel, "修订稿")
    assert read(client, pid, novel)["content"] == TEXT
    assert listing(client, pid) == [novel]


def test_concurrent_revisions_preserve_original_and_one_current(client):
    pid = project(client)
    novel = save(client, pid)
    engine = client.app.state.engine
    barrier = Barrier(2)

    def submit(content):
        barrier.wait(timeout=5)
        try:
            return append(engine, pid, novel, content)
        except VersionConflict:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(submit, ["人工修改一", "人工修改二"]))
    assert results.count(None) == 1
    current = read(client, pid, novel)
    assert current["current_version"] == 2 and current["origin"] == "user_edit"
    assert UUID(current["version_id"]) in results
    with Session(engine) as s:
        versions = s.scalars(select(NovelVersion).order_by(NovelVersion.version_number)).all()
        assert [(v.is_current, v.content) for v in versions] == [(False, TEXT), (True, current["content"])]


def test_delete_requires_fresh_confirmation_and_cascades_only_own_data(client):
    pid, other = project(client), project(client)
    one, survivor = save(client, pid), save(client, other)
    endpoint = f"/api/projects/{pid}"
    error(client.delete(endpoint), 409, "PROJECT_CONTENTS_CHANGED")
    headers = {**scope(pid), "X-Confirm-Novel-Count": "1"}
    error(client.delete(f"/api/projects/{other}", headers=headers), 404, "PROJECT_NOT_FOUND")
    save(client, pid)
    error(client.delete(endpoint, headers=headers), 409, "PROJECT_CONTENTS_CHANGED")
    assert len(listing(client, pid)) == 2
    append(client.app.state.engine, pid, one, "第二版")
    headers["X-Confirm-Novel-Count"] = "2"
    assert client.delete(endpoint, headers=headers).status_code == 204
    assert read(client, other, survivor)["content"] == TEXT
    with Session(client.app.state.engine) as s:
        assert s.scalars(select(NovelSource.id)).all() == [UUID(survivor["id"])]
        assert s.scalars(select(NovelVersion.id)).all() == [UUID(survivor["version_id"])]


def test_database_outage_protects_manuscripts(tmp_path):
    db = tmp_path / "private" / "test.db"
    pid = str(uuid4())
    with TestClient(create_app(db)) as c:
        for r in (c.get(path(pid), headers=scope(pid)),
                  c.post(path(pid), headers=scope(pid), json=BODY),
                  c.get(f"/api/novel/{uuid4()}/content", headers=scope(pid))):
            error(r, 503, "DATABASE_UNAVAILABLE")
            assert "private" not in r.text and "第一段" not in r.text
        db.parent.mkdir()
        assert save(c, project(c))["current_version"] == 1


def test_large_unicode_text_and_default_paste_metadata(client):
    pid = project(client)
    body = {"title": "春" * 100, "content": TEXT * 4096}
    r = client.post(path(pid), headers=scope(pid), json=body)
    assert r.status_code == 201
    assert r.json()["source_type"] == "paste"
    assert r.json()["character_count"] == len(body["content"])
    assert read(client, pid, r.json(), "/content")["content"] == body["content"]
    assert len(client.get(path(pid), headers=scope(pid)).content) < 2048


def test_source_foreign_key_and_failed_cascade_preserve_project(client):
    engine = client.app.state.engine
    with pytest.raises(IntegrityError), engine.begin() as conn:
        now = datetime.now(UTC)
        conn.execute(NovelSource.__table__.insert().values(
            project_id=uuid4(), title="孤立记录", source_type="paste", created_at=now, updated_at=now,
        ))
    pid = project(client)
    novel = save(client, pid)
    with engine.begin() as conn:
        conn.execute(text("""CREATE TRIGGER prevent_delete BEFORE DELETE ON novel_versions
                             BEGIN SELECT RAISE(FAIL, 'blocked'); END"""))
    r = client.delete(f"/api/projects/{pid}", headers={**scope(pid), "X-Confirm-Novel-Count": "1"})
    error(r, 503, "DATABASE_UNAVAILABLE")
    assert listing(client, pid) == [novel]
    assert read(client, pid, novel)["content"] == TEXT
