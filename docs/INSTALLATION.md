# Installation

## Get the installer

1. Open the repository's **Actions** tab and the latest successful **Windows CI** run.
2. Download the artifact **Mobile-OS-Studio-Windows-x64** (needs a GitHub sign-in) and extract it.
3. Check the file in PowerShell and compare with the `.sha256` file:

```powershell
Get-FileHash .\Mobile-OS-Studio-Setup-x64.exe -Algorithm SHA256
```

## Install

Run the installer. It installs for the current user and lets you choose the
folder. The installer is **not code signed**, so Windows SmartScreen may warn.
Continue only if the checksum matches. Python and Node.js are not needed.

## Platform-Tools (for ADB and Fastboot)

USB detection works without them.

1. Download [SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools) from Google.
2. Extract the ZIP to a folder you control, for example in Documents.
3. In the app, open **Settings** and choose that `platform-tools` folder.

## Uninstall

Use Windows **Settings > Apps**. History and downloaded files in
`%APPDATA%\Mobile OS Studio` are kept. Delete that folder to remove them.
