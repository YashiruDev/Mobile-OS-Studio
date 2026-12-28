# Security

## Design

- Sandboxed renderer, context isolation, no Node integration, strict CSP.
- Fixed preload methods; the main process checks the sender and every argument.
- File and folder paths come only from system dialogs.
- Backend on `127.0.0.1`, random port, new 256-bit token each launch, `Host` check.
- Only allowlisted read-only `adb`, `fastboot` and PowerShell commands run.
- adb and fastboot are never taken from the current or a relative folder.
- Downloads require `https` on an official host, including every redirect.
- Serial numbers are masked outside the backend; history keys are salted hashes.
- Electron fuses disable Node run modes and enforce the packaged code.

## Limits

- The installer is not code signed.
- Another program running as the same Windows user can read the app's data and
  could replace the files of a per-user installation.
- The folder chosen for Platform-Tools is trusted: the app runs programs in it.
- `npm audit` reports moderate findings in build tools only; they are not shipped.

Report problems through a GitHub issue. Do not include serial numbers or secrets.
