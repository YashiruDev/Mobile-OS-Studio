// Starts the real Python backend and talks to it the way the main process does.
import { existsSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { expect, it } from 'vitest'
import { startBackend } from '../src/main/backend'

const cwd = path.resolve('backend')
const venvPython = path.join(cwd, '.venv', ...(process.platform === 'win32' ? ['Scripts', 'python.exe'] : ['bin', 'python']))
const command = process.env['MOS_PYTHON'] ?? (existsSync(venvPython) ? venvPython : 'python')

it('starts, answers authenticated requests and stops', async () => {
  const dataDir = mkdtempSync(path.join(tmpdir(), 'mos-'))
  const backend = await startBackend({ command, args: ['-m', 'app'], cwd, dataDir })
  try {
    expect((await backend.health()).database.ok).toBe(true)
    expect((await backend.operations())[0]?.kind).toBe('app.start')
    const scan = await backend.devices()
    expect(Object.keys(scan.sources)).toEqual(['usb', 'adb', 'fastboot'])
  } finally {
    await backend.stop()
    rmSync(dataDir, { recursive: true, force: true })
  }
  await expect(backend.health()).rejects.toThrow()
}, 40_000)

it('reports a backend that cannot start', async () => {
  await expect(
    startBackend({ command: 'no-such-python', args: [], cwd, dataDir: tmpdir() })
  ).rejects.toThrow()
})
