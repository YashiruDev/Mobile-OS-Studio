import { contextBridge, ipcRenderer } from 'electron'
import { channel, METHODS, type StudioApi } from '../shared/api'

// Only the fixed method names are exposed. The renderer cannot name a channel.
const api = Object.fromEntries(
  METHODS.map((method) => [method, (...args: unknown[]) => ipcRenderer.invoke(channel(method), ...args)])
) as unknown as StudioApi

contextBridge.exposeInMainWorld('studio', api)
