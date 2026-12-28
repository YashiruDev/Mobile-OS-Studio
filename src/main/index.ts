import {
  app, BrowserWindow, clipboard, dialog, ipcMain, net, protocol, session, shell, type IpcMainInvokeEvent
} from 'electron'
import { existsSync } from 'node:fs'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { channel, METHODS } from '../shared/api'
import { startBackend, type Backend, type BackendLaunch } from './backend'
import { createHandlers, type Desktop } from './handlers'
import { APP_HOST, APP_SCHEME, CONTENT_SECURITY_POLICY, isTrustedUrl, resolveBundlePath } from './security'

const devServerUrl = app.isPackaged ? undefined : process.env['ELECTRON_RENDERER_URL']
const rendererRoot = path.join(__dirname, '../renderer')

protocol.registerSchemesAsPrivileged([
  { scheme: APP_SCHEME, privileges: { standard: true, secure: true, supportFetchAPI: true } }
])

let backend: Promise<Backend> | undefined

function backendLaunch(): BackendLaunch {
  const dataDir = path.join(app.getPath('userData'), 'data')
  if (app.isPackaged) {
    // Built by PyInstaller.
    const dir = path.join(process.resourcesPath, 'backend')
    return { command: path.join(dir, 'mobile-os-backend.exe'), args: [], cwd: dir, dataDir }
  }
  const cwd = path.join(app.getAppPath(), 'backend')
  const venvPython =
    process.platform === 'win32'
      ? path.join(cwd, '.venv', 'Scripts', 'python.exe')
      : path.join(cwd, '.venv', 'bin', 'python')
  const command = process.env['MOS_PYTHON'] ?? (existsSync(venvPython) ? venvPython : 'python')
  return { command, args: ['-m', 'app'], cwd, dataDir }
}

function assertTrustedSender(event: IpcMainInvokeEvent): void {
  const frame = event.senderFrame
  if (!frame || frame !== event.sender.mainFrame || !isTrustedUrl(frame.url, devServerUrl)) {
    throw new Error('Untrusted IPC sender')
  }
}

const desktop: Desktop = {
  async chooseFile() {
    const result = await dialog.showOpenDialog({ properties: ['openFile'] })
    return result.canceled ? null : (result.filePaths[0] ?? null)
  },
  async chooseFolder() {
    const result = await dialog.showOpenDialog({ properties: ['openDirectory', 'createDirectory'] })
    return result.canceled ? null : (result.filePaths[0] ?? null)
  },
  async saveFile(defaultName, content) {
    const result = await dialog.showSaveDialog({ defaultPath: defaultName })
    if (result.canceled || !result.filePath) return false
    await writeFile(result.filePath, content, 'utf8')
    return true
  },
  copy: (text) => clipboard.writeText(text),
  openExternal: (url) => shell.openExternal(url)
}

function registerIpc(): void {
  const handlers = createHandlers(() => backend!, desktop)
  for (const method of METHODS) {
    ipcMain.handle(channel(method), (event, ...args: unknown[]) => {
      assertTrustedSender(event)
      return handlers[method](...args)
    })
  }
}

function createWindow(): void {
  const window = new BrowserWindow({
    width: 1200,
    height: 780,
    minWidth: 900,
    minHeight: 600,
    show: false,
    autoHideMenuBar: true,
    backgroundColor: '#0f141a',
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  })
  window.once('ready-to-show', () => window.show())
  void window.loadURL(devServerUrl ?? `${APP_SCHEME}://${APP_HOST}/index.html`)
}

app.on('web-contents-created', (_event, contents) => {
  contents.setWindowOpenHandler(() => ({ action: 'deny' }))
  contents.on('will-navigate', (event, url) => {
    if (!isTrustedUrl(url, devServerUrl)) event.preventDefault()
  })
  contents.on('will-attach-webview', (event) => event.preventDefault())
})

if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => {
    const [window] = BrowserWindow.getAllWindows()
    if (window?.isMinimized()) window.restore()
    window?.focus()
  })

  void app.whenReady().then(() => {
    session.defaultSession.setPermissionRequestHandler((_wc, _permission, callback) => callback(false))

    protocol.handle(APP_SCHEME, async (request) => {
      const url = new URL(request.url)
      const file = url.host === APP_HOST ? resolveBundlePath(rendererRoot, url.pathname) : null
      if (!file || !existsSync(file)) return new Response('Not found', { status: 404 })
      const response = await net.fetch(pathToFileURL(file).toString())
      const headers = new Headers(response.headers)
      headers.set('Content-Security-Policy', CONTENT_SECURITY_POLICY)
      return new Response(response.body, { status: response.status, headers })
    })

    app.setAppUserModelId('com.yashirudev.mobileosstudio')
    backend = startBackend(backendLaunch())
    backend.catch((error) => console.error('Backend failed to start:', error))
    registerIpc()
    createWindow()
  })

  app.on('window-all-closed', () => app.quit())

  let stopping = false
  app.on('before-quit', (event) => {
    if (stopping || !backend) return
    event.preventDefault()
    stopping = true
    void backend
      .then((running) => running.stop())
      .catch(() => undefined)
      .finally(() => app.quit())
  })
}
