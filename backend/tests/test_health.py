from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import database
from app.main import create_app


def test_healthy_api_uses_sqlite(tmp_path: Path) -> None:
    db = tmp_path / "创作 项目.sqlite3"
    with TestClient(create_app(db)) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.json() == {
            "service": "novel2film",
            "status": "ok",
            "database": "ok",
        }
        assert db.is_file()
        assert client.post("/api/health").status_code == 405


@pytest.mark.parametrize("failure", ["missing_directory", "invalid_file"])
def test_unavailable_database_is_reported_without_paths(tmp_path: Path, failure: str) -> None:
    db = tmp_path / "private.sqlite3"
    if failure == "missing_directory":
        db = tmp_path / "missing" / db.name
    else:
        db.write_bytes(b"This file is not a SQLite database.")
    with TestClient(create_app(db)) as client:
        response = client.get("/api/health")
        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"
        assert response.json() == {
            "service": "novel2film",
            "status": "error",
            "database": "unavailable",
        }


def test_database_path_priority(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    backend = tmp_path / "backend"
    monkeypatch.setattr(database, "BACKEND_DIR", backend)
    monkeypatch.delenv("NOVEL2FILM_DB_PATH", raising=False)
    assert database.database_path() == backend / "novel2film.sqlite3"
    (tmp_path / ".env").write_text("NOVEL2FILM_DB_PATH=local.db", encoding="utf-8")
    assert database.database_path() == backend / "local.db"
    monkeypatch.setenv("NOVEL2FILM_DB_PATH", str(tmp_path / "override.db"))
    assert database.database_path() == tmp_path / "override.db"
