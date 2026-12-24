# Hardware test checklist

Nothing below has been run on a Windows PC or a physical phone. Record results
only after observing them.

| # | Setup | Expected | Result |
|---|---|---|---|
| 1 | No phone connected | USB, ADB, Fastboot "Working"; no devices | |
| 2 | Debugging off, screen locked, data cable | "Detected over USB only", model not confirmed | |
| 3 | Debugging on, computer not yet authorized | "ADB state: unauthorized" | |
| 4 | Authorized CPH2591 | One card, USB + ADB, confirmed, diagnostics | |
| 5 | Battery, Android version, storage | Match the phone's Settings | |
| 6 | Unplug and reconnect | History shows disconnected, then detected | |
| 7 | Platform-Tools not installed | USB still works; ADB and Fastboot "unavailable" | |
| 8 | Close the app | No backend process remains | |

Fastboot and MediaTek boot modes: check these only if the phone is already in
such a mode or an official service procedure calls for it. The app never
reboots a phone into another mode.
