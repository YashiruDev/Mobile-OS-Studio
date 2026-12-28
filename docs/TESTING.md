# Testing

```powershell
npm run typecheck
npm test
cd backend; .venv\Scripts\python -m pytest
.\scripts\test-installer.ps1   # after npm run package
```

| Kind | What it shows | What it does not show |
|---|---|---|
| Python and TypeScript tests | Logic against simulated device output | Real phone behaviour |
| Windows-only USB query test | The PowerShell query runs on Windows | That a phone is listed |
| Installed-app test | Install, start, all screens, real tools with no phone, close, uninstall | Phone, drivers, dialogs |

Simulated cases include: USB only, authorized, unauthorized, offline, recovery,
sideload, Fastboot, MediaTek boot modes, missing driver, unrecognized device,
missing tools, timeouts, several phones, and refused destructive commands.

CI runs all of the above on `windows-latest`. A runner is Windows Server, not
Windows 10 or 11, and has no phone.
