import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { createInterface } from 'node:readline'
import type { BackendHealth, DeviceSnapshot, Operation } from '../shared/api'

export interface BackendLaunch {
  command: string
  args: string[]
  cwd: string
  dataDir: string
}

export interface Backend {
  health(): Promise<BackendHealth>
  operations(): Promise<Operation[]>
  devices(): Promise<DeviceSnapshot>
  stop(): Promise<void>
}

const STARTUP_TIMEOUT_MS = 30_000
const REQUEST_TIMEOUT_MS = 5_000
const SHUTDOWN_TIMEOUT_MS = 5_000
// A first scan starts PowerShell and the adb server, then queries each device.
const SCAN_TIMEOUT_MS = 90_000

export async function startBackend(launch: BackendLaunch): Promise<Backend> {
  // The token exists only in this process and the child. The renderer never sees it.
  const token = randomBytes(32).toString('hex')
  const child = spawn(launch.command, launch.args, {
    cwd: launch.cwd,
    env: { ...process.env, MOS_API_TOKEN: token, MOS_DATA_DIR: launch.dataDir },
    stdio: 'pipe',
    windowsHide: true
  })
  const exited = new Promise<void>((resolve) => {
    child.once('exit', () => resolve())
    child.once('error', () => resolve())
  })
  child.stderr.on('data', (chunk: Buffer) => process.stderr.write(chunk))

  let port: number
  try {
    port = await waitForPort(child)
  } catch (error) {
    child.kill()
    throw error
  }

  async function get<T>(route: string, timeoutMs = REQUEST_TIMEOUT_MS): Promise<T> {
    const response = await fetch(`http://127.0.0.1:${port}${route}`, {
      headers: { Authorization: `Bearer ${token}` },
      signal: AbortSignal.timeout(timeoutMs)
    })
    if (!response.ok) throw new Error(`Backend request failed (${response.status})`)
    return (await response.json()) as T
  }

  return {
    health: () => get<BackendHealth>('/api/health'),
    operations: () => get<Operation[]>('/api/operations?limit=20'),
    devices: () => get<DeviceSnapshot>('/api/devices', SCAN_TIMEOUT_MS),
    async stop() {
      child.stdin.end()
      const timer = setTimeout(() => child.kill(), SHUTDOWN_TIMEOUT_MS)
      await exited
      clearTimeout(timer)
    }
  }
}

function waitForPort(child: ChildProcessWithoutNullStreams): Promise<number> {
  return new Promise((resolve, reject) => {
    const lines = createInterface({ input: child.stdout })
    const timer = setTimeout(() => reject(new Error('Backend startup timed out')), STARTUP_TIMEOUT_MS)
    const fail = (error: Error): void => {
      clearTimeout(timer)
      reject(error)
    }
    child.once('error', fail)
    child.once('exit', (code) => fail(new Error(`Backend exited during startup (code ${code})`)))
    lines.on('line', (line) => {
      try {
        const message = JSON.parse(line) as { event?: string; port?: number }
        if (message.event === 'ready' && Number.isInteger(message.port)) {
          clearTimeout(timer)
          resolve(message.port as number)
        }
      } catch {
        // Ignore non-protocol output.
      }
    })
  })
}
