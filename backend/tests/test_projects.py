from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from app.main import create_app


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "项目测试 数据.sqlite3"


@pytest.fixture
def client(db: Path):
    with TestClient(create_app(db)) as test_client:
        yield test_client


def create(client: TestClient, name: str, **fields) -> dict:
    response = client.post("/api/projects", json={"name": name, **fields})
    assert response.status_code == 201
    return response.json()


def test_create_project(client: TestClient) -> None:
    before = datetime.now(UTC)
    result = create(client, "  海风  ", description="  第一行\n第二行  ")
    assert set(result) == {"id", "name", "description", "created_at", "updated_at"}
    assert UUID(result["id"]).version == 4
    assert result["name"] == "海风"
    assert result["description"] == "第一行\n第二行"
    assert result["created_at"] == result["updated_at"]
    created = datetime.fromisoformat(result["created_at"])
    assert created.tzinfo is UTC
    assert before <= created <= datetime.now(UTC)


def test_list_multiple_projects_newest_first(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # Even on machines with a coarse system clock the two test writes must be distinct.
    moments = iter(datetime(2026, 12, day, tzinfo=UTC) for day in (17, 18))
    monkeypatch.setattr("app.services.projects.utc_now", lambda: next(moments))
    assert client.get("/api/projects").json() == []
    first = create(client, "灯塔")
    second = create(client, "灯塔", description="另一版")
    assert first["id"] != second["id"]
    assert first["description"] is None
    response = client.get("/api/projects")
    assert response.status_code == 200
    assert response.json() == [second, first]


def test_detail_and_limits(client: TestClient) -> None:
    project = create(client, "月" * 100, description="🌊" * 1000)
    response = client.get(f"/api/projects/{project['id']}")
    assert response.status_code == 200
    assert response.json() == project


@pytest.mark.parametrize("description", [None, "", "  \n"])
def test_optional_description(client: TestClient, description: str | None) -> None:
    assert create(client, "潮汐", description=description)["description"] is None


@pytest.mark.parametrize(("project_id", "status", "code"), [
    (str(uuid4()), 404, "PROJECT_NOT_FOUND"),
    ("not-a-uuid", 422, "INVALID_PROJECT_ID"),
])
def test_detail_error(client: TestClient, project_id: str, status: int, code: str) -> None:
    response = client.get(f"/api/projects/{project_id}")
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["message"]


@pytest.mark.parametrize("name", ["", "   ", "\t\n　", "\u200b", "浪" * 101, None, 42, "a\0b"])
def test_invalid_name_never_persisted(client: TestClient, name) -> None:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_PROJECT_NAME"
    assert response.json()["error"]["message"]
    assert client.get("/api/projects").json() == []


@pytest.mark.parametrize(("payload", "code"), [
    ({}, "INVALID_PROJECT_NAME"),
    ({"name": "灯塔", "id": "private"}, "INVALID_REQUEST"),
    ({"name": "窗", "description": "x" * 1001}, "INVALID_DESCRIPTION"),
])
def test_invalid_body(client: TestClient, payload: dict, code: str) -> None:
    response = client.post("/api/projects", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert "private" not in response.text
    assert client.get("/api/projects").json() == []


def test_restart_reopens_existing_sqlite_database(db: Path) -> None:
    db.touch()  # Task 001 can leave a valid empty file.
    with TestClient(create_app(db)) as first:
        project = create(first, "海上日出", description="第二稿")
        assert inspect(first.app.state.engine).has_table("projects")
    with TestClient(create_app(db)) as second:
        assert second.get("/api/projects").json() == [project]
        assert second.get(f"/api/projects/{project['id']}").json() == project
        assert second.get("/api/health").status_code == 200


def test_database_failure_and_recovery(tmp_path: Path) -> None:
    db = tmp_path / "private" / "secret.db"
    with TestClient(create_app(db)) as client:
        for response in (
            client.get("/api/projects"),
            client.get(f"/api/projects/{uuid4()}"),
            client.post("/api/projects", json={"name": "不应回显的内容"}),
        ):
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
            assert response.json()["error"]["message"]
            assert "private" not in response.text
            assert "不应回显的内容" not in response.text
        db.parent.mkdir()
        assert client.get("/api/projects").json() == []
        assert create(client, "恢复")["name"] == "恢复"


def test_failed_write_rolls_back_and_can_retry(client: TestClient) -> None:
    saved = create(client, "已保存")
    engine = client.app.state.engine
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TRIGGER block_insert AFTER INSERT ON projects
            BEGIN SELECT RAISE(FAIL, 'private SQLite error'); END
        """))
    response = client.post("/api/projects", json={"name": "待重试"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "private" not in response.text
    assert "待重试" not in response.text
    assert client.get("/api/projects").json() == [saved]
    with engine.begin() as connection:
        connection.execute(text("DROP TRIGGER block_insert"))
    retried = create(client, "待重试")
    assert {p["id"] for p in client.get("/api/projects").json()} == {saved["id"], retried["id"]}


def test_update_project_name_and_description(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    moments = iter(datetime(2026, 12, day, tzinfo=UTC) for day in (18, 19))
    monkeypatch.setattr("app.services.projects.utc_now", lambda: next(moments))
    project = create(client, "旧名称", description="旧描述")
    before = project["updated_at"]
    assert before == "2026-12-18T00:00:00Z"
    response = client.patch(f"/api/projects/{project['id']}", json={
        "name": "  新名称  ", "description": "  新描述  ",
    })
    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == project["id"]
    assert updated["name"] == "新名称"
    assert updated["description"] == "新描述"
    assert updated["created_at"] == project["created_at"]
    assert updated["updated_at"] > before
    assert updated["updated_at"] == "2026-12-19T00:00:00Z"
    assert client.get(f"/api/projects/{project['id']}").json() == updated


def test_update_can_clear_description_without_changing_name(client: TestClient) -> None:
    project = create(client, "保持名称", description="之后清空")
    response = client.patch(f"/api/projects/{project['id']}", json={"description": None})
    assert response.status_code == 200
    assert response.json()["name"] == "保持名称"
    assert response.json()["description"] is None


def test_updated_project_persists_after_backend_restart(db: Path) -> None:
    with TestClient(create_app(db)) as first:
        project = create(first, "初始名称", description="初始描述")
        response = first.patch(f"/api/projects/{project['id']}", json={
            "name": "重启后名称", "description": "持久化后的描述",
        })
        assert response.status_code == 200
        updated = response.json()
    with TestClient(create_app(db)) as second:
        assert second.get(f"/api/projects/{project['id']}").json() == updated


@pytest.mark.parametrize(("payload", "code"), [
    ({}, "INVALID_REQUEST"),
    ({"name": None}, "INVALID_PROJECT_NAME"),
    ({"name": "   "}, "INVALID_PROJECT_NAME"),
    ({"name": "新名称", "extra": "no"}, "INVALID_REQUEST"),
    ({"description": "x" * 1001}, "INVALID_DESCRIPTION"),
])
def test_invalid_project_update(client: TestClient, payload: dict, code: str) -> None:
    project = create(client, "原项目", description="保持不变")
    response = client.patch(f"/api/projects/{project['id']}", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert client.get(f"/api/projects/{project['id']}").json() == project


@pytest.mark.parametrize("method", ["patch", "delete"])
@pytest.mark.parametrize(("project_id", "status", "code"), [
    (str(uuid4()), 404, "PROJECT_NOT_FOUND"),
    ("not-a-uuid", 422, "INVALID_PROJECT_ID"),
])
def test_update_and_delete_missing_or_invalid_id(
    client: TestClient, method: str, project_id: str, status: int, code: str,
) -> None:
    endpoint = f"/api/projects/{project_id}"
    response = client.patch(endpoint, json={"name": "改名"}) if method == "patch" else client.delete(endpoint)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_delete_project_removes_only_target(client: TestClient) -> None:
    target = create(client, "同名改编版本")
    survivor = create(client, "同名改编版本")
    response = client.delete(f"/api/projects/{target['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/projects/{target['id']}").status_code == 404
    assert client.get("/api/projects").json() == [survivor]


def test_update_and_delete_database_failures_roll_back(client: TestClient) -> None:
    project = create(client, "数据库保护")
    engine = client.app.state.engine
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TRIGGER block_update BEFORE UPDATE ON projects
            BEGIN SELECT RAISE(FAIL, 'private update error'); END
        """))
    update = client.patch(f"/api/projects/{project['id']}", json={"name": "不能修改"})
    assert update.status_code == 503
    assert update.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert client.get(f"/api/projects/{project['id']}").json() == project
    with engine.begin() as connection:
        connection.execute(text("DROP TRIGGER block_update"))
        connection.execute(text("""
            CREATE TRIGGER block_delete BEFORE DELETE ON projects
            BEGIN SELECT RAISE(FAIL, 'private delete error'); END
        """))
    delete = client.delete(f"/api/projects/{project['id']}")
    assert delete.status_code == 503
    assert delete.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert client.get(f"/api/projects/{project['id']}").json() == project
