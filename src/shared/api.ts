/** Contract between the main process, preload and renderer. */
export const METHODS = [
  'getStatus', 'scanDevices', 'listOperations', 'operationCatalog', 'deviceHistory', 'clearDeviceHistory',
  'listFirmware', 'addFirmware', 'removeFirmware', 'verifyFirmwareFile', 'downloadFirmware', 'listDownloads',
  'downloadAction', 'getSettings', 'updateSettings', 'chooseFolder', 'resetFolder', 'exportReport', 'copyReport',
  'listLinks', 'openLink'
] as const

export type Method = (typeof METHODS)[number]
export const channel = (method: Method): string => `studio:${method}`

export interface BackendHealth {
  version: string
  database: { ok: boolean; schemaVersion: string | null }
}

export type SystemStatus =
  | { backend: 'ready'; health: BackendHealth }
  | { backend: 'unavailable'; reason: string }

export interface Operation {
  id: number
  created_at: string
  kind: string
  status: 'success' | 'failure' | 'blocked'
  detail: string
  risk: string
}

export interface OperationSpec {
  name: string
  title: string
  description: string
  risk: 'read-only' | 'non-destructive' | 'destructive' | 'restricted'
  permissions: string
  compatibility: string
  enabled: boolean
}

export interface SourceState {
  state: 'ok' | 'unavailable' | 'error'
  message: string
}

export interface DeviceProperty {
  name: string
  value: string
  source: string
  confidence: 'confirmed' | 'probable' | 'unknown' | 'conflicting'
}

export interface Device {
  id: string
  serialHint: string | null
  detectedBy: ('USB' | 'ADB' | 'Fastboot')[]
  status: string
  mode: string
  driver: string | null
  usb: { vendorId: string; productId: string; names: string[]; driverProblem: boolean } | null
  identification: {
    status: DeviceProperty['confidence']
    label: string
    evidence: string[]
    properties: DeviceProperty[]
    model: string | null
    manufacturer: string | null
    supported: boolean
  }
  diagnostics: { label: string; value: string }[] | null
  limitations: string[]
}

export interface DeviceSnapshot {
  scannedAt: string
  sources: { usb: SourceState; adb: SourceState; fastboot: SourceState }
  devices: Device[]
}

export interface SeenDevice {
  serial_hint: string | null
  manufacturer: string | null
  model: string | null
  connection: string
  first_seen: string
  last_seen: string
}

export interface FirmwareInput {
  manufacturer: string
  model: string
  region: string
  build: string
  android_version: string
  package_type: string
  source_url: string
  size_bytes: number | null
  sha256: string | null
}

export interface Firmware extends FirmwareInput {
  id: number
  file_name: string
  trust: string
  verification: string
  added_at: string
  compatibility: { outcome: string; reasons: string[] }
}

export interface DownloadItem {
  id: number
  firmware_id: number
  state: 'queued' | 'downloading' | 'verifying' | 'paused' | 'completed' | 'failed' | 'cancelled'
  bytes_done: number
  total_bytes: number | null
  path: string
  error: string
  speed: number
  created_at: string
}

export interface Settings {
  theme: 'system' | 'dark' | 'light'
  scan_interval: string
  download_dir: string
  platform_tools_dir: string
}

export type FolderSetting = 'download_dir' | 'platform_tools_dir'
export type ReportFormat = 'json' | 'txt'
export type DownloadAction = 'pause' | 'resume' | 'cancel'

export interface StudioApi {
  getStatus(): Promise<SystemStatus>
  scanDevices(): Promise<DeviceSnapshot>
  listOperations(): Promise<Operation[]>
  operationCatalog(): Promise<OperationSpec[]>
  deviceHistory(): Promise<SeenDevice[]>
  clearDeviceHistory(): Promise<void>
  listFirmware(): Promise<Firmware[]>
  addFirmware(input: FirmwareInput): Promise<void>
  removeFirmware(id: number): Promise<void>
  /** Opens a file picker. Resolves to null if the user cancels. */
  verifyFirmwareFile(id: number): Promise<string | null>
  downloadFirmware(id: number): Promise<void>
  listDownloads(): Promise<DownloadItem[]>
  downloadAction(id: number, action: DownloadAction): Promise<void>
  getSettings(): Promise<Settings>
  updateSettings(changes: Partial<Pick<Settings, 'theme' | 'scan_interval'>>): Promise<Settings>
  chooseFolder(setting: FolderSetting): Promise<Settings>
  resetFolder(setting: FolderSetting): Promise<Settings>
  exportReport(format: ReportFormat): Promise<boolean>
  copyReport(): Promise<void>
  listLinks(): Promise<{ title: string; url: string }[]>
  openLink(url: string): Promise<void>
}
