import { useEffect, useState } from 'react'
import type { Operation, SystemStatus } from '../../shared/api'

const REFRESH_MS = 5000

export function App() {
  const [status, setStatus] = useState<SystemStatus | null>(null)
  const [operations, setOperations] = useState<Operation[]>([])

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    async function refresh() {
      try {
        const next = await window.studio.getStatus()
        const history = next.backend === 'ready' ? await window.studio.listOperations() : []
        if (!active) return
        setStatus(next)
        setOperations(history)
      } catch {
        if (active) setStatus({ backend: 'unavailable', reason: 'Could not reach the application service.' })
      }
      if (active) timer = setTimeout(refresh, REFRESH_MS)
    }
    void refresh()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [])

  const health = status?.backend === 'ready' ? status.health : null

  return (
    <main>
      <header>
        <h1>Mobile OS Studio</h1>
        <p>Android device diagnostics and recovery</p>
      </header>

      {status?.backend === 'unavailable' && <p role="alert">{status.reason}</p>}

      <section className="cards" aria-label="System status">
        <Card title="Local service" value={status === null ? 'Starting…' : health ? 'Running' : 'Unavailable'}
          note={health ? `Version ${health.version}` : ''} />
        <Card title="Database" value={health ? (health.database.ok ? 'Ready' : 'Error') : '—'}
          note={health?.database.ok ? `Schema ${health.database.schemaVersion}` : ''} />
        <Card title="Device" value="Detection not available yet" note="Planned for Phase 2 (OPPO A18 CPH2591)" />
        <Card title="Firmware flashing" value="Disabled" note="No recovery procedure has been verified" />
      </section>

      <section aria-labelledby="history">
        <h2 id="history">Recent operations</h2>
        {operations.length === 0 ? (
          <p>No operations to show.</p>
        ) : (
          <table>
            <thead>
              <tr><th>Time</th><th>Operation</th><th>Result</th><th>Detail</th></tr>
            </thead>
            <tbody>
              {operations.map((op) => (
                <tr key={op.id}>
                  <td>{new Date(op.created_at).toLocaleString()}</td>
                  <td>{op.kind}</td>
                  <td>{op.status}</td>
                  <td>{op.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  )
}

function Card({ title, value, note }: { title: string; value: string; note: string }) {
  return (
    <article>
      <h2>{title}</h2>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  )
}
