import type { DeviceSnapshot, SystemStatus } from '../../../shared/api'
import { Card, Page } from '../ui'

export function Dashboard({ status, snapshot }: { status: SystemStatus | null; snapshot: DeviceSnapshot | null }) {
  const health = status?.backend === 'ready' ? status.health : null
  const devices = snapshot?.devices ?? []
  const first = devices[0]
  const value = (label: string) => first?.diagnostics?.find((d) => d.label === label)?.value ?? 'Not available'
  const source = (name: 'usb' | 'adb' | 'fastboot') => {
    const layer = { usb: 'USB', adb: 'ADB', fastboot: 'Fastboot' }[name]
    const state = snapshot?.sources[name].state
    if (!state) return 'Checking…'
    if (state !== 'ok') return state === 'error' ? 'Error' : 'Unavailable'
    const count = devices.filter((d) => (d.detectedBy as string[]).includes(layer)).length
    return count ? `${count} device${count > 1 ? 's' : ''}` : 'Nothing connected'
  }
  const warnings = devices.flatMap((d) => d.limitations.map((text) => `${d.identification.label}: ${text}`))

  return (
    <Page title="Dashboard" intro="Current phone and system status">
      <div className="cards">
        <Card title="Connected device" value={first ? first.identification.label : 'No phone detected'}
          note={devices.length > 1 ? `Showing the first of ${devices.length}. See Device Manager.` : first?.status} />
        <Card title="Manufacturer" value={first?.identification.manufacturer ?? 'Unknown'} />
        <Card title="Model" value={first?.identification.model ?? 'Unknown'}
          note={first ? `Identification: ${first.identification.status}` : undefined} />
        <Card title="Connection type" value={first?.mode ?? 'None'} />
        <Card title="USB" value={source('usb')} />
        <Card title="ADB" value={source('adb')} />
        <Card title="Fastboot" value={source('fastboot')} />
        <Card title="Driver" value={first?.driver ?? 'Not available'} />
        <Card title="Android version" value={value('Android version')} />
        <Card title="Build" value={value('Build')} />
        <Card title="Security patch" value={value('Security patch')} />
        <Card title="Battery" value={value('Battery level')} />
        <Card title="Storage" value={value('Data storage')} />
        <Card title="Local service" value={status === null ? 'Starting…' : health ? 'Running' : 'Unavailable'}
          note={health ? `Version ${health.version}` : undefined} />
        <Card title="Database" value={health ? (health.database.ok ? 'Ready' : 'Error') : '—'} />
        <Card title="Firmware flashing" value="Disabled" note="No recovery procedure has been verified" />
      </div>
      <h2>Diagnostic warnings</h2>
      {warnings.length === 0 ? (
        <p className="empty">No warnings.</p>
      ) : (
        <ul>
          {warnings.map((text, index) => (
            <li key={index}>{text}</li>
          ))}
        </ul>
      )}
    </Page>
  )
}
