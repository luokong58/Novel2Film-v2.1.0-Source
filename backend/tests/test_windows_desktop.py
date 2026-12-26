import hashlib
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.windows_data import DatabaseError, SCHEMA, backup_database, initialize, prepare_database, validate
from app.windows_server import LocalServer


def test_first_import_backup_and_restart(tmp_path):
    root = tmp_path / "中文 路径"
    initialize(root)
    old = tmp_path / "v2.0.sqlite3"
    with TestClient(create_app(old)) as client:
        assert client.post("/api/projects", json={"name": "演练"}).status_code == 201
    original = hashlib.sha256(old.read_bytes()).digest()
    target = prepare_database(root, old)
    assert hashlib.sha256(old.read_bytes()).digest() == original
    saved, = (root / "backups").glob("*.sqlite3")
    assert validate(saved) == 0 and validate(target) == SCHEMA
    assert prepare_database(root) == target
    with pytest.raises(DatabaseError):
        prepare_database(root, old)
    with closing(sqlite3.connect(backup_database(target, root / "backups"))) as con:
        assert con.execute("SELECT name FROM projects").fetchall() == [("演练",)]
    assert len(list((root / "backups").glob("*.sqlite3"))) == 2


def test_unknown_version_is_preserved(tmp_path):
    initialize(tmp_path)
    target = prepare_database(tmp_path)
    with closing(sqlite3.connect(target)) as con:
        con.execute("PRAGMA user_version=9999")
    before = target.read_bytes()
    with pytest.raises(DatabaseError):
        prepare_database(tmp_path)
    assert target.read_bytes() == before


def test_bad_import_never_becomes_live(tmp_path):
    initialize(tmp_path)
    bad = tmp_path / "wrong.db"
    bad.write_bytes(b"bad database")
    with pytest.raises(sqlite3.DatabaseError):
        prepare_database(tmp_path, bad)
    assert not list((tmp_path / "data").iterdir())


def test_loopback_and_graceful_exit(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html></html>")
    with LocalServer(tmp_path / "a.db", dist) as first, LocalServer(tmp_path / "b.db", dist) as second:
        assert first.url != second.url
        assert first.healthy() and second.healthy()
        address = urlsplit(second.url)
        assert address.hostname == "127.0.0.1"
    assert not first.thread.is_alive() and not second.thread.is_alive()
    with socket.socket() as sock:
        sock.settimeout(1)
        assert sock.connect_ex((address.hostname, address.port)) != 0


def test_rollback_recovery_on_restart(tmp_path):
    initialize(tmp_path)
    database = prepare_database(tmp_path)
    crash = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA cache_size=2')
db.execute('BEGIN IMMEDIATE')
db.execute('CREATE TABLE unfinished(x BLOB)')
db.execute('INSERT INTO unfinished VALUES(zeroblob(250000))')
os._exit(9)
"""
    assert subprocess.run([sys.executable, "-c", crash, database]).returncode == 9
    assert database.with_name(database.name + "-journal").exists()
    assert prepare_database(tmp_path) == database
    assert validate(database, complete=True) == SCHEMA


def test_media_shutdown_only_stops_owned_children(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import time
    from app.services import media_codec
    from app.services.chapters import ChapterError

    monkeypatch.setattr(media_codec, "_exiting", False)
    monkeypatch.setattr(media_codec, "executable", lambda name: sys.executable)
    with ThreadPoolExecutor() as executor:
        result = executor.submit(media_codec.local_command, ["ffmpeg", "-c", "import time;time.sleep(8)"])
        deadline = time.monotonic() + 3
        while not media_codec._active_tools and time.monotonic() < deadline:
            time.sleep(0.01)
        assert len(media_codec._active_tools) == 1
        media_codec.stop_media_processes()
        with pytest.raises(ChapterError):
            result.result(timeout=3)
        assert not media_codec._active_tools
