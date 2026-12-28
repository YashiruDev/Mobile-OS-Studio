"""Every operation the app knows about, with its risk. Unlisted or disabled ones never run."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import TypeVar

from .db import Database

T = TypeVar("T")


@dataclass(frozen=True)
class OperationSpec:
    name: str
    title: str
    description: str
    risk: str  # read-only | non-destructive | destructive | restricted
    permissions: str
    compatibility: str
    enabled: bool = True


def _op(name, title, description, risk, permissions="None", compatibility="Any device", enabled=True):
    return OperationSpec(name, title, description, risk, permissions, compatibility, enabled)


OPERATIONS = {
    spec.name: spec
    for spec in (
        _op("device.scan", "Scan devices", "List USB, ADB and Fastboot devices.", "read-only"),
        _op("report.export", "Create diagnostic report", "Summarize the latest scan.", "read-only"),
        _op("firmware.add", "Add firmware record", "Store details of a package.", "non-destructive", "User request"),
        _op("firmware.remove", "Remove firmware record", "Remove a catalog entry. Files are kept.",
            "non-destructive", "User request"),
        _op("firmware.download", "Download firmware", "Save a package from an official source.",
            "non-destructive", "User request", "Official source only"),
        _op("firmware.verify", "Verify firmware file", "Compare a file with its SHA-256.", "non-destructive",
            "User request"),
        _op("settings.update", "Change settings", "Change application preferences.", "non-destructive",
            "User request"),
        _op("firmware.flash", "Flash firmware", "Write a package to a phone.", "destructive",
            "Not available", "No verified procedure", enabled=False),
        _op("device.wipe", "Erase or format", "Delete data on a phone.", "destructive", "Not available",
            enabled=False),
        _op("bootloader.unlock", "Unlock bootloader", "Weaken the phone's boot security.", "restricted",
            "Not available", enabled=False),
        _op("security.bypass", "Bypass locks or account checks",
            "FRP, account, password and screen-lock bypass are never provided.", "restricted",
            "Never", enabled=False),
    )
}


class OperationBlocked(Exception):
    pass


class SafetyEngine:
    def __init__(self, database: Database) -> None:
        self.database = database

    def catalog(self) -> list[dict]:
        return [asdict(spec) for spec in OPERATIONS.values()]

    def run(self, name: str, action: Callable[[], T], detail: str = "") -> T:
        spec = OPERATIONS.get(name)
        if spec is None or not spec.enabled:
            risk = spec.risk if spec else "restricted"
            self.database.record_operation(name, "blocked", "This operation is disabled.", risk)
            raise OperationBlocked("This operation is disabled.")
        try:
            result = action()
        except Exception as error:
            self.database.record_operation(name, "failure", f"{detail} {type(error).__name__}".strip(), spec.risk)
            raise
        self.database.record_operation(name, "success", detail, spec.risk)
        return result
