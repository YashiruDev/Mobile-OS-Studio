# Device compatibility

| Device | Detection | Profile | Tested on hardware |
|---|---|---|---|
| OPPO A18 (CPH2591) | USB, ADB, Fastboot | Yes: identification and official links | No |
| Other Android phones | ADB and Fastboot; USB only for the IDs below | None | No |

USB IDs listed: OPPO `22D9`, Google-assigned `18D1`, MediaTek boot modes
`0E8D:0003` and `0E8D:2000`, and unrecognized devices `0000`. A phone from
another maker in charging or file-transfer mode may not appear by USB.

No profile enables flashing. A new profile needs an entry in
`backend/app/devices/identify.py`, a database migration and evidence from a
real device. Do not add profiles from guesses.
