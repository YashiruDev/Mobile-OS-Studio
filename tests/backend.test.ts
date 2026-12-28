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
    const health = await backend.request<{ database: { ok: boolean } }>('GET', '/api/health')
    expect(health.database.ok).toBe(true)
    const scan = await backend.request<{ sources: object }>('GET', '/api/devices', undefined, 90_000)
    expect(Object.keys(scan.sources)).toEqual(['usb', 'adb', 'fastboot'])
    await expect(backend.request('PUT', '/api/settings', { theme: 'neon' })).rejects.toThrow('Unknown theme')
  } finally {
    await backend.stop()
    rmSync(dataDir, { recursive: true, force: true })
  }
  await expect(backend.request('GET', '/api/health')).rejects.toThrow()
}, 120_000)

it('reports a backend that cannot start', async () => {
  await expect(
    startBackend({ command: 'no-such-python', args: [], cwd, dataDir: tmpdir() })
  ).rejects.toThrow()
})
