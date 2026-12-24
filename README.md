# Mobile OS Studio

Professional Windows Android Device Diagnostics and Recovery Application.

**Platform:** Windows 10/11 x64 only. **Initial device:** OPPO A18 (CPH2591).

**Status:** Phase 2 (detection and read-only diagnostics), tested with simulated
devices only. Not yet verified on Windows or a physical phone. Firmware
flashing is disabled.

## Run from source (Windows, PowerShell)

Needs Node.js 22.12 or newer and Python 3.12 or newer.

```powershell
npm ci
npx install-electron
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements-dev.txt
npm run dev
```

## Test

```powershell
npm run typecheck
npm test
cd backend; .venv\Scripts\python -m pytest
```

## Roadmap

| Phase | Scope | State |
|---|---|---|
| 1 | Shell, dashboard, backend, database, secure IPC, tests | Implemented, not yet verified on Windows |
| 2 | USB, ADB, Fastboot, CPH2591 identification, diagnostics | Implemented, tested with simulations |
| 3 | Firmware manager, downloads, SHA-256, compatibility | Not started |
| 4 | Recovery Center, official guidance, operation history | Not started |
| 5 | PyInstaller and NSIS x64 installer | Not started |
| 6 | GitHub Actions, release artifacts, documentation | Not started |

See [Architecture](docs/ARCHITECTURE.md), [Device detection](docs/DEVICE_DETECTION.md),
[Hardware test checklist](docs/HARDWARE_TESTING.md) and [Safety rules](docs/SAFETY.md).
