import hmac
import sqlite3

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import Settings
from .db import Database
from .devices.history import DeviceHistory
from .devices.runner import CommandRunner
from .devices.service import DeviceService

VERSION = "0.2.0"


def create_app(settings: Settings, device_service: DeviceService | None = None) -> FastAPI:
    database = Database(settings.database_path)
    database.migrate()
    database.record_operation("app.start", "success", f"Backend {VERSION} started")

    devices = device_service or DeviceService(CommandRunner())
    history = DeviceHistory(database)

    bearer = HTTPBearer(auto_error=False)

    def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
        supplied = credentials.credentials if credentials else ""
        if not hmac.compare_digest(supplied.encode(), settings.api_token.encode()):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unauthorized")

    app = FastAPI(
        title="Mobile OS Studio backend",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        dependencies=[Depends(require_token)],
    )
    # Rejects DNS-rebinding requests that reach loopback under another hostname.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

    @app.get("/api/health")
    def health() -> dict:
        try:
            db_state = {"ok": True, "schemaVersion": database.schema_version()}
        except sqlite3.Error:
            db_state = {"ok": False, "schemaVersion": None}
        return {"version": VERSION, "database": db_state}

    @app.get("/api/operations")
    def operations(limit: int = Query(20, ge=1, le=100)) -> list[dict]:
        return database.list_operations(limit)

    @app.get("/api/devices")
    def list_devices() -> dict:
        snapshot = devices.scan()
        history.observe(snapshot)
        visible = [{k: v for k, v in d.items() if not k.startswith("_")} for d in snapshot["devices"]]
        return {**snapshot, "devices": visible}

    return app
