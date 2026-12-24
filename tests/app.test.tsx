// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { App } from '../src/renderer/src/App'
import type { StudioApi } from '../src/shared/api'

afterEach(cleanup)

function stub(api: StudioApi) {
  window.studio = api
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
