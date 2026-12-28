"""User-started downloads with pause, resume, cancel and verification."""

import http.client
import secrets
import shutil
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select

from ..db import Database, now
from ..models import Download
from .catalog import Catalog
from .sources import is_official_url

CHUNK = 256 * 1024
MAX_BYTES = 20 * 1024**3
RUNNING = ("queued", "downloading")  # can be paused or cancelled
ACTIVE = (*RUNNING, "verifying")


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed: Callable[[str], bool]) -> None:
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.allowed(newurl):
            raise urllib.error.URLError("redirected to an unofficial address")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class DownloadManager:
    def __init__(self, database: Database, catalog: Catalog, directory: Callable[[], Path],
                 allowed: Callable[[str, str], bool] = is_official_url) -> None:
        self.database = database
        self.catalog = catalog
        self.directory = directory
        self.allowed = allowed
        self._threads: dict[int, threading.Thread] = {}
        self._stop: dict[int, str] = {}
        self._speed: dict[int, float] = {}
        self._lock = threading.RLock()
        # Anything still marked active was interrupted by a shutdown.
        with database.session() as s:
            for row in s.scalars(select(Download).where(Download.state.in_(ACTIVE))):
                row.state = "paused"

    def list(self) -> list[dict]:
        with self.database.session() as s:
            rows = [r.as_dict() for r in s.scalars(select(Download).order_by(Download.id.desc()))]
        for row in rows:
            row["speed"] = self._speed.get(row["id"], 0) if row["state"] == "downloading" else 0
            row.pop("etag")
        return rows

    def _update(self, download_id: int, **values) -> None:
        with self.database.session() as s:
            row = s.get(Download, download_id)
            for key, value in values.items():
                setattr(row, key, value)
            row.updated_at = now()

    def _get(self, download_id: int) -> Download:
        with self.database.session() as s:
            row = s.get(Download, download_id)
        if row is None:
            raise LookupError("Download not found")
        return row

    def start(self, firmware_id: int) -> int:
        with self._lock:
            record = self.catalog.get(firmware_id)
            if not self.allowed(record.source_url, record.manufacturer):
                raise ValueError("The source is not an official address.")
            with self.database.session() as s:
                for row in s.scalars(select(Download).where(Download.firmware_id == firmware_id)):
                    if row.state in (*ACTIVE, "paused", "failed"):
                        existing = row.id
                        break
                    if row.state == "completed" and Path(row.path).is_file():
                        return row.id
                else:
                    existing = None
            if existing is None:
                directory = self.directory()
                directory.mkdir(parents=True, exist_ok=True)
                # Unique per download, so an earlier file that the user kept is never overwritten.
                path = directory / f"{firmware_id}-{secrets.token_hex(4)}-{record.file_name}"
                row = Download(firmware_id=firmware_id, state="queued", path=str(path), bytes_done=0,
                               total_bytes=record.size_bytes, created_at=now(), updated_at=now())
                with self.database.session() as s:
                    s.add(row)
                existing = row.id
            self._launch(existing)
            return existing

    def _launch(self, download_id: int) -> None:
        thread = self._threads.get(download_id)
        if thread and thread.is_alive():
            return
        self._stop.pop(download_id, None)
        self._update(download_id, state="queued", error="")
        thread = threading.Thread(target=self._run, args=(download_id,), daemon=True)
        self._threads[download_id] = thread
        thread.start()

    def resume(self, download_id: int) -> None:
        with self._lock:
            row = self._get(download_id)
            if row.state not in ("paused", "failed"):
                raise ValueError("Only paused or failed downloads can be resumed.")
            self.start(row.firmware_id)

    def pause(self, download_id: int) -> None:
        with self._lock:
            if self._get(download_id).state not in RUNNING:
                raise ValueError("This download is not running.")
            self._stop[download_id] = "paused"

    def cancel(self, download_id: int) -> None:
        with self._lock:
            row = self._get(download_id)
            if row.state in ("completed", "verifying"):
                raise ValueError("This download has already been received.")
            self._stop[download_id] = "cancelled"
            thread = self._threads.get(download_id)
            if not thread or not thread.is_alive():
                Path(f"{row.path}.part").unlink(missing_ok=True)
                self._update(download_id, state="cancelled", bytes_done=0)

    def wait(self, download_id: int, timeout: float = 30) -> None:
        thread = self._threads.get(download_id)
        if thread:
            thread.join(timeout)

    def shutdown(self) -> None:
        for download_id, thread in list(self._threads.items()):
            if thread.is_alive():
                self._stop[download_id] = "paused"
                thread.join(2)

    def _run(self, download_id: int) -> None:
        row = self._get(download_id)
        final, part = Path(row.path), Path(f"{row.path}.part")
        try:
            record = self.catalog.get(row.firmware_id)
            # A final file without a partial one was received before the app closed.
            received = final.is_file() and not part.exists()
            complete = part.is_file() and row.total_bytes and part.stat().st_size == row.total_bytes
            if not received and not complete:
                self._transfer(download_id, row, record, part)
            self._finish(download_id, record.id, final, part, received)
        except urllib.error.HTTPError as error:
            if error.code == 416:  # the partial file no longer matches the server's copy
                part.unlink(missing_ok=True)
            self._update(download_id, state="failed", error=f"The server returned {error.code}. Resume to retry.")
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as error:
            reason = getattr(error, "reason", None) or error
            self._update(download_id, state="failed", error=f"Download stopped: {reason}"[:300])
        except Exception as error:  # a worker must never die leaving the row "downloading"
            self._update(download_id, state="failed", error=f"Unexpected error: {type(error).__name__}")

    def _finish(self, download_id: int, firmware_id: int, final: Path, part: Path, received: bool) -> None:
        with self._lock:  # no pause or cancel can slip in between the check and the new state
            stop = self._stop.get(download_id)
            if stop == "cancelled":
                part.unlink(missing_ok=True)
                self._update(download_id, state="cancelled", bytes_done=0)
                return
            if stop == "paused":
                self._update(download_id, state="paused")
                return
            self._update(download_id, state="verifying")
        if not received:
            if final.exists():
                raise OSError("a file with this name already exists")
            part.replace(final)
        status = self.catalog.verify_file(firmware_id, final)
        failed = status.startswith("failed")
        if failed:
            final.unlink(missing_ok=True)
            self._update(download_id, state="failed", error=status, bytes_done=0)
        else:
            self._update(download_id, state="completed", bytes_done=final.stat().st_size)
        self.database.record_operation(
            "firmware.verify", "failure" if failed else "success", status, "non-destructive")

    def _transfer(self, download_id: int, row: Download, record, part: Path) -> None:
        def allowed(url: str) -> bool:
            return self.allowed(url, record.manufacturer)

        offset = part.stat().st_size if part.exists() else 0
        headers = {"User-Agent": "MobileOSStudio"}
        # Resume only when the server can prove the file is unchanged.
        if offset and row.etag:
            headers |= {"Range": f"bytes={offset}-", "If-Range": row.etag}
        opener = urllib.request.build_opener(_CheckedRedirects(allowed))
        with opener.open(urllib.request.Request(record.source_url, headers=headers), timeout=30) as response:
            if response.status == 206:
                if not (response.headers.get("Content-Range") or "").startswith(f"bytes {offset}-"):
                    raise ValueError("the server resumed at the wrong position")
            else:
                offset = 0
            length = response.headers.get("Content-Length")
            total = offset + int(length) if length else record.size_bytes
            if total and total > MAX_BYTES:
                raise ValueError("the file is larger than the 20 GB limit")
            if total and shutil.disk_usage(part.parent).free < total - offset:
                raise OSError("not enough free disk space")
            etag = response.headers.get("ETag")
            self._update(download_id, state="downloading", total_bytes=total, bytes_done=offset,
                         etag=etag if etag and not etag.startswith("W/") else None)
            done, mark, mark_bytes = offset, time.monotonic(), offset
            with part.open("ab" if offset else "wb") as handle:
                while download_id not in self._stop and (chunk := response.read(CHUNK)):
                    handle.write(chunk)
                    done += len(chunk)
                    if done > MAX_BYTES:
                        raise ValueError("the file is larger than the 20 GB limit")
                    elapsed = time.monotonic() - mark
                    if elapsed >= 0.5:
                        self._speed[download_id] = (done - mark_bytes) / elapsed
                        self._update(download_id, bytes_done=done)
                        mark, mark_bytes = time.monotonic(), done
            self._update(download_id, bytes_done=done)
            if download_id not in self._stop and total and done != total:
                raise ValueError("the connection closed before the file was complete")
