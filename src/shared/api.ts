/** Contract between the main process, preload and renderer. */
export const CHANNELS = {
  getStatus: 'system:status',
  listOperations: 'operations:list'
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

export interface StudioApi {
  getStatus(): Promise<SystemStatus>
  listOperations(): Promise<Operation[]>
}
