"""Per-user desktop state and validated, non-overwriting SQLite snapshots."""
import logging
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import uuid4

from app.core.database import Base, DatabaseSchema, open_database
from app.domain.run import Run  # register the studio table before inspecting metadata

SCHEMA = 2100


class DatabaseError(Exception):
    """Only fixed user-facing messages are allowed here."""


def initialize(root: Path):
    for name in ("data", "media", "exports", "logs", "backups", "config"):
        (root / name).mkdir(parents=True, exist_ok=True)
    # This dedicated logger never receives HTTP requests, exception text, or SQL.
    log = logging.Logger("Novel2Film", level=logging.INFO)
    handler = RotatingFileHandler(root / "logs" / "desktop.log", maxBytes=262144,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    return log


def read_only(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)


def validate(path, *, complete=False):
    with closing(read_only(path)) as connection:
        connection.execute("PRAGMA trusted_schema=OFF")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, SCHEMA):
            raise DatabaseError("数据库版本不兼容，请用创建此库的版本或更新版本打开。")
        tables = {name for (name,) in connection.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )}
        known = Base.metadata.tables
        if "projects" not in tables or tables.difference(known):
            raise DatabaseError("无法识别该数据库。请确认选择的是 Novel2Film 旧库或备份。")
        if (complete or version == SCHEMA) and tables != set(known):
            raise DatabaseError("数据库缺少必要的数据表，请保留原文件并从完整备份恢复。")
        for table in tables:
            columns = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
            if set(known[table].columns.keys()) != columns:
                raise DatabaseError("数据库字段与当前版本不兼容，请保留原文件。")
        if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise DatabaseError("SQLite 完整性检查失败，请保留原文件并从备份恢复。")
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise DatabaseError("数据库关联检查失败，请保留原文件并从备份恢复。")
        return version


def snapshot(source, target):
    deadline = time.monotonic() + 120

    def check_time(status, remaining, total):
        if time.monotonic() >= deadline:
            raise TimeoutError("SQLite backup timeout")

    with closing(read_only(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst, pages=512, progress=check_time)
        dst.execute("PRAGMA journal_mode=DELETE")


def backup_database(source, directory):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"Novel2Film-{stamp}-{uuid4().hex[:10]}"
    target = directory / (name + ".sqlite3")
    partial = directory / (name + ".partial")
    try:
        snapshot(source, partial)
        validate(partial)
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def initialize_schema(path):
    engine = open_database(path)
    try:
        DatabaseSchema(engine).ensure_ready()
        with engine.begin() as connection:
            connection.exec_driver_sql(f"PRAGMA user_version={SCHEMA}")
    finally:
        engine.dispose()
    validate(path, complete=True)


def prepare_database(root, source=None):
    database = root / "data" / "novel2film.sqlite3"
    if database.exists():
        if source is not None:
            raise DatabaseError("桌面数据库已存在，导入已停止。请先备份并按使用手册的恢复步骤操作。")
        # A hot rollback journal needs a writable connection after a power loss.
        # Only SQLite's own recovery may run here, never on the import source.
        if Path(str(database) + "-journal").exists():
            with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=rw", uri=True)) as con:
                con.execute("PRAGMA schema_version").fetchone()
        if validate(database) == 0:
            backup_database(database, root / "backups")
            initialize_schema(database)
        return database

    if any(Path(str(database) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise DatabaseError("检测到遗留数据库日志。请先按使用手册将原库及日志放在一起备份。")
    partial = database.with_suffix(f".{uuid4().hex}.partial")
    try:
        if source is not None:
            validate(source)
            backup = backup_database(source, root / "backups")
            snapshot(backup, partial)
        initialize_schema(partial)
        # Windows rename fails if another process has already created the target.
        partial.rename(database)
    finally:
        partial.unlink(missing_ok=True)
    return database
