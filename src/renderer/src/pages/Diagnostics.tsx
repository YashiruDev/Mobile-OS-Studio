import type { DeviceSnapshot } from '../../../shared/api'
import { Page, Table, useAction } from '../ui'

export function Diagnostics({ snapshot }: { snapshot: DeviceSnapshot | null }) {
  const action = useAction()
  const devices = snapshot?.devices ?? []
  return (
    <Page title="Diagnostics" intro="What the phone and Windows report. This does not test hardware health.">
      <p className="buttons">
        <button disabled={action.busy} onClick={() => action.run(async () => {
          return (await window.studio.exportReport('txt')) ? 'Report saved.' : undefined
        })}>Export TXT</button>
        <button disabled={action.busy} onClick={() => action.run(async () => {
          return (await window.studio.exportReport('json')) ? 'Report saved.' : undefined
        })}>Export JSON</button>
        <button disabled={action.busy} onClick={() => action.run(async () => {
          await window.studio.copyReport()
          return 'Diagnostic information copied.'
        })}>Copy</button>
      </p>
      <small>Reports show only the last four characters of serial numbers.</small>
      {action.view}
      {devices.length === 0 && <p className="empty">Connect a phone to see diagnostics.</p>}
      {devices.map((device) => (
        <article className="card" key={device.id}>
          <h3>{device.identification.label}</h3>
          <small>{device.status}</small>
          <Table
            head={['Item', 'Reported value']}
            empty="No diagnostics. They need an authorized ADB connection, or Fastboot mode."
            rows={(device.diagnostics ?? []).map((item) => [item.label, item.value])}
          />
        </article>
      ))}
    </Page>
  )
}
