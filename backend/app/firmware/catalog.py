"""Firmware records. The app ships with none and never invents one."""

import hashlib
import re
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from sqlalchemy import select

from ..db import Database, now
from ..models import Download, Firmware
from .sources import is_official_url

SHA256 = re.compile(r"^[0-9a-f]{64}$")
PACKAGE_TYPES = ("full OTA", "incremental OTA", "service package", "unknown")


def safe_file_name(url: str) -> str:
    name = PurePosixPath(unquote(urlsplit(url).path)).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")[-100:]
    return name or "firmware.bin"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


class Catalog:
    def __init__(self, database: Database) -> None:
        self.database = database

    def list(self) -> list[dict]:
        with self.database.session() as s:
            return [r.as_dict() for r in s.scalars(select(Firmware).order_by(Firmware.id.desc()))]

    def get(self, firmware_id: int) -> Firmware:
        with self.database.session() as s:
            row = s.get(Firmware, firmware_id)
        if row is None:
            raise LookupError("Firmware record not found")
        return row

    def add(self, data: dict) -> dict:
        if not is_official_url(data["source_url"], data["manufacturer"]):
            raise ValueError("The source must be an https address on an official manufacturer website.")
        sha = (data.get("sha256") or "").strip().lower() or None
        if sha and not SHA256.match(sha):
            raise ValueError("SHA-256 must be 64 hexadecimal characters.")
        if data["package_type"] not in PACKAGE_TYPES:
            raise ValueError("Unknown package type.")
        row = Firmware(
            **{k: data[k].strip() for k in ("manufacturer", "model", "region", "build", "android_version",
                                            "package_type", "source_url")},
            size_bytes=data.get("size_bytes"), sha256=sha, file_name=safe_file_name(data["source_url"]),
            trust="user-supplied", verification="not verified", added_at=now(),
        )
        with self.database.session() as s:
            s.add(row)
        return row.as_dict()

    def remove(self, firmware_id: int) -> None:
        with self.database.session() as s:
            row = s.get(Firmware, firmware_id)
            if row is None:
                raise LookupError("Firmware record not found")
            if s.scalar(select(Download.id).where(Download.firmware_id == firmware_id,
                                                  Download.state.in_(("queued", "downloading", "verifying")))):
                raise ValueError("Cancel the active download first.")
            for download in s.scalars(select(Download).where(Download.firmware_id == firmware_id)):
                s.delete(download)
            s.delete(row)

    def verify_file(self, firmware_id: int, path: Path) -> str:
        """Compare a file with the record. Returns the new verification status."""
        record = self.get(firmware_id)
        if not path.is_file():
            raise ValueError("The file does not exist.")
        if record.size_bytes and path.stat().st_size != record.size_bytes:
            status = "failed: size does not match"
        elif not record.sha256:
            status = "cannot verify: no published SHA-256"
        elif sha256_of(path) != record.sha256:
            status = "failed: SHA-256 does not match"
        else:
            status = "SHA-256 matches"
        with self.database.session() as s:
            row = s.get(Firmware, firmware_id)
            row.verification = status
            row.local_path = str(path) if status == "SHA-256 matches" else None
        return status
