"""Scan the three detection layers and combine them by serial number."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .identify import identify
from .parsers import (
    MEDIATEK_BOOT_MODES,
    MEDIATEK_VENDOR,
    UNRECOGNIZED_VENDOR,
    UsbDevice,
    parse_adb_devices,
    parse_battery,
    parse_battery_details,
    parse_fastboot_devices,
    parse_getprop,
    parse_getvar,
    parse_storage,
    parse_usb,
)
from .runner import FASTBOOT_VARIABLES, SERIAL_PATTERN, USB_QUERY, CommandError, CommandRunner

PLATFORM_TOOLS_HELP = (
    "Install Android SDK Platform-Tools from https://developer.android.com/tools/releases/platform-tools "
    "and add the folder to PATH, then restart the app."
)

PROPERTY_LABELS = {
    "ro.build.version.release": "Android version",
    "ro.build.version.security_patch": "Security patch",
    "ro.build.display.id": "Build",
    "ro.boot.verifiedbootstate": "Verified boot state",
    "ro.boot.flash.locked": "Bootloader locked flag",
    "ro.boot.hardware": "Hardware platform",
}
REGION_PROPERTIES = ("ro.oplus.regionmark", "ro.vendor.oplus.regionmark")

ADB_STATE_NOTES = {
    "unauthorized": "USB debugging is on, but this computer is not authorized. Unlock the phone and accept "
    "the prompt. The app cannot and will not bypass it.",
    "authorizing": "Waiting for authorization on the phone.",
    "offline": "ADB sees the device but cannot talk to it. Reconnect the cable.",
    "recovery": "The device is in recovery mode. Diagnostics are not collected in this mode.",
    "sideload": "The device is in sideload mode. Diagnostics are not collected in this mode.",
}


def _source(state: str, message: str = "") -> dict:
    return {"state": state, "message": message}


class DeviceService:
    def __init__(self, runner: CommandRunner, cache_seconds: float = 2.0) -> None:
        self.runner = runner
        self.cache_seconds = cache_seconds
        self._lock = threading.Lock()
        self._cached: tuple[float, dict] | None = None

    def scan(self) -> dict:
        """Return a snapshot. Records carry a private `_key` (serial based) for history."""
        with self._lock:
            if self._cached and time.monotonic() - self._cached[0] < self.cache_seconds:
                return self._cached[1]
            with ThreadPoolExecutor(max_workers=3) as pool:
                usb, adb, fastboot = (f.result() for f in [
                    pool.submit(self._scan_usb), pool.submit(self._scan_adb), pool.submit(self._scan_fastboot)
                ])
            snapshot = {
                "scannedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "sources": {"usb": usb[0], "adb": adb[0], "fastboot": fastboot[0]},
                "devices": self._combine(usb[1], adb[1], fastboot[1]),
            }
            self._cached = (time.monotonic(), snapshot)
            return snapshot

    def _scan_usb(self) -> tuple[dict, list[UsbDevice]]:
        if self.runner.locate("powershell") is None:
            return _source("unavailable", "USB detection needs Windows PowerShell."), []
        try:
            result = self.runner.run(
                "powershell", ("-NoProfile", "-NonInteractive", "-Command", USB_QUERY), timeout=20
            )
            if result.returncode != 0:
                return _source("error", "Windows did not return the USB device list."), []
            return _source("ok"), parse_usb(result.stdout)
        except CommandError as error:
            return _source("error", str(error)), []
        except (json.JSONDecodeError, AttributeError):
            return _source("error", "The Windows USB device list could not be read."), []

    def _scan_adb(self) -> tuple[dict, list]:
        if self.runner.locate("adb") is None:
            return _source("unavailable", f"adb was not found. {PLATFORM_TOOLS_HELP}"), []
        try:
            self.runner.run("adb", ("start-server",), timeout=20, capture=False)
            result = self.runner.run("adb", ("devices", "-l"))
            if result.returncode != 0:
                return _source("error", "adb could not list devices."), []
        except CommandError as error:
            return _source("error", str(error)), []
        return _source("ok"), [(d, self._read_adb(d)) for d in parse_adb_devices(result.stdout)]

    def _read_adb(self, device) -> dict:
        """Read properties and diagnostics from an authorized device."""
        data: dict = {"props": None, "diagnostics": None, "failed": []}
        if device.state != "device" or not SERIAL_PATTERN.match(device.serial):
            return data
        output = self._adb_shell(device.serial, "getprop")
        if output is None:
            data["failed"].append("system properties")
            return data
        data["props"] = parse_getprop(output)
        items = [
            {"label": label, "value": data["props"][key]}
            for key, label in PROPERTY_LABELS.items()
            if data["props"].get(key)
        ]
        region = next((data["props"][k] for k in REGION_PROPERTIES if data["props"].get(k)), None)
        if region:
            items.append({"label": "Region mark (unverified meaning)", "value": region})
        battery_output = self._adb_shell(device.serial, "dumpsys", "battery") or ""
        items += [{"label": k, "value": v} for k, v in parse_battery_details(battery_output).items()]
        battery = parse_battery(battery_output)
        if battery is None:
            data["failed"].append("battery level")
        else:
            items.append({"label": "Battery level", "value": f"{battery}%"})
        storage = parse_storage(self._adb_shell(device.serial, "df", "-k", "/data") or "")
        if storage is None:
            data["failed"].append("storage")
        else:
            total, free = storage
            items.append({"label": "Data storage", "value": f"{free / 1e9:.1f} GB free of {total / 1e9:.1f} GB"})
        data["diagnostics"] = items
        return data

    def _adb_shell(self, serial: str, *command: str) -> str | None:
        try:
            result = self.runner.run("adb", ("-s", serial, "shell", *command))
        except CommandError:
            return None
        return result.stdout if result.returncode == 0 else None

    def _scan_fastboot(self) -> tuple[dict, list]:
        if self.runner.locate("fastboot") is None:
            return _source("unavailable", f"fastboot was not found. {PLATFORM_TOOLS_HELP}"), []
        try:
            result = self.runner.run("fastboot", ("devices",))
            if result.returncode != 0:
                return _source("error", "fastboot could not list devices."), []
        except CommandError as error:
            return _source("error", str(error)), []
        return _source("ok"), [(d, self._read_fastboot(d.serial)) for d in parse_fastboot_devices(result.stdout)]

    def _read_fastboot(self, serial: str) -> dict[str, str]:
        values: dict[str, str] = {}
        if not SERIAL_PATTERN.match(serial):
            return values
        for name in FASTBOOT_VARIABLES:
            try:
                result = self.runner.run("fastboot", ("-s", serial, "getvar", name), timeout=4)
            except CommandError:
                break  # an unresponsive bootloader will not answer the rest either
            value = parse_getvar(result.stderr + "\n" + result.stdout, name)
            if result.returncode == 0 and value:
                values[name] = value
        return values

    def _combine(self, usb: list[UsbDevice], adb: list, fastboot: list) -> list[dict]:
        records: dict[str, dict] = {}
        for index, device in enumerate(usb):
            key = device.serial.lower() if device.serial else f"usb-{index}"
            key = f"usb-{index}" if key in records else key
            records[key] = {"usb": device, "serial": device.serial}
        for device, data in adb:
            record = records.setdefault(device.serial.lower(), {"serial": device.serial})
            record.update(adb=device, adb_data=data)
        for device, values in fastboot:
            record = records.setdefault(device.serial.lower(), {"serial": device.serial})
            record.update(fastboot=device, fastboot_values=values)

        unmatched_usb = any(set(r) == {"usb", "serial"} for r in records.values())
        unmatched_tool = any("usb" not in r for r in records.values())
        return [
            self._describe(number, key, record, unmatched_usb and unmatched_tool)
            for number, (key, record) in enumerate(records.items(), start=1)
        ]

    def _describe(self, number: int, key: str, record: dict, possible_duplicate: bool) -> dict:
        usb: UsbDevice | None = record.get("usb")
        adb = record.get("adb")
        fastboot = record.get("fastboot")
        data = record.get("adb_data") or {"props": None, "diagnostics": None, "failed": []}
        values = record.get("fastboot_values") or {}
        identification = identify(data["props"], usb, values.get("product"))
        limitations: list[str] = []

        if usb and usb.driver_problem:
            limitations.append(f"Driver problem: {usb.problem} ADB or Fastboot may not see this device.")
        mediatek = usb and usb.vendor_id == MEDIATEK_VENDOR
        if usb and usb.vendor_id == UNRECOGNIZED_VENDOR and not adb and not fastboot:
            status = "USB device not recognized"
            limitations.append(
                "Windows could not identify this USB device. It may not be a phone. Try another cable or port."
            )
        elif mediatek:
            status = f"{MEDIATEK_BOOT_MODES[usb.product_id]} detected over USB"
            limitations.append(
                "This is a low-level chip mode. The app sends nothing to it. It does not show which phone "
                "or brand is connected."
            )
        elif fastboot:
            mode = "Fastbootd" if fastboot.mode == "fastbootd" or values.get("is-userspace") == "yes" else "Fastboot"
            status = f"{mode} mode"
            limitations.append("Fastboot cannot confirm the retail model. Only read-only variables are requested.")
        elif adb:
            names = {"device": "Connected, ADB authorized", "recovery": "Recovery mode (ADB state: recovery)",
                     "sideload": "Sideload mode (ADB state: sideload)"}
            status = names.get(adb.state, f"ADB state: {adb.state}")
            if adb.state != "device":
                limitations.append(ADB_STATE_NOTES.get(adb.state, "ADB diagnostics are not possible in this state."))
        else:
            status = "Detected over USB only"
            limitations.append(
                "No ADB or Fastboot connection. USB debugging may be off, unauthorized or missing a driver. "
                "Only basic USB information is available."
            )
        if identification["model"] and not identification["supported"]:
            limitations.append("No verified device profile. Device-specific recovery guidance is not available.")
        if data["failed"]:
            limitations.append(f"Could not read: {', '.join(data['failed'])}.")
        if possible_duplicate and not (usb and (adb or fastboot)):
            limitations.append("Serial numbers could not be matched, so two entries may be the same phone.")

        diagnostics = data["diagnostics"]
        if fastboot and values:
            diagnostics = [{"label": f"Fastboot {k}", "value": v} for k, v in values.items()]
        serial = record.get("serial")
        layers = [name for name, present in (("USB", usb), ("ADB", adb), ("Fastboot", fastboot)) if present]
        return {
            "_key": key if serial else f"{usb.vendor_id}:{usb.product_id}",
            "_serial": serial,
            "id": f"device-{number}",
            "serialHint": f"…{serial[-4:]}" if serial and len(serial) > 4 else None,
            "detectedBy": layers,
            "status": status,
            "mode": (
                "Fastboot" if fastboot else {"device": "ADB", "recovery": "Recovery", "sideload": "Sideload"}.get(
                    adb.state, f"ADB {adb.state}") if adb else "USB only"
            ),
            "driver": None if not usb else (usb.problem if usb.driver_problem else "No problem reported"),
            "usb": None if not usb else {
                "vendorId": usb.vendor_id, "productId": usb.product_id,
                "names": usb.names, "driverProblem": usb.driver_problem,
            },
            "identification": identification,
            "diagnostics": diagnostics,
            "limitations": limitations,
        }
