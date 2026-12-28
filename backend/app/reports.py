"""Diagnostic reports. Serial numbers are already reduced to their last characters."""

import json

from . import VERSION
from .db import Database, now
from .models import DiagnosticResult

NOTICE = "Read-only report of what Windows and the phone reported. It is not a hardware health test."


def build(database: Database, snapshot: dict) -> dict:
    report = {
        "application": "Mobile OS Studio",
        "version": VERSION,
        "generatedAt": now(),
        "scannedAt": snapshot["scannedAt"],
        "notice": NOTICE,
        "sources": snapshot["sources"],
        "devices": snapshot["devices"],
    }
    with database.session() as s:
        s.add(DiagnosticResult(created_at=report["generatedAt"], report=json.dumps(report)))
    return report


def as_text(report: dict) -> str:
    lines = [f"Mobile OS Studio {report['version']} diagnostic report", f"Generated: {report['generatedAt']}",
             report["notice"], "", "Detection methods"]
    lines += [f"  {name.upper()}: {s['state']} {s['message']}".rstrip() for name, s in report["sources"].items()]
    if not report["devices"]:
        lines += ["", "No devices detected."]
    for number, device in enumerate(report["devices"], 1):
        identity = device["identification"]
        lines += ["", f"Device {number}: {identity['label']}", f"  Status: {device['status']}",
                  f"  Detected by: {', '.join(device['detectedBy'])}",
                  f"  Serial: {device['serialHint'] or 'not available'}",
                  f"  Driver: {device['driver'] or 'not available'}"]
        lines += [f"  {p['name']}: {p['value']} [{p['confidence']}, {p['source']}]" for p in identity["properties"]]
        lines += [f"  {d['label']}: {d['value']}" for d in device["diagnostics"] or []]
        lines += [f"  Warning: {text}" for text in device["limitations"]]
    return "\n".join(lines) + "\n"
