// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { App } from '../src/renderer/src/App'
import type { StudioApi } from '../src/shared/api'

afterEach(cleanup)

const working = { state: 'ok' as const, message: '' }
const noDevices = async () => ({
  scannedAt: '2026-01-01T00:00:00+00:00',
  sources: { usb: working, adb: working, fastboot: working },
  devices: []
})

function stub(api: Omit<StudioApi, 'scanDevices'> & Partial<StudioApi>) {
  window.studio = { scanDevices: noDevices, ...api }
  render(<App />)
}

it('shows service state and keeps flashing disabled', async () => {
  stub({
    getStatus: async () => ({ backend: 'ready', health: { version: '0.1.0', database: { ok: true, schemaVersion: 1 } } }),
    listOperations: async () => [
      { id: 1, created_at: '2026-01-01T00:00:00+00:00', kind: 'app.start', status: 'success', detail: '' }
    ]
  })
  expect(await screen.findByText('Running')).toBeTruthy()
  expect(await screen.findByText('app.start')).toBeTruthy()
  expect(screen.getByText('Disabled')).toBeTruthy()
})

it('shows an alert when the service is unavailable', async () => {
  stub({ getStatus: async () => ({ backend: 'unavailable', reason: 'Service down' }), listOperations: async () => [] })
  expect((await screen.findByRole('alert')).textContent).toBe('Service down')
})

it('shows detection method, identification and limitations for a device', async () => {
  stub({
    getStatus: async () => ({ backend: 'unavailable', reason: 'x' }),
    listOperations: async () => [],
    scanDevices: async () => ({
      ...(await noDevices()),
      sources: { usb: working, adb: { state: 'unavailable', message: 'adb was not found.' }, fastboot: working },
      devices: [
        {
          id: 'device-1',
          serialHint: '…1234',
          detectedBy: ['USB'],
          status: 'Detected over USB only',
          usb: { vendorId: '22D9', productId: '2764', names: ['OPPO A18'], driverProblem: false },
          identification: { status: 'unconfirmed', label: 'Model not confirmed', evidence: ['Vendor ID only'] },
          diagnostics: null,
          limitations: ['No ADB or Fastboot connection.']
        }
      ]
    })
  })
  expect(await screen.findByText('Model not confirmed')).toBeTruthy()
  expect(screen.getByText(/Detected by: USB/)).toBeTruthy()
  expect(screen.getByText('No ADB or Fastboot connection.')).toBeTruthy()
  expect(screen.getByText('adb was not found.')).toBeTruthy()
})
