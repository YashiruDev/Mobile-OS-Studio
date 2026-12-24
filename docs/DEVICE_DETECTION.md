# Device detection

## Three separate methods

| Method | Source | Needs on the phone | Gives |
|---|---|---|---|
| USB | Windows `Get-PnpDevice` | Powered, data cable | Vendor and product ID, Windows name, driver problem |
| ADB | `adb devices -l` | USB debugging on | State; properties once this computer is authorized |
| Fastboot | `fastboot devices` | Bootloader or fastbootd mode, working driver | A few read-only variables |

USB detection does not need USB debugging or an unlocked screen. Whether a
phone appears also depends on its cable, port, firmware and Windows.

Recognized USB IDs: OPPO (`22D9`), Google-assigned Android IDs (`18D1`) and
MediaTek boot ROM and preloader (`0E8D:0003`, `0E8D:2000`). A phone using
another ID in MTP or charging mode is not listed by USB detection.

## Identification

A device is called CPH2591 only when an authorized ADB connection reports
`ro.product.model` = `CPH2591` and OPPO as manufacturer or brand. This is what
the phone's software says, not a physical inspection. USB IDs, Windows names and
the Fastboot product name are shown as evidence and never confirm the model.

## Read-only commands

`backend/app/devices/runner.py` refuses anything not listed there:
`adb start-server`, `adb devices -l`, `getprop`, `dumpsys battery`,
`df -k /data`, `fastboot devices`, and `fastboot getvar` for five variables.

Diagnostics are collected only from a confirmed CPH2591. They report what
Android says and do not test hardware health.

## Tools

USB detection works without extra software. For ADB and Fastboot, install
[SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools).
The app looks at `MOS_ADB_PATH` / `MOS_FASTBOOT_PATH`, `ANDROID_HOME`,
`ANDROID_SDK_ROOT`, the Android Studio SDK folder, then `PATH`.

The adb server keeps running after the app closes, so that other tools using it
are not interrupted.

## Privacy

Serial numbers stay in the backend. The UI and history show the last four
characters. IMEI is not requested.
