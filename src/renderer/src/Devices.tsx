import { useEffect, useState } from 'react'
import type { Device, DeviceSnapshot } from '../../shared/api'

const REFRESH_MS = 5000
const SOURCES = [
  ['usb', 'USB'],
  ['adb', 'ADB'],
  ['fastboot', 'Fastboot']
] as const

export function Devices() {
  const [snapshot, setSnapshot] = useState<DeviceSnapshot | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    // The next scan is scheduled only after this one ends, so scans never overlap.
    async function scan() {
      try {
        const next = await window.studio.scanDevices()
        if (!active) return
        setSnapshot(next)
        setFailed(false)
      } catch {
        if (active) setFailed(true)
      }
      if (active) timer = setTimeout(scan, REFRESH_MS)
    }
    void scan()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [])

  return (
    <section aria-labelledby="devices">
      <h2 id="devices">Devices</h2>
      {failed && <p role="alert">Device scan failed. Any results shown below may be out of date.</p>}
      {!snapshot && !failed && <p>Scanning…</p>}
      {snapshot && (
        <>
          <ul className="sources" aria-label="Detection methods">
            {SOURCES.map(([key, name]) => {
              const source = snapshot.sources[key]
              return (
                <li key={key}>
                  <strong>{name} detection:</strong> {source.state === 'ok' ? 'Working' : source.state}
                  {source.message && <small> {source.message}</small>}
                </li>
              )
            })}
          </ul>
          {snapshot.devices.length === 0 ? (
            <p>
              No phone detected by the working methods. Check the cable and port. A charge-only cable or a
              powered-off phone may not appear.
            </p>
          ) : (
            <div className="devices">
              {snapshot.devices.map((device) => (
                <DeviceCard key={device.id} device={device} />
              ))}
            </div>
          )}
          <p>
            <small>
              Last scan {new Date(snapshot.scannedAt).toLocaleTimeString()}. All checks are read-only. Nothing
              here tests hardware health.
            </small>
          </p>
        </>
      )}
    </section>
  )
}

function DeviceCard({ device }: { device: Device }) {
  const { identification, usb } = device
  return (
    <article aria-label={identification.label}>
      <h3>{identification.label}</h3>
      <strong>{device.status}</strong>
      <small>
        Detected by: {device.detectedBy.join(', ')}
        {device.serialHint && ` · Serial ${device.serialHint}`}
        {usb && ` · USB ${usb.vendorId}:${usb.productId}`}
      </small>
      {usb && usb.names.length > 0 && <small>Windows name: {usb.names.join(', ')}</small>}
      {identification.evidence.length > 0 && <List title="Identification evidence" items={identification.evidence} />}
      {device.diagnostics && (
        <dl>
          {device.diagnostics.map((item) => (
            <div key={item.label}>
              <dt>{item.label}</dt>
              <dd>{item.value}</dd>
            </div>
          ))}
        </dl>
      )}
      {device.limitations.length > 0 && <List title="Limitations" items={device.limitations} />}
    </article>
  )
}

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h4>{title}</h4>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  )
}
