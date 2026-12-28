"""SQLite storage through SQLAlchemy, with Alembic migrations."""

import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from .models import Operation

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR).replace("%", "%%"))
    return config


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.recovered_from: Path | None = None
        self.engine = create_engine(f"sqlite:///{path}", connect_args={"timeout": 10})

    @contextmanager
    def session(self) -> Iterator[Session]:
        with Session(self.engine, expire_on_commit=False) as session, session.begin():
            yield session

    def revision(self) -> str | None:
        with self.engine.connect() as conn:
            if not conn.execute(text("SELECT 1 FROM sqlite_master WHERE name = 'alembic_version'")).first():
                return None
            return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()

    def _is_damaged(self) -> bool:
        if not self.path.exists():
            return False
        try:
            conn = sqlite3.connect(self.path)
            try:
                return conn.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            finally:
                conn.close()
        except sqlite3.OperationalError:
            raise  # locked or unreadable is not damage; never move the file for that
        except sqlite3.DatabaseError:
            return True

    def migrate(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self._is_damaged():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            self.recovered_from = self.path.with_name(f"{self.path.name}.damaged-{stamp}")
            self.path.replace(self.recovered_from)

        script = ScriptDirectory.from_config(_config())
        head = script.get_current_head()
        current = self.revision() if self.path.exists() else None
        if current and current not in {r.revision for r in script.walk_revisions()}:
            raise RuntimeError("Database was created by a newer version of Mobile OS Studio")
        if current == head:
            return
        if self.path.exists() and self.path.stat().st_size:
            shutil.copy2(self.path, self.path.with_name(f"{self.path.name}.bak"))
        config = _config()
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")

    def record_operation(self, kind: str, status: str, detail: str = "", risk: str = "read-only") -> None:
        with self.session() as s:
            s.add(Operation(created_at=now(), kind=kind, status=status, detail=detail[:500], risk=risk))

    def list_operations(self, limit: int) -> list[dict]:
        with self.session() as s:
            rows = s.scalars(select(Operation).order_by(Operation.id.desc()).limit(limit))
            return [row.as_dict() for row in rows]

    def close(self) -> None:
        self.engine.dispose()
