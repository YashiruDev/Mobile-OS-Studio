import hmac
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import VERSION, reports
from .config import Settings
from .db import Database
from .devices.history import DeviceHistory
from .devices.runner import CommandRunner
from .devices.service import DeviceService
from .firmware import compatibility
from .firmware.catalog import Catalog
from .firmware.downloads import DownloadManager
from .firmware.sources import OFFICIAL_LINKS
from .safety import OperationBlocked, SafetyEngine
from .settings_store import SettingsStore


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FirmwareInput(Strict):
    manufacturer: str = Field(min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=40)
    region: str = Field(min_length=1, max_length=40)
    build: str = Field(min_length=1, max_length=120)
    android_version: str = Field(min_length=1, max_length=20)
    package_type: str = Field(max_length=30)
    source_url: str = Field(min_length=8, max_length=2000)
    size_bytes: int | None = Field(None, gt=0, le=20 * 1024**3)
    sha256: str | None = Field(None, max_length=80)


class FileInput(Strict):
    path: str = Field(min_length=1, max_length=1000)


def _public(snapshot: dict) -> dict:
    """Drop private fields (serial numbers and history keys)."""
    visible = [{k: v for k, v in d.items() if not k.startswith("_")} for d in snapshot["devices"]]
    return {**snapshot, "devices": visible}


def create_app(settings: Settings, device_service: DeviceService | None = None,
               download_manager: DownloadManager | None = None) -> FastAPI:
    database = Database(settings.database_path)
    database.migrate()
    database.record_operation("app.start", "success", f"Backend {VERSION} started")
    if database.recovered_from:
        database.record_operation(
            "database.recover", "failure", f"A damaged database was set aside as {database.recovered_from.name}")

    store = SettingsStore(database, settings.data_dir)
    safety = SafetyEngine(database)
    devices = device_service or DeviceService(CommandRunner(lambda: store.all()["platform_tools_dir"]))
    history = DeviceHistory(database, store.device_key_salt())
    catalog = Catalog(database)
    downloads = download_manager or DownloadManager(database, catalog, store.download_dir)

    bearer = HTTPBearer(auto_error=False)

    def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
        supplied = credentials.credentials if credentials else ""
        if not hmac.compare_digest(supplied.encode(), settings.api_token.encode()):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unauthorized")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        downloads.shutdown()
        database.close()

    app = FastAPI(title="Mobile OS Studio backend", docs_url=None, redoc_url=None, openapi_url=None,
                  dependencies=[Depends(require_token)], lifespan=lifespan)
    # Rejects DNS-rebinding requests that reach loopback under another hostname.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

    def error_handler(code: int):
        def handle(_request: Request, error: Exception) -> JSONResponse:
            return JSONResponse({"detail": str(error)}, code)
        return handle

    app.add_exception_handler(ValueError, error_handler(400))
    app.add_exception_handler(LookupError, error_handler(404))
    app.add_exception_handler(OperationBlocked, error_handler(403))

    def scan() -> dict:
        snapshot = devices.scan()
        history.observe(snapshot)
        return snapshot

    @app.get("/api/health")
    def health() -> dict:
        try:
            db_state = {"ok": True, "schemaVersion": database.revision()}
        except sqlite3.Error:
            db_state = {"ok": False, "schemaVersion": None}
        return {"version": VERSION, "database": db_state}

    @app.get("/api/operations")
    def operations(limit: int = Query(100, ge=1, le=500)) -> list[dict]:
        return database.list_operations(limit)

    @app.get("/api/operations/catalog")
    def operation_catalog() -> list[dict]:
        return safety.catalog()

    @app.get("/api/devices")
    def list_devices() -> dict:
        return _public(scan())

    @app.get("/api/devices/history")
    def device_history() -> list[dict]:
        return history.list()

    @app.delete("/api/devices/history")
    def clear_history() -> list[dict]:
        history.clear()
        return []

    @app.get("/api/report")
    def report(format: Literal["json", "txt"] = "json") -> dict:
        def make() -> dict:
            data = reports.build(database, _public(scan()))
            content = reports.as_text(data) if format == "txt" else reports.json.dumps(data, indent=2)
            return {"format": format, "content": content}
        return safety.run("report.export", make, format)

    @app.get("/api/links")
    def links() -> list[dict]:
        return OFFICIAL_LINKS

    @app.get("/api/firmware")
    def firmware_list() -> list[dict]:
        snapshot = devices.scan()
        confirmed = [d for d in snapshot["devices"] if d["identification"]["status"] == "confirmed"]
        device = confirmed[0] if len(confirmed) == 1 else None
        values = {d["label"]: d["value"] for d in (device or {}).get("diagnostics") or []}
        region = values.get("Region mark (unverified meaning)")
        return [
            {**row, "compatibility": compatibility.check(row, device, region, values.get("Android version"))}
            for row in catalog.list()
        ]

    @app.post("/api/firmware")
    def firmware_add(data: FirmwareInput) -> dict:
        return safety.run("firmware.add", lambda: catalog.add(data.model_dump()), data.model)

    @app.delete("/api/firmware/{firmware_id}")
    def firmware_remove(firmware_id: int) -> dict:
        safety.run("firmware.remove", lambda: catalog.remove(firmware_id), f"record {firmware_id}")
        return {"ok": True}

    @app.post("/api/firmware/{firmware_id}/verify")
    def firmware_verify(firmware_id: int, data: FileInput) -> dict:
        path = Path(data.path)
        if not path.is_absolute() or data.path.startswith("\\\\"):
            raise ValueError("Choose a file on this computer.")
        result = safety.run("firmware.verify", lambda: catalog.verify_file(firmware_id, path),
                            f"record {firmware_id}")
        return {"status": result}

    @app.post("/api/firmware/{firmware_id}/download")
    def firmware_download(firmware_id: int) -> dict:
        return {"id": safety.run("firmware.download", lambda: downloads.start(firmware_id), f"record {firmware_id}")}

    @app.get("/api/downloads")
    def download_list() -> list[dict]:
        return downloads.list()

    @app.post("/api/downloads/{download_id}/{action}")
    def download_action(download_id: int, action: Literal["pause", "resume", "cancel"]) -> dict:
        getattr(downloads, action)(download_id)
        database.record_operation(f"firmware.download.{action}", "success", f"download {download_id}",
                                  "non-destructive")
        return {"ok": True}

    @app.get("/api/settings")
    def get_settings() -> dict:
        return store.all()

    @app.put("/api/settings")
    def put_settings(changes: dict[str, str]) -> dict:
        return safety.run("settings.update", lambda: store.update(changes), ", ".join(sorted(changes)))

    return app
