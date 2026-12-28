"""Safety layer, firmware, compatibility, downloads, reports and settings."""

import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Database
from app.devices.service import DeviceService
from app.firmware import compatibility
from app.firmware.catalog import Catalog, safe_file_name
from app.firmware.downloads import DownloadManager
from app.firmware.sources import is_official_url
from app.main import create_app
from app.safety import OPERATIONS, OperationBlocked, SafetyEngine
from test_devices import SERIAL, SimulatedRunner, pnp

PAYLOAD = bytes(range(256)) * 8192  # 2 MiB
SHA = hashlib.sha256(PAYLOAD).hexdigest()
TOKEN = "t" * 64


def record(**changes):
    return {
        "manufacturer": "OPPO", "model": "CPH2591", "region": "EXAMPLE", "build": "test-build",
        "android_version": "14", "package_type": "full OTA",
        "source_url": "https://www.oppo.com/test/package.zip", "size_bytes": len(PAYLOAD), "sha256": SHA,
    } | changes


@pytest.fixture
def api(tmp_path):
    runner = SimulatedRunner(usb=[pnp()], adb=[f"{SERIAL} device"])
    app = create_app(Settings(TOKEN, tmp_path), DeviceService(runner, cache_seconds=0))
    with TestClient(app, base_url="http://127.0.0.1", headers={"Authorization": f"Bearer {TOKEN}"}) as client:
        yield client


@pytest.fixture
def database(tmp_path):
    db = Database(tmp_path / "x.db")
    db.migrate()
    yield db
    db.close()


@pytest.mark.parametrize("name", [n for n, s in OPERATIONS.items() if s.risk in ("destructive", "restricted")]
                         + ["something.unknown"])
def test_dangerous_operations_never_run(database, name):
    ran = []
    with pytest.raises(OperationBlocked):
        SafetyEngine(database).run(name, lambda: ran.append(1))
    assert not ran
    assert database.list_operations(1)[0]["status"] == "blocked"


@pytest.mark.parametrize("url", [
    "http://www.oppo.com/a.zip", "https://oppo.com.evil.example/a.zip", "https://evil-oppo.com/a.zip",
    "https://user@oppo.com/a.zip", "https://oppo.com:8443/a.zip", "https://firmwarefile.com/a.zip",
    "file:///c:/a.zip", "https://[bad",
])
def test_unofficial_sources_are_refused(url):
    assert not is_official_url(url, "OPPO")


def test_official_source_is_accepted():
    assert is_official_url("https://support.oppo.com/x.zip", "oppo")


def test_file_names_cannot_escape_the_folder():
    for url in ("https://oppo.com/..%2f..%2fevil.exe", "https://oppo.com/a/..", "https://oppo.com/..%5c..%5cx"):
        name = safe_file_name(url)
        assert name and "/" not in name and "\\" not in name and not name.startswith(".")


def test_catalog_starts_empty_and_rejects_bad_records(api):
    assert api.get("/api/firmware").json() == []
    assert api.post("/api/firmware", json=record(source_url="https://example.com/a.zip")).status_code == 400
    assert api.post("/api/firmware", json=record(sha256="abc")).status_code == 400
    assert api.post("/api/firmware", json=record() | {"trust": "app-verified"}).status_code == 422


def test_file_verification(api, tmp_path):
    firmware_id = api.post("/api/firmware", json=record()).json()["id"]
    good, bad = tmp_path / "good.zip", tmp_path / "bad.zip"
    good.write_bytes(PAYLOAD)
    bad.write_bytes(b"x" * len(PAYLOAD))
    url = f"/api/firmware/{firmware_id}/verify"
    assert api.post(url, json={"path": str(bad)}).json()["status"].startswith("failed")
    assert api.get("/api/firmware").json()[0]["compatibility"]["outcome"] == "Incompatible"
    assert api.post(url, json={"path": str(good)}).json()["status"] == "SHA-256 matches"
    assert api.post(url, json={"path": "relative.zip"}).status_code == 400


def phone(status="confirmed", model="CPH2591"):
    return {"identification": {"status": status, "model": model, "manufacturer": "OPPO"}}


def fw(**changes):
    return record() | {"verification": "SHA-256 matches", "trust": "user-supplied"} | changes


@pytest.mark.parametrize("firmware,device,region,expected", [
    (fw(), None, "EXAMPLE", "Unknown"),
    (fw(), phone("probable"), "EXAMPLE", "Unknown"),
    (fw(), phone(model="CPH2579"), "EXAMPLE", "Incompatible"),
    (fw(), phone(), "OTHER", "Incompatible"),
    (fw(android_version="13"), phone(), "EXAMPLE", "Incompatible"),
    (fw(verification="not verified"), phone(), "EXAMPLE", "Unknown"),
    (fw(), phone(), None, "Unknown"),
    (fw(), phone(), "EXAMPLE", "Requires manufacturer verification"),
    (fw(trust="app-verified"), phone(), "EXAMPLE", "Compatible"),
])
def test_compatibility(firmware, device, region, expected):
    assert compatibility.check(firmware, device, region, "14")["outcome"] == expected


def test_reports_mask_serials(api):
    for kind in ("json", "txt"):
        content = api.get(f"/api/report?format={kind}").json()["content"]
        assert "CPH2591" in content and SERIAL not in content and "_serial" not in content
    assert json.loads(api.get("/api/report").json()["content"])["devices"]


def test_device_history_is_kept_without_serials(api):
    api.get("/api/devices")
    rows = api.get("/api/devices/history").json()
    assert rows[0]["model"] == "CPH2591" and SERIAL not in json.dumps(rows)
    assert api.delete("/api/devices/history").json() == []
    assert api.get("/api/devices/history").json() == []


def test_settings_are_validated(api, tmp_path):
    assert api.put("/api/settings", json={"theme": "dark"}).json()["theme"] == "dark"
    for bad in ({"theme": "neon"}, {"download_dir": "relative"}, {"nope": "1"}, {"scan_interval": "0"}):
        assert api.put("/api/settings", json=bad).status_code == 400
    assert api.put("/api/settings", json={"download_dir": str(tmp_path)}).status_code == 200


class Handler(BaseHTTPRequestHandler):
    delay = 0.0
    ranges: list = []

    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://localhost:1/elsewhere")
            self.end_headers()
            return
        start = 0
        if self.headers.get("Range"):
            start = int(self.headers["Range"].split("=")[1].rstrip("-"))
            Handler.ranges.append(start)
        self.send_response(206 if start else 200)
        if start:
            self.send_header("Content-Range", f"bytes {start}-{len(PAYLOAD) - 1}/{len(PAYLOAD)}")
        self.send_header("Content-Length", str(len(PAYLOAD) - start))
        self.send_header("ETag", '"v1"')
        self.end_headers()
        try:
            for i in range(start, len(PAYLOAD), 65536):
                self.wfile.write(PAYLOAD[i:i + 65536])
                time.sleep(Handler.delay)
        except OSError:
            pass

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    Handler.delay, Handler.ranges = 0.0, []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def manager(database, tmp_path, server, path="/pkg.zip", **changes):
    """A download from a local test server; the real allowlist is tested separately."""
    catalog = Catalog(database)
    firmware_id = catalog.add(record(**changes))["id"]
    with database.session() as s:
        from app.models import Firmware
        s.get(Firmware, firmware_id).source_url = server + path
    downloads = DownloadManager(database, catalog, lambda: tmp_path / "dl",
                                allowed=lambda url, _maker: url.startswith(server))
    return downloads, catalog, firmware_id


def test_download_completes_and_is_verified(database, tmp_path, server):
    downloads, catalog, firmware_id = manager(database, tmp_path, server)
    download_id = downloads.start(firmware_id)
    downloads.wait(download_id)
    assert downloads.list()[0]["state"] == "completed"
    assert catalog.get(firmware_id).verification == "SHA-256 matches"
    assert downloads.start(firmware_id) == download_id  # duplicate request


def test_wrong_checksum_deletes_the_file(database, tmp_path, server):
    downloads, _, firmware_id = manager(database, tmp_path, server, sha256="0" * 64)
    downloads.wait(downloads.start(firmware_id))
    row = downloads.list()[0]
    assert row["state"] == "failed" and "SHA-256" in row["error"]
    assert not list((tmp_path / "dl").iterdir())


def wait_for_bytes(downloads):
    for _ in range(200):
        row = downloads.list()[0]
        if row["state"] == "downloading" and row["bytes_done"] > 0:
            return
        time.sleep(0.05)
    raise AssertionError("no progress")


def test_pause_resume_and_cancel(database, tmp_path, server):
    downloads, _, firmware_id = manager(database, tmp_path, server)
    Handler.delay = 0.1
    download_id = downloads.start(firmware_id)
    wait_for_bytes(downloads)
    downloads.pause(download_id)
    downloads.wait(download_id)
    assert downloads.list()[0]["state"] == "paused"
    Handler.delay = 0
    downloads.resume(download_id)
    downloads.wait(download_id)
    assert downloads.list()[0]["state"] == "completed"
    assert Handler.ranges and Handler.ranges[0] > 0
    with pytest.raises(ValueError):
        downloads.cancel(download_id)


def test_cancel_removes_partial_file(database, tmp_path, server):
    downloads, _, firmware_id = manager(database, tmp_path, server)
    Handler.delay = 0.1
    download_id = downloads.start(firmware_id)
    wait_for_bytes(downloads)
    downloads.cancel(download_id)
    downloads.wait(download_id)
    assert downloads.list()[0]["state"] == "cancelled"
    assert not list((tmp_path / "dl").iterdir())


def test_redirect_to_another_host_is_refused(database, tmp_path, server):
    downloads, _, firmware_id = manager(database, tmp_path, server, path="/redirect")
    downloads.wait(downloads.start(firmware_id))
    assert "unofficial" in downloads.list()[0]["error"]


def test_a_kept_file_is_never_overwritten(database, tmp_path, server):
    downloads, catalog, firmware_id = manager(database, tmp_path, server)
    downloads.wait(downloads.start(firmware_id))
    kept = next((tmp_path / "dl").iterdir())
    catalog.remove(firmware_id)
    downloads, _, second = manager(database, tmp_path, server, sha256="0" * 64)
    downloads.wait(downloads.start(second))
    assert kept.read_bytes() == PAYLOAD


@pytest.mark.parametrize("error", [__import__("http.client").client.IncompleteRead(b""), RuntimeError("x")])
def test_network_and_unexpected_errors_never_leave_a_download_stuck(database, tmp_path, server, error):
    downloads, _, firmware_id = manager(database, tmp_path, server)

    def broken(*args):
        raise error

    downloads._transfer = broken
    downloads.wait(downloads.start(firmware_id))
    assert downloads.list()[0]["state"] == "failed"


@pytest.mark.parametrize("suffix", [".part", ""])
def test_a_fully_received_file_is_verified_without_downloading_again(database, tmp_path, server, suffix):
    downloads, _, firmware_id = manager(database, tmp_path, server)
    downloads.wait(downloads.start(firmware_id))
    row = downloads.list()[0]
    if suffix:
        from pathlib import Path
        Path(row["path"]).rename(row["path"] + suffix)
    downloads._update(row["id"], state="paused", total_bytes=len(PAYLOAD))
    downloads._transfer = lambda *args: pytest.fail("downloaded again")
    downloads.resume(row["id"])
    downloads.wait(row["id"])
    assert downloads.list()[0]["state"] == "completed"


def test_pause_and_cancel_are_refused_during_verification(database, tmp_path, server):
    downloads, _, firmware_id = manager(database, tmp_path, server)
    downloads.wait(downloads.start(firmware_id))
    download_id = downloads.list()[0]["id"]
    downloads._update(download_id, state="verifying")
    for action in (downloads.pause, downloads.cancel):
        with pytest.raises(ValueError):
            action(download_id)
