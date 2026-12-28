# Mobile OS Studio

Professional Windows Android Device Diagnostics and Recovery Application.

**Platform:** Windows 10/11 x64 only. **Initial device:** OPPO A18 (CPH2591).

> **Status 0.9.0:** tested with simulated devices and on GitHub's Windows
> runners. **Not yet tested with a physical phone.** The app never flashes,
> unlocks or erases a phone.

## Features

- USB, ADB and Fastboot detection, shown separately, with driver problems
- Identification with the source and confidence of each property
- Read-only diagnostics, device history, TXT and JSON reports
- Firmware records, official-source downloads and SHA-256 checks
- Recovery guidance with links to official pages
- Audit log of operations, light and dark themes

## Documentation

[Installation](docs/INSTALLATION.md) · [User guide](docs/USER_GUIDE.md) ·
[Device compatibility](docs/DEVICE_COMPATIBILITY.md) ·
[Recovery](docs/RECOVERY_GUIDE.md) · [Security](docs/SECURITY.md) ·
[Testing](docs/TESTING.md) ·
[Hardware testing](docs/WINDOWS_HARDWARE_TESTING.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Release](docs/RELEASE.md)

## Develop (Windows, PowerShell)

Needs Node.js 22.12+ and Python 3.13.

```powershell
npm ci
npx install-electron
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements-dev.txt -r backend\requirements-build.txt
npm run dev
```

To build the installer, activate the virtual environment first, then run
`npm run package`. The result is `release\Mobile-OS-Studio-Setup-x64.exe`.
