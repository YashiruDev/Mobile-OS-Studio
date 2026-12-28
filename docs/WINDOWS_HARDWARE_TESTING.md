# Hardware testing: OPPO A18 (CPH2591) on Windows 10/11

Every row is **Pending** until someone performs it. Do not fill in expected results.

## Prepare
1. Install the app and Platform-Tools ([Installation](INSTALLATION.md)).
2. Connect the phone with a data cable. **USB debugging is not needed** for USB
   detection, and nothing needs to be unlocked or changed for it.

## What you can see
- **Locked phone, debugging off:** only USB information (IDs, Windows name,
  driver state), if Windows lists the phone at all. Model, Android version,
  battery and storage cannot be retrieved.
- **Driver problem:** the app names it. Confirm in Windows Device Manager.
- **ADB:** only if USB debugging is *already* enabled. Accept the prompt on the
  unlocked phone; the app cannot do this for you.
- **Fastboot:** check only if the phone is officially in that mode. The app
  never reboots a phone into it, and not every model supports it.

## Checklist

| # | Test | Expected | Result |
|---|---|---|---|
| 1 | Install | Shortcut created, app starts | Pending |
| 2 | No phone | All three methods "Working", no devices | Pending |
| 3 | Debugging off, locked | "Detected over USB only", not confirmed | Pending |
| 4 | Debugging on, not authorized | "ADB state: unauthorized" | Pending |
| 5 | Authorized | One device, USB + ADB, confirmed | Pending |
| 6 | Battery, storage, Android version | Match the phone | Pending |
| 7 | Unplug and reconnect | History shows both | Pending |
| 8 | Export TXT and JSON, copy | Serial masked | Pending |
| 9 | Close app | No `mobile-os-backend.exe` in Task Manager | Pending |
| 10 | Uninstall | App and shortcuts removed | Pending |

## Disconnect
Close any file transfer in Explorer, then unplug. The app only reads, so no
other step is needed. To turn off computer access later, revoke USB debugging
authorizations on the phone.

## Report
Send the exported report and the table. Look through the report before sharing it.
