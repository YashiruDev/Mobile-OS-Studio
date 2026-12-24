"""SQLite access. One short-lived connection per call keeps threading simple."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# Append only. The index + 1 of each entry is its schema version.
MIGRATIONS: tuple[str, ...] = (
    """
    CREATE TABLE operations (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at  TEXT NOT NULL,
        kind        TEXT NOT NULL,
        status      TEXT NOT NULL CHECK (status IN ('success', 'failure')),
        detail      TEXT NOT NULL DEFAULT ''
    );
    """,
)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def migrate(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        current = self.schema_version()
        if current > len(MIGRATIONS):
            raise RuntimeError("Database was created by a newer version of Mobile OS Studio")
        for version, script in enumerate(MIGRATIONS[current:], start=current + 1):
            with self.connect() as conn:
                # One transaction, so a failed migration leaves no partial schema.
                conn.executescript(f"BEGIN; {script} PRAGMA user_version = {version}; COMMIT;")

    def schema_version(self) -> int:
        with self.connect() as conn:
            return conn.execute("PRAGMA user_version").fetchone()[0]

    def record_operation(self, kind: str, status: str, detail: str = "") -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO operations (created_at, kind, status, detail) VALUES (?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), kind, status, detail),
            )

    def list_operations(self, limit: int) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, kind, status, detail FROM operations ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
