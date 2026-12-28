# Release

1. Set the version in `package.json` and `backend/app/__init__.py`.
2. Run the **Prepare release** workflow (or push a `v*` tag).
3. It tests, builds, checks the installed app and uploads the installer,
   SHA-256, commit information, reports and release notes.
4. Complete [hardware testing](WINDOWS_HARDWARE_TESTING.md).
5. Publishing a GitHub Release is a manual step that needs the owner's approval.
   No workflow does it.

The installer is unsigned. Code signing needs a certificate.
