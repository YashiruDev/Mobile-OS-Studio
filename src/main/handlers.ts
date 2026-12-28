/** One validated handler per renderer method. No Electron imports, so it can be unit tested. */
import type { Method, SystemStatus } from '../shared/api'
import type { Backend } from './backend'

export interface Desktop {
  chooseFile(): Promise<string | null>
  chooseFolder(): Promise<string | null>
  saveFile(defaultName: string, content: string): Promise<boolean>
  copy(text: string): void
  openExternal(url: string): Promise<void>
}

const LINK_HOSTS = ['www.oppo.com', 'support.oppo.com', 'developer.android.com']
const LONG_TIMEOUT_MS = 15 * 60_000 // hashing a multi-gigabyte package
const SCAN_TIMEOUT_MS = 90_000

function id(value: unknown): number {
  if (!Number.isSafeInteger(value) || (value as number) < 1) throw new Error('Invalid id')
  return value as number
}

function oneOf<T extends string>(value: unknown, allowed: readonly T[]): T {
  if (!allowed.includes(value as T)) throw new Error('Invalid value')
  return value as T
}

function record(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new Error('Invalid input')
  return value as Record<string, unknown>
}

export function isAllowedLink(value: unknown): value is string {
  if (typeof value !== 'string') return false
  try {
    const url = new URL(value)
    return url.protocol === 'https:' && !url.username && !url.port && LINK_HOSTS.includes(url.hostname)
  } catch {
    return false
  }
}

export function createHandlers(
  backend: () => Promise<Backend>,
  desktop: Desktop
): Record<Method, (...args: unknown[]) => Promise<unknown>> {
  const call = async <T = unknown>(method: string, route: string, body?: unknown, timeout?: number): Promise<T> =>
    (await backend()).request<T>(method, route, body, timeout)
  const report = async (format: 'json' | 'txt'): Promise<string> =>
    (await call<{ content: string }>('GET', `/api/report?format=${format}`, undefined, SCAN_TIMEOUT_MS)).content
  const folder = (value: unknown) => oneOf(value, ['download_dir', 'platform_tools_dir'] as const)

  return {
    async getStatus(): Promise<SystemStatus> {
      try {
        return { backend: 'ready', health: await call('GET', '/api/health') }
      } catch (error) {
        console.error(error)
        return { backend: 'unavailable', reason: 'The local service is not responding. Restart the app.' }
      }
    },
    scanDevices: () => call('GET', '/api/devices', undefined, SCAN_TIMEOUT_MS),
    listOperations: () => call('GET', '/api/operations?limit=200'),
    operationCatalog: () => call('GET', '/api/operations/catalog'),
    deviceHistory: () => call('GET', '/api/devices/history'),
    clearDeviceHistory: async () => void (await call('DELETE', '/api/devices/history')),
    listFirmware: () => call('GET', '/api/firmware', undefined, SCAN_TIMEOUT_MS),
    addFirmware: async (input) => void (await call('POST', '/api/firmware', record(input))),
    removeFirmware: async (value) => void (await call('DELETE', `/api/firmware/${id(value)}`)),
    async verifyFirmwareFile(value) {
      const firmwareId = id(value)
      // The path comes from the system dialog, never from the renderer.
      const path = await desktop.chooseFile()
      if (!path) return null
      const route = `/api/firmware/${firmwareId}/verify`
      return (await call<{ status: string }>('POST', route, { path }, LONG_TIMEOUT_MS)).status
    },
    downloadFirmware: async (value) => void (await call('POST', `/api/firmware/${id(value)}/download`)),
    listDownloads: () => call('GET', '/api/downloads'),
    downloadAction: async (value, action) =>
      void (await call('POST', `/api/downloads/${id(value)}/${oneOf(action, ['pause', 'resume', 'cancel'] as const)}`)),
    getSettings: () => call('GET', '/api/settings'),
    updateSettings(input) {
      const changes = record(input)
      if (Object.keys(changes).some((key) => key !== 'theme' && key !== 'scan_interval')) {
        return Promise.reject(new Error('Invalid setting'))
      }
      return call('PUT', '/api/settings', changes)
    },
    async chooseFolder(value) {
      const key = folder(value)
      const path = await desktop.chooseFolder()
      return path ? call('PUT', '/api/settings', { [key]: path }) : call('GET', '/api/settings')
    },
    resetFolder: async (value) => call('PUT', '/api/settings', { [folder(value)]: '' }),
    async exportReport(value) {
      const format = oneOf(value, ['json', 'txt'] as const)
      return desktop.saveFile(`mobile-os-studio-report.${format}`, await report(format))
    },
    copyReport: async () => desktop.copy(await report('txt')),
    listLinks: () => call('GET', '/api/links'),
    async openLink(url) {
      if (!isAllowedLink(url)) throw new Error('This link is not on the approved list')
      await desktop.openExternal(url)
    }
  }
}
