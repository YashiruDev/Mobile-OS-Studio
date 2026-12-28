# Install silently, test the installed app, uninstall. Run on Windows from the repository root.
$ErrorActionPreference = 'Stop'
$installer = Resolve-Path 'release\Mobile-OS-Studio-Setup-x64.exe'
$target = Join-Path $env:TEMP 'mos-install-test'

# /D must be last and unquoted (NSIS rule).
$setup = Start-Process $installer -ArgumentList '/S', "/D=$target" -PassThru -Wait
if ($setup.ExitCode -ne 0) { throw "Installer exited with $($setup.ExitCode)" }
if (-not (Test-Path "$target\resources\backend\mobile-os-backend.exe")) { throw 'Backend missing after install' }
$shortcut = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Mobile OS Studio.lnk'
if (-not (Test-Path $shortcut)) { throw 'Start menu shortcut missing' }

try {
    node tests/installed/smoke.mjs $target
    if ($LASTEXITCODE -ne 0) { throw 'Installed application test failed' }

    # Uninstall while the adb server the app started is still running, as for a real user.
    $uninstaller = Get-ChildItem $target -Filter 'Uninstall*.exe' | Select-Object -First 1
    if (-not $uninstaller) { throw 'Uninstaller missing' }
    Start-Process $uninstaller.FullName -ArgumentList '/S' -Wait
    # The uninstaller copies itself to %TEMP% and returns early.
    for ($i = 0; $i -lt 60 -and (Test-Path "$target\resources"); $i++) { Start-Sleep 1 }
    if (Test-Path "$target\resources") { throw 'Application files still present after uninstall' }
    if (Test-Path "$target\Mobile OS Studio.exe") { throw 'Application still present after uninstall' }
    if (Test-Path $shortcut) { throw 'Shortcut still present after uninstall' }
}
finally {
    # The adb server deliberately outlives the app; stop it so the job can finish.
    if ($env:ANDROID_HOME) { & "$env:ANDROID_HOME\platform-tools\adb.exe" kill-server 2>$null }
}
Write-Host 'Install, run and uninstall all passed'
