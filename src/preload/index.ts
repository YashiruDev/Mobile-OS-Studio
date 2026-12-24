import { contextBridge, ipcRenderer } from 'electron'
import { CHANNELS, type StudioApi } from '../shared/api'

// Expose fixed methods only. Never expose ipcRenderer or accept channel names.
const api: StudioApi = {
  getStatus: () => ipcRenderer.invoke(CHANNELS.getStatus),
  listOperations: () => ipcRenderer.invoke(CHANNELS.listOperations)
}

contextBridge.exposeInMainWorld('studio', api)
