// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from '../src/renderer/src/App'
import type { Device, DeviceSnapshot, StudioApi } from '../src/shared/api'

afterEach(cleanup)

const ok = { state: 'ok' as const, message: '' }
const phone: Device = {
  id: 'device-1', serialHint: '…1234', detectedBy: ['USB'], status: 'Detected over USB only', mode: 'USB only',
  driver: 'No driver is installed.', usb: { vendorId: '22D9', productId: '2764', names: ['OPPO A18'], driverProblem: true },
  identification: { status: 'unknown', label: 'Model not confirmed', evidence: [], properties: [], model: null, manufacturer: null, supported: false },
  diagnostics: null, limitations: ['No ADB or Fastboot connection.']
}
const snapshot = (devices: Device[] = []): DeviceSnapshot => ({
  scannedAt: '2026-01-01T00:00:00+00:00', sources: { usb: ok, adb: ok, fastboot: ok }, devices
})

function stub(overrides: Partial<StudioApi> = {}) {
  const api = {
    getStatus: async () => ({ backend: 'ready', health: { version: '0.9.0', database: { ok: true, schemaVersion: '0002' } } }),
    scanDevices: async () => snapshot([phone]),
    getSettings: async () => ({ theme: 'dark', scan_interval: '5', download_dir: '', platform_tools_dir: '' }),
    listOperations: async () => [], operationCatalog: async () => [], deviceHistory: async () => [],
    listFirmware: async () => [], listDownloads: async () => [],
    listLinks: async () => [{ title: 'OPPO tool', url: 'https://www.oppo.com/en/rom/' }],
    ...overrides
  } as unknown as StudioApi
  window.studio = api
  render(<App />)
}

const open = (name: string) => fireEvent.click(screen.getByRole('button', { name }))

it('shows the dashboard with flashing disabled and applies the theme', async () => {
  stub()
  expect(await screen.findByText('Running')).toBeTruthy()
  expect(await screen.findByText('No driver is installed.')).toBeTruthy()
  expect(screen.getByText('Disabled')).toBeTruthy()
  await vi.waitFor(() => expect(document.documentElement.dataset['theme']).toBe('dark'))
})

it('every section opens', async () => {
  stub()
  await screen.findByText('Running')
  for (const name of ['Device Manager', 'Diagnostics', 'Firmware Center', 'Recovery Center', 'Download Manager',
    'Operation History', 'Settings', 'About', 'Dashboard']) {
    open(name)
    expect(screen.getByRole('heading', { level: 1, name })).toBeTruthy()
  }
})

it('shows detection method and limitations in the device manager', async () => {
  stub()
  await screen.findByText('Running')
  open('Device Manager')
  expect(await screen.findByText(/Detected by: USB/)).toBeTruthy()
  expect(screen.getByText('No ADB or Fastboot connection.')).toBeTruthy()
})

it('reports errors from actions in plain words', async () => {
  stub({ copyReport: async () => { throw new Error("Error invoking remote method 'studio:copyReport': Error: Clipboard busy") } })
  await screen.findByText('Running')
  open('Diagnostics')
  open('Copy')
  expect((await screen.findByRole('alert')).textContent).toBe('Clipboard busy')
})

it('shows an alert when the service is unavailable', async () => {
  stub({ getStatus: async () => ({ backend: 'unavailable', reason: 'Service down' }) })
  expect((await screen.findByRole('alert')).textContent).toBe('Service down')
})
