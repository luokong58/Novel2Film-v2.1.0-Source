"""SQLite configuration for the local server."""

import os
import sqlite3
from pathlib import Path
from threading import Lock

from dotenv import dotenv_values
from sqlalchemy import Engine, URL, create_engine, event, text

from app.domain import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]


def database_path() -> Path:
    key = "NOVEL2FILM_DB_PATH"
    config = dotenv_values(BACKEND_DIR.parent / ".env")
    value = os.getenv(key) or config.get(key) or "novel2film.sqlite3"
    return BACKEND_DIR / Path(value).expanduser()


def open_database(path: Path) -> Engine:
    url = URL.create("sqlite+pysqlite", database=str(path))
    engine = create_engine(url, connect_args={"timeout": 2}, hide_parameters=True)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection: sqlite3.Connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys = ON")

    return engine


def check_database(engine: Engine) -> None:
    with engine.connect() as connection:
        # Force SQLite to read the actual file header, even with no tables yet.
        connection.execute(text("PRAGMA schema_version")).scalar_one()


class DatabaseSchema:
    """Allow the health endpoint to stay available during a storage outage."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self._ready = False
        self._lock = Lock()

    def ensure_ready(self) -> None:
        with self._lock:
            if not self._ready:
                Base.metadata.create_all(self.engine)
                self._ready = True
