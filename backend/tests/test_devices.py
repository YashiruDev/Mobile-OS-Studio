"""Every device here is simulated. No phone, adb, fastboot or Windows is involved."""

import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.devices import runner as runner_module
from app.devices.parsers import parse_battery, parse_storage, parse_usb
from app.devices.runner import USB_QUERY, CommandError, CommandResult, CommandRunner, find_tool, is_allowed
from app.devices.service import DeviceService
from app.main import create_app

SERIAL = "SIM0TEST1234"


def pnp(vid="22D9", pid="2764", serial=SERIAL, name="OPPO A18", cls="USB", status="OK", mi=None):
    interface = f"&MI_{mi}" if mi else ""
    return {
        "InstanceId": f"USB\\VID_{vid}&PID_{pid}{interface}\\{serial}",
        "FriendlyName": name,
        "Class": cls,
        "Status": status,
    }


def getprop(model="CPH2591", maker="OPPO"):
    values = {
        "ro.product.model": model,
        "ro.product.manufacturer": maker,
        "ro.product.brand": maker,
        "ro.build.version.release": "14",
        "ro.build.version.security_patch": "2026-01-05",
        "ro.serialno": SERIAL,
    }
    return "\n".join(f"[{k}]: [{v}]" for k, v in values.items())


class SimulatedRunner(CommandRunner):
    """Replays output. Still enforces the real allowlist on every call."""

    def __init__(self, usb=None, adb=None, fastboot=None, props=None, getvar=None, missing=(), fail=()):
        self.usb = usb or []
        self.adb = adb or []
        self.fastboot = fastboot or []
        self.props = props if props is not None else getprop()
        self.getvar = getvar or {}
        self.missing = missing
        self.fail = fail
        self.calls = []

    def locate(self, tool):
        return None if tool in self.missing else tool

    def run(self, tool, args, timeout=8, capture=True):
        assert is_allowed(tool, args), (tool, args)
        self.calls.append((tool, args))
        if tool in self.fail:
            raise CommandError(f"{tool} did not respond in time")
        out, err = "", ""
        if tool == "powershell":
            out = json.dumps(self.usb) if self.usb else ""
        elif args == ("devices", "-l"):
            out = "List of devices attached\n" + "\n".join(self.adb)
        elif args == ("devices",):
            out = "\n".join(self.fastboot)
        elif args[-1] == "getprop":
            out = self.props
        elif args[-1] == "battery":
            out = "Current Battery Service state:\n  level: 76\n  scale: 100\n"
        elif args[-1] == "/data":
            out = "Filesystem 1K-blocks Used Available Use% Mounted on\n/dev/block/dm-9 100000000 40000000 60000000 40% /data"
        elif "getvar" in args:
            name = args[-1]
            if name not in self.getvar:
                return CommandResult(1, "", f"getvar:{name} FAILED (remote: 'unknown variable')")
            err = f"{name}: {self.getvar[name]}\nFinished. Total time: 0.001s"
        return CommandResult(0, out, err)


def scan(**kwargs):
    runner = SimulatedRunner(**kwargs)
    return DeviceService(runner, cache_seconds=0).scan(), runner


def only(snapshot):
    assert len(snapshot["devices"]) == 1, snapshot["devices"]
    return snapshot["devices"][0]


def test_usb_only_phone_is_detected_but_not_identified():
    device = only(scan(usb=[pnp()])[0])
    assert device["detectedBy"] == ["USB"]
    assert device["status"] == "Detected over USB only"
    assert device["identification"]["status"] == "unknown"
    assert device["diagnostics"] is None


def test_usb_name_containing_model_is_not_proof():
    device = only(scan(usb=[pnp(name="CPH2591")])[0])
    assert device["identification"]["status"] == "probable"
    assert not device["identification"]["supported"]


def test_authorized_cph2591_is_confirmed_with_diagnostics():
    snapshot, runner = scan(usb=[pnp()], adb=[f"{SERIAL} device model:CPH2591"])
    device = only(snapshot)
    assert device["detectedBy"] == ["USB", "ADB"]
    assert device["identification"]["status"] == "confirmed"
    values = {item["label"]: item["value"] for item in device["diagnostics"]}
    assert values["Battery level"] == "76%"
    assert values["Android version"] == "14"
    assert values["Data storage"] == "61.4 GB free of 102.4 GB"
    assert SERIAL not in json.dumps({k: v for k, v in device.items() if not k.startswith("_")})


def test_other_oppo_model_is_not_called_cph2591():
    device = only(scan(adb=[f"{SERIAL} device"], props=getprop(model="CPH2579"))[0])
    assert device["identification"]["model"] == "CPH2579"
    assert not device["identification"]["supported"]
    assert "A18" not in device["identification"]["label"]
    assert device["diagnostics"]


def test_cph2591_from_another_maker_is_conflicting():
    device = only(scan(adb=[f"{SERIAL} device"], props=getprop(maker="Other"))[0])
    assert device["identification"]["status"] == "conflicting"
    assert not device["identification"]["supported"]


def test_usb_name_disagreeing_with_android_is_conflicting():
    snapshot, _ = scan(usb=[pnp(name="CPH2591")], adb=[f"{SERIAL} device"], props=getprop(model="CPH2579"))
    assert only(snapshot)["identification"]["status"] == "conflicting"


def test_every_property_has_source_and_confidence():
    device = only(scan(usb=[pnp()], adb=[f"{SERIAL} device"])[0])
    assert all(p["source"] and p["confidence"] for p in device["identification"]["properties"])


def test_missing_driver_is_named():
    entry = pnp(status="Error") | {"Problem": "CM_PROB_FAILED_INSTALL"}
    device = only(scan(usb=[entry])[0])
    assert device["driver"] == "No driver is installed."


def test_unrecognized_usb_device_is_reported():
    device = only(scan(usb=[pnp(vid="0000", pid="0002", serial="5&a&0&1", status="Error")])[0])
    assert device["status"] == "USB device not recognized"


def test_multiple_phones_stay_separate():
    snapshot, _ = scan(
        usb=[pnp(), pnp(serial="SECOND0002")],
        adb=[f"{SERIAL} device", "SECOND0002 unauthorized"],
    )
    assert [d["mode"] for d in snapshot["devices"]] == ["ADB", "ADB unauthorized"]


@pytest.mark.parametrize("state", ["unauthorized", "offline", "recovery", "sideload", "authorizing"])
def test_unready_adb_states_send_no_shell_commands(state):
    snapshot, runner = scan(usb=[pnp()], adb=[f"{SERIAL} {state}"])
    device = only(snapshot)
    assert state in device["status"].lower()
    assert device["identification"]["status"] == "probable" or device["identification"]["status"] == "unknown"
    assert not any("shell" in args for _, args in runner.calls)


def test_fastboot_never_confirms_the_model():
    snapshot, _ = scan(
        usb=[pnp(vid="18D1", pid="D00D", name="Android Bootloader Interface")],
        fastboot=[f"{SERIAL}\tfastboot"],
        getvar={"product": "CPH2591", "unlocked": "no"},
    )
    device = only(snapshot)
    assert device["detectedBy"] == ["USB", "Fastboot"]
    assert device["status"] == "Fastboot mode"
    assert device["identification"]["status"] == "unknown"
    assert {"label": "Fastboot unlocked", "value": "no"} in device["diagnostics"]


@pytest.mark.parametrize("pid,mode", [("2000", "preloader"), ("0003", "boot ROM")])
def test_mediatek_boot_modes_are_reported_without_identification(pid, mode):
    device = only(scan(usb=[pnp(vid="0E8D", pid=pid, serial="5&1a2b&0&1")])[0])
    assert mode in device["status"]
    assert device["serialHint"] is None
    assert device["identification"]["status"] == "unknown"


def test_unrelated_usb_devices_are_ignored():
    assert scan(usb=[pnp(vid="046D"), pnp(vid="0E8D", pid="7961")])[0]["devices"] == []


def test_composite_interfaces_fold_into_one_device_and_keep_driver_problems():
    devices = parse_usb(json.dumps([
        pnp(name="USB Composite Device"),
        pnp(mi="00", serial="7&abc&0&0000", cls="WPD"),
        pnp(mi="01", serial="7&abc&0&0001", name="ADB Interface", status="Error"),
    ]))
    assert len(devices) == 1
    assert devices[0].serial == SERIAL
    assert devices[0].driver_problem
    assert "ADB Interface" in devices[0].names


def test_single_usb_object_is_accepted():
    assert len(parse_usb(json.dumps(pnp()))) == 1


def test_unmatched_serials_are_flagged_as_possible_duplicates():
    snapshot, _ = scan(usb=[pnp(serial="5&x&0&1")], adb=[f"{SERIAL} device"])
    assert len(snapshot["devices"]) == 2
    assert all(any("same phone" in text for text in d["limitations"]) for d in snapshot["devices"])


def test_missing_tools_leave_usb_detection_working():
    snapshot, _ = scan(usb=[pnp()], missing=("adb", "fastboot"))
    assert snapshot["sources"]["adb"]["state"] == "unavailable"
    assert snapshot["sources"]["fastboot"]["state"] == "unavailable"
    assert only(snapshot)["detectedBy"] == ["USB"]


@pytest.mark.parametrize("tool,source", [("powershell", "usb"), ("adb", "adb"), ("fastboot", "fastboot")])
def test_a_failing_source_is_reported_not_raised(tool, source):
    assert scan(fail=(tool,))[0]["sources"][source]["state"] == "error"


def test_unreadable_usb_output_is_an_error():
    class Garbled(SimulatedRunner):
        def run(self, tool, args, timeout=8, capture=True):
            if tool == "powershell":
                return CommandResult(0, "not json", "")
            return super().run(tool, args, timeout, capture)

    assert DeviceService(Garbled()).scan()["sources"]["usb"]["state"] == "error"


def test_implausible_readings_are_dropped():
    assert parse_battery("  level: 250\n  scale: 100") is None
    assert parse_storage("df: /data: Permission denied") is None


@pytest.mark.parametrize("tool,args", [
    ("fastboot", ("flash", "boot", "x.img")),
    ("fastboot", ("erase", "userdata")),
    ("fastboot", ("-s", SERIAL, "flashing", "unlock")),
    ("fastboot", ("-s", SERIAL, "getvar", "all")),
    ("fastboot", ("reboot",)),
    ("adb", ("reboot", "bootloader")),
    ("adb", ("-s", SERIAL, "shell", "rm", "-rf", "/sdcard")),
    ("adb", ("-s", SERIAL, "shell", "getprop;reboot")),
    ("adb", ("-s", "-w", "shell", "getprop")),
    ("adb", ("sideload", "x.zip")),
    ("powershell", ("-Command", "Remove-Item x")),
])
def test_anything_that_could_change_a_device_is_refused(tool, args):
    assert not is_allowed(tool, args)
    with pytest.raises(PermissionError):
        CommandRunner().run(tool, args)


def test_tools_are_not_taken_from_relative_path_entries(tmp_path, monkeypatch):
    (tmp_path / "adb.exe").write_text("")
    monkeypatch.chdir(tmp_path)
    assert find_tool("adb", {"PATH": "."}, windows=True) is None
    assert find_tool("adb", {"PATH": str(tmp_path)}, windows=True) == tmp_path / "adb.exe"


@pytest.mark.skipif(os.name == "nt", reason="uses a script as a stand-in executable")
def test_real_process_timeout_becomes_command_error(tmp_path, monkeypatch):
    script = tmp_path / "adb"
    script.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(5)\n")
    script.chmod(0o755)
    monkeypatch.setattr(runner_module, "find_tool", lambda name: script)
    with pytest.raises(CommandError, match="in time"):
        CommandRunner().run("adb", ("devices", "-l"), timeout=0.5)


def test_api_hides_serials_and_records_changes_once(tmp_path):
    runner = SimulatedRunner(usb=[pnp()], adb=[f"{SERIAL} device"])
    token = "t" * 64
    app = create_app(Settings(token, tmp_path), DeviceService(runner, cache_seconds=0))
    client = TestClient(app, base_url="http://127.0.0.1", headers={"Authorization": f"Bearer {token}"})

    assert TestClient(app, base_url="http://127.0.0.1").get("/api/devices").status_code == 401
    first = client.get("/api/devices")
    client.get("/api/devices")
    assert SERIAL not in first.text and "_key" not in first.text

    runner.usb, runner.adb = [], []
    client.get("/api/devices")
    history = client.get("/api/operations").json()
    assert [row["kind"] for row in history] == ["device.disconnected", "device.detected", "app.start"]
    assert SERIAL not in json.dumps(history)


def test_usb_query_only_reads():
    assert "Get-PnpDevice" in USB_QUERY
    for verb in ("Set-", "Remove-", "Disable-", "Enable-", "Invoke-"):
        assert verb not in USB_QUERY


@pytest.mark.skipif(os.name != "nt", reason="needs Windows PowerShell")
def test_real_windows_usb_query_runs_and_parses():
    """Runs on the Windows CI runner. A runner has no phone, so the list is normally empty."""
    result = CommandRunner().run("powershell", ("-NoProfile", "-NonInteractive", "-Command", USB_QUERY), timeout=60)
    assert result.returncode == 0, result.stderr
    assert isinstance(parse_usb(result.stdout), list)


def test_tools_do_not_receive_the_api_token_or_the_app_folder(monkeypatch):
    seen = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs)
        return type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setenv("MOS_API_TOKEN", "secret")
    monkeypatch.setattr(runner_module.subprocess, "run", fake_run)
    monkeypatch.setattr(runner_module, "find_tool", lambda name: "adb")
    CommandRunner().run("adb", ("devices", "-l"))
    assert "MOS_API_TOKEN" not in seen["env"]
    assert seen["cwd"] != os.getcwd()
