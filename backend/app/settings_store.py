import secrets
from pathlib import Path

from .db import Database
from .models import Setting

DEFAULTS = {"theme": "system", "scan_interval": "5", "download_dir": "", "platform_tools_dir": ""}


class SettingsStore:
    def __init__(self, database: Database, data_dir: Path) -> None:
        self.database = database
        self.data_dir = data_dir

    def _get(self, key: str) -> str | None:
        with self.database.session() as s:
            row = s.get(Setting, key)
            return row.value if row else None

    def _put(self, key: str, value: str) -> None:
        with self.database.session() as s:
            s.merge(Setting(key=key, value=value))

    def all(self) -> dict[str, str]:
        return {key: self._get(key) if self._get(key) is not None else default for key, default in DEFAULTS.items()}

    def update(self, changes: dict[str, str]) -> dict[str, str]:
        for key, value in changes.items():
            if key == "theme" and value not in ("system", "dark", "light"):
                raise ValueError("Unknown theme")
            if key == "scan_interval" and value not in ("3", "5", "10", "30"):
                raise ValueError("Unsupported scan interval")
            if key in ("download_dir", "platform_tools_dir") and value:
                path = Path(value)
                if not path.is_absolute() or not path.is_dir():
                    raise ValueError("Choose an existing folder")
                if str(path).startswith("\\\\"):
                    raise ValueError("Network folders are not supported")
            if key not in DEFAULTS:
                raise ValueError("Unknown setting")
        for key, value in changes.items():
            self._put(key, value)
        return self.all()

    def download_dir(self) -> Path:
        return Path(self.all()["download_dir"] or self.data_dir / "firmware")

    def device_key_salt(self) -> bytes:
        """Per-installation salt, so stored device keys cannot be matched to serials elsewhere."""
        value = self._get("device_key_salt")
        if not value:
            value = secrets.token_hex(32)
            self._put("device_key_salt", value)
        return bytes.fromhex(value)
