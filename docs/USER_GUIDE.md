# User guide

| Section | Use |
|---|---|
| Dashboard | The first connected phone and the state of each detection method |
| Device Manager | Every detected device, evidence, **Scan devices**, connection history |
| Diagnostics | Reported values; export TXT or JSON, or copy |
| Firmware Center | Records of official packages; download or verify a file |
| Recovery Center | Current mode, driver help, official links, checklist |
| Download Manager | Progress, speed, pause, resume, cancel |
| Operation History | What the app did, and what it can and cannot do |
| Settings | Theme, scan interval, download and Platform-Tools folders |
| About | Version and component check |

## Identification words

- **Confirmed:** Android reported it over an authorized ADB connection.
- **Probable:** only an unverified hint, such as a USB device name.
- **Unknown:** not enough information.
- **Conflicting:** sources disagree. Do not rely on any of them.

## Firmware

The catalog starts empty. A record accepts only `https` addresses on
`oppo.com` or `coloros.com`. Details you type are not checked with OPPO, so a
matching package is reported as **Requires manufacturer verification**, never
as compatible. **Verify a file** compares a file you already have with the
record's SHA-256. Without a published SHA-256 a file cannot be verified.
