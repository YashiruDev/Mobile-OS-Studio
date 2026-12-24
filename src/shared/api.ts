/** Contract between the main process, preload and renderer. */
export const CHANNELS = {
  getStatus: 'system:status',
  listOperations: 'operations:list',
  scanDevices: 'devices:scan'
} as const

export interface BackendHealth {
  version: string
  database: { ok: boolean; schemaVersion: number | null }
}

export type SystemStatus =
  | { backend: 'ready'; health: BackendHealth }
  | { backend: 'unavailable'; reason: string }

export interface Operation {
  id: number
  created_at: string
  kind: string
  status: 'success' | 'failure'
  detail: string
}

export interface SourceState {
  state: 'ok' | 'unavailable' | 'error'
  message: string
}

export interface Device {
  id: string
  serialHint: string | null
  detectedBy: ('USB' | 'ADB' | 'Fastboot')[]
  status: string
  usb: { vendorId: string; productId: string; names: string[]; driverProblem: boolean } | null
  identification: { status: 'confirmed' | 'different_model' | 'unconfirmed'; label: string; evidence: string[] }
  diagnostics: { label: string; value: string }[] | null
  limitations: string[]
}

export interface DeviceSnapshot {
  scannedAt: string
  sources: { usb: SourceState; adb: SourceState; fastboot: SourceState }
  devices: Device[]
}

export interface StudioApi {
  scanDevices(): Promise<DeviceSnapshot>
  getStatus(): Promise<SystemStatus>
  listOperations(): Promise<Operation[]>
}
