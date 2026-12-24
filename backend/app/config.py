import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

MIN_TOKEN_LENGTH = 32


@dataclass(frozen=True)
class Settings:
    api_token: str
    data_dir: Path

    @property
    def database_path(self) -> Path:
        return self.data_dir / "mobile_os_studio.db"


def load_settings(env: Mapping[str, str] = os.environ) -> Settings:
    token = env.get("MOS_API_TOKEN", "")
    if len(token) < MIN_TOKEN_LENGTH:
        raise RuntimeError(f"MOS_API_TOKEN must be at least {MIN_TOKEN_LENGTH} characters")
    data_dir = env.get("MOS_DATA_DIR", "")
    if not data_dir:
        raise RuntimeError("MOS_DATA_DIR is required")
    return Settings(api_token=token, data_dir=Path(data_dir))
