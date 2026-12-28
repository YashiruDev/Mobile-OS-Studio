import type { Device, DeviceSnapshot } from '../../../shared/api'
import { Badge, Page, Table, useAction, usePoll, when } from '../ui'

interface Props {
  snapshot: DeviceSnapshot | null
  failed: string
  rescan: () => Promise<void>
}

export function DeviceManager({ snapshot, failed, rescan }: Props) {
  const history = usePoll(() => window.studio.deviceHistory(), 5000)
  const action = useAction()
  return (
    <Page title="Device Manager" intro="Detected phones and how each one was found">
      <p>
        <button disabled={action.busy} onClick={() => action.run(rescan)}>
          Scan devices
        </button>{' '}
        {snapshot && <small>Last scan {when(snapshot.scannedAt)}</small>}
      </p>
      {failed && <p role="alert">Device scan failed. Results below may be out of date. {failed}</p>}
      {!snapshot && !failed && <p>Scanning…</p>}
      {snapshot && (
        <>
          <ul className="plain" aria-label="Detection methods">
            {(['usb', 'adb', 'fastboot'] as const).map((key) => (
              <li key={key}>
                <strong>{key.toUpperCase()} detection:</strong>{' '}
                {snapshot.sources[key].state === 'ok' ? 'Working' : snapshot.sources[key].state}
                {snapshot.sources[key].message && <small> {snapshot.sources[key].message}</small>}
              </li>
            ))}
          </ul>
          {snapshot.devices.length === 0 ? (
            <p className="empty">
              No phone detected by the working methods. Check the cable and port. A charge-only cable or a
              powered-off phone may not appear.
            </p>
          ) : (
            snapshot.devices.map((device) => <DeviceCard key={device.id} device={device} />)
          )}
        </>
      )}
      <h2>Connection history</h2>
      <Table
        head={['Last seen', 'Model', 'Connection', 'Serial', 'First seen']}
        empty="No devices recorded yet."
        rows={(history.data ?? []).map((row) => [
          when(row.last_seen),
          [row.manufacturer, row.model].filter(Boolean).join(' ') || 'Unknown',
          row.connection,
          row.serial_hint ?? '—',
          when(row.first_seen)
        ])}
      />
      {!!history.data?.length && (
        <button
          onClick={() => {
            if (window.confirm('Remove the saved device history from this computer?')) {
              void action.run(async () => {
                await window.studio.clearDeviceHistory()
                await history.refresh()
              })
            }
          }}
        >
          Clear history
        </button>
      )}
      {action.view}
    </Page>
  )
}

function DeviceCard({ device }: { device: Device }) {
  const { identification, usb } = device
  const tone = identification.status === 'confirmed' ? 'good' : identification.status === 'conflicting' ? 'bad' : 'warn'
  return (
    <article className="card" aria-label={identification.label}>
      <h3>{identification.label}</h3>
      <span>
        <Badge tone={tone}>{identification.status}</Badge> <strong>{device.status}</strong>
      </span>
      <small>
        Detected by: {device.detectedBy.join(', ')}
        {device.serialHint && ` · Serial ${device.serialHint}`}
        {usb && ` · USB ${usb.vendorId}:${usb.productId}`}
      </small>
      {usb && usb.names.length > 0 && <small>Windows name: {usb.names.join(', ')}</small>}
      {identification.properties.length > 0 && (
        <Table
          head={['Property', 'Value', 'Source', 'Confidence']}
          empty=""
          rows={identification.properties.map((p) => [p.name, p.value, p.source, p.confidence])}
        />
      )}
      {identification.evidence.map((text) => (
        <small key={text}>{text}</small>
      ))}
      {device.limitations.length > 0 && (
        <ul>
          {device.limitations.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
    </article>
  )
}
