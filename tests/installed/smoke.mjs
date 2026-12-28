// Drives the INSTALLED application on Windows:  node tests/installed/smoke.mjs <install dir>
// No phone is attached; this checks that the packaged app, its backend and the real tools run.
import assert from 'node:assert/strict'
import { spawn, execFileSync } from 'node:child_process'
import { existsSync, mkdirSync } from 'node:fs'
import path from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const exe = path.join(process.argv[2], 'Mobile OS Studio.exe')
assert.ok(existsSync(exe), `not installed: ${exe}`)
const running = (name) => execFileSync('tasklist', ['/FI', `IMAGENAME eq ${name}`, '/NH']).toString().includes(name)

// Remove Python from PATH: the installed app must not need it.
const env = { ...process.env, PATH: `${process.env.SystemRoot}\\System32;${process.env.SystemRoot}` }
delete env.MOS_PYTHON
const child = spawn(exe, ['--remote-debugging-port=9333'], { env, stdio: 'inherit' })

let browser
for (let attempt = 0; attempt < 60 && !browser; attempt++) {
  await sleep(1000)
  browser = await chromium.connectOverCDP('http://127.0.0.1:9333').catch(() => undefined)
}
assert.ok(browser, 'the application window never became reachable')
const page = browser.contexts()[0].pages()[0] ?? (await browser.contexts()[0].waitForEvent('page'))
mkdirSync('reports', { recursive: true })
try {
  await page.getByText('Running', { exact: true }).waitFor({ timeout: 60_000 })
  await page.getByText('Ready', { exact: true }).waitFor()
  await page.screenshot({ path: 'reports/installed-dashboard.png' })

  await page.getByRole('button', { name: 'Device Manager' }).click()
  for (const layer of ['USB', 'ADB', 'FASTBOOT']) {
    await page.getByRole('listitem').filter({ hasText: `${layer} detection: Working` }).waitFor({ timeout: 90_000 })
  }
  await page.screenshot({ path: 'reports/installed-devices.png' })
  for (const name of ['Diagnostics', 'Firmware Center', 'Recovery Center', 'Download Manager',
    'Operation History', 'Settings', 'About']) {
    await page.getByRole('button', { name, exact: true }).click()
    await page.getByRole('heading', { level: 1, name }).waitFor()
    assert.equal(await page.getByRole('alert').count(), 0, `error shown on ${name}`)
  }
  assert.ok(existsSync(path.join(process.env.APPDATA, 'Mobile OS Studio', 'data', 'mobile_os_studio.db')))
} finally {
  await page.screenshot({ path: 'reports/installed-last.png' }).catch(() => {})
  await page.evaluate(() => window.close()).catch(() => {})
}

for (let attempt = 0; attempt < 30 && (running('Mobile OS Studio.exe') || running('mobile-os-backend.exe')); attempt++) {
  await sleep(1000)
}
assert.ok(!running('Mobile OS Studio.exe'), 'application still running after its window closed')
assert.ok(!running('mobile-os-backend.exe'), 'backend process left behind')
child.unref()
console.log('Installed application smoke test passed')
process.exit(0)
