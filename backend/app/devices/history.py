"""Record connections and disconnections (not every poll), and remember devices seen."""

import hashlib
import hmac
import threading

from sqlalchemy import delete, select

from ..db import Database, now
from ..models import DeviceSeen


class DeviceHistory:
    def __init__(self, database: Database, salt: bytes) -> None:
        self.database = database
        self.salt = salt
        self._seen: dict[str, str] = {}
        self._lock = threading.Lock()

    def observe(self, snapshot: dict) -> None:
        with self._lock:
            current = {}
            for device in snapshot["devices"]:
                summary = " + ".join(device["detectedBy"])
                if device["serialHint"]:
                    summary += f", serial {device['serialHint']}"
                current[device["_key"]] = summary
                if self._seen.get(device["_key"]) != summary:
                    self.database.record_operation("device.detected", "success", summary)
                    self._remember(device)
            # A failing source must not look like an unplugged phone.
            if any(s["state"] == "error" for s in snapshot["sources"].values()):
                self._seen.update(current)
                return
            for key, summary in self._seen.items():
                if key not in current:
                    self.database.record_operation("device.disconnected", "success", summary)
            self._seen = current

    def _remember(self, device: dict) -> None:
        key = hmac.new(self.salt, device["_key"].encode(), hashlib.sha256).hexdigest()[:24]
        identity = device["identification"]
        with self.database.session() as s:
            row = s.get(DeviceSeen, key) or DeviceSeen(device_key=key, first_seen=now())
            row.serial_hint = device["serialHint"]
            row.manufacturer = identity["manufacturer"] or row.manufacturer
            row.model = identity["model"] or row.model
            row.connection = " + ".join(device["detectedBy"])
            row.last_seen = now()
            s.add(row)

    def list(self) -> list[dict]:
        with self.database.session() as s:
            rows = s.scalars(select(DeviceSeen).order_by(DeviceSeen.last_seen.desc()).limit(100))
            return [{k: v for k, v in row.as_dict().items() if k != "device_key"} for row in rows]

    def clear(self) -> None:
        with self._lock, self.database.session() as s:
            s.execute(delete(DeviceSeen))
