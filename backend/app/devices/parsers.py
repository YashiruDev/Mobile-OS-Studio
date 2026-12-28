"""Pure functions that turn tool output into records."""

import json
import re
from dataclasses import dataclass, field

OPPO_VENDOR = "22D9"
GOOGLE_VENDOR = "18D1"
MEDIATEK_VENDOR = "0E8D"
# MediaTek also makes Wi-Fi and Bluetooth adapters, so only its phone boot modes count.
MEDIATEK_BOOT_MODES = {"0003": "MediaTek boot ROM", "2000": "MediaTek preloader"}

_INSTANCE = re.compile(r"^USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})(&MI_[0-9A-F]{2})?\\(.+)$", re.IGNORECASE)


@dataclass
class UsbDevice:
    vendor_id: str
    product_id: str
    serial: str | None
    names: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    driver_problem: bool = False
    problem: str = ""


@dataclass(frozen=True)
class AdbDevice:
    serial: str
    state: str


@dataclass(frozen=True)
class FastbootDevice:
    serial: str
    mode: str


UNRECOGNIZED_VENDOR = "0000"  # Windows uses this when a device fails to identify itself

DRIVER_PROBLEMS = {
    "CM_PROB_FAILED_INSTALL": "No driver is installed.",
    "CM_PROB_FAILED_START": "The driver could not start the device.",
    "CM_PROB_DISABLED": "The device is disabled in Device Manager.",
    "CM_PROB_FAILED_POST_START": "Windows stopped the device because it reported a problem.",
}


def _is_phone_related(vendor: str, product: str) -> bool:
    if vendor == UNRECOGNIZED_VENDOR:
        return True
    if vendor in (OPPO_VENDOR, GOOGLE_VENDOR):
        return True
    return vendor == MEDIATEK_VENDOR and product in MEDIATEK_BOOT_MODES


def parse_usb(output: str) -> list[UsbDevice]:
    """Parse Get-PnpDevice JSON, folding composite-device interfaces into their parent."""
    if not output.strip():
        return []
    data = json.loads(output)
    entries = data if isinstance(data, list) else [data]

    parents: list[UsbDevice] = []
    interfaces: list[tuple[str, str, dict]] = []
    for entry in entries:
        match = _INSTANCE.match(entry.get("InstanceId") or "")
        if not match:
            continue
        vendor, product = match[1].upper(), match[2].upper()
        if not _is_phone_related(vendor, product):
            continue
        if match[3]:
            interfaces.append((vendor, product, entry))
            continue
        # Windows invents instance IDs containing '&' when a device reports no serial number.
        device = UsbDevice(vendor, product, None if "&" in match[4] else match[4])
        _merge(device, entry)
        parents.append(device)

    for vendor, product, entry in interfaces:
        owners = [d for d in parents if (d.vendor_id, d.product_id) == (vendor, product)]
        if not owners:
            owners = [UsbDevice(vendor, product, None)]
            parents.extend(owners)
        for owner in owners:
            _merge(owner, entry)
    return parents


def _merge(device: UsbDevice, entry: dict) -> None:
    for values, value in ((device.names, entry.get("FriendlyName")), (device.classes, entry.get("Class"))):
        if value and value not in values:
            values.append(value)
    if str(entry.get("Status") or "").upper() != "OK":
        device.driver_problem = True
        code = str(entry.get("Problem") or "")
        device.problem = DRIVER_PROBLEMS.get(code, "Windows reports a problem with this device or its driver.")


def parse_adb_devices(output: str) -> list[AdbDevice]:
    devices = []
    listing = False
    for line in output.splitlines():
        if line.startswith("List of devices attached"):
            listing = True
            continue
        parts = line.split()
        if not listing or len(parts) < 2 or parts[0].startswith(("*", "emulator-")):
            continue
        state = "no permissions" if parts[1:3] == ["no", "permissions"] else parts[1]
        devices.append(AdbDevice(parts[0], state))
    return devices


def parse_fastboot_devices(output: str) -> list[FastbootDevice]:
    rows = (line.split() for line in output.splitlines())
    return [FastbootDevice(p[0], p[1]) for p in rows if len(p) >= 2 and p[1] in ("fastboot", "fastbootd")]


def parse_getvar(output: str, name: str) -> str | None:
    match = re.search(rf"^(?:\(bootloader\) )?{re.escape(name)}:[ \t]*(\S.*?)\s*$", output, re.MULTILINE)
    return match[1] if match else None


def parse_getprop(output: str) -> dict[str, str]:
    return dict(re.findall(r"^\[([^\]]+)\]: \[([^\]]*)\]\s*$", output, re.MULTILINE))


BATTERY_HEALTH = {"2": "Good", "3": "Overheat", "4": "Dead", "5": "Over voltage", "6": "Failure", "7": "Cold"}
BATTERY_STATE = {"2": "Charging", "3": "Discharging", "4": "Not charging", "5": "Full"}


def parse_battery_details(output: str) -> dict[str, str]:
    values = dict(re.findall(r"^\s*(health|status|temperature): (-?\d+)\s*$", output, re.MULTILINE))
    details = {}
    if values.get("health") in BATTERY_HEALTH:
        details["Battery health (as reported)"] = BATTERY_HEALTH[values["health"]]
    if values.get("status") in BATTERY_STATE:
        details["Charging state"] = BATTERY_STATE[values["status"]]
    if "temperature" in values and -400 <= int(values["temperature"]) <= 1000:
        details["Battery temperature"] = f"{int(values['temperature']) / 10:.1f} °C"
    return details


def parse_battery(output: str) -> int | None:
    values = dict(re.findall(r"^\s*(level|scale): (\d+)\s*$", output, re.MULTILINE))
    if "level" not in values:
        return None
    scale = int(values.get("scale", 100))
    percent = round(int(values["level"]) * 100 / scale) if scale else None
    return percent if percent is not None and 0 <= percent <= 100 else None


def parse_storage(output: str) -> tuple[int, int] | None:
    """Return (total, free) bytes from `df -k /data`."""
    lines = output.strip().splitlines()
    if len(lines) < 2 or "1K-blocks" not in lines[0]:
        return None
    parts = " ".join(lines[1:]).split()
    if len(parts) < 4 or not (parts[1].isdigit() and parts[3].isdigit()):
        return None
    return int(parts[1]) * 1024, int(parts[3]) * 1024
