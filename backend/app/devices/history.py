"""Record connections and disconnections, not every poll."""

import threading

from ..db import Database


class DeviceHistory:
    def __init__(self, database: Database) -> None:
        self.database = database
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
            for key, summary in current.items():
                if self._seen.get(key) != summary:
                    self.database.record_operation("device.detected", "success", summary)
            # A failing source must not look like an unplugged phone.
            if any(s["state"] == "error" for s in snapshot["sources"].values()):
                self._seen.update(current)
                return
            for key, summary in self._seen.items():
                if key not in current:
                    self.database.record_operation("device.disconnected", "success", summary)
            self._seen = current
