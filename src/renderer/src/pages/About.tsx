import type { DeviceSnapshot, SystemStatus } from '../../../shared/api'
import { Page, Table } from '../ui'

export function About({ status, snapshot }: { status: SystemStatus | null; snapshot: DeviceSnapshot | null }) {
  return (
    <Page title="About" intro="Mobile OS Studio: Android device diagnostics and recovery for Windows">
      <p>Version {status?.backend === 'ready' ? status.health.version : 'unknown'}. For Windows 10 and 11, 64-bit.</p>
      <h2>Component check</h2>
      <Table
        head={['Component', 'State', 'Note']}
        empty="Checking…"
        rows={snapshot ? (['usb', 'adb', 'fastboot'] as const).map((key) => [
          key.toUpperCase(), snapshot.sources[key].state, snapshot.sources[key].message || 'Ready'
        ]) : []}
      />
      <p>
        This app is not made or endorsed by OPPO or Google. It does not bypass locks or account protection, and it
        does not flash, unlock or erase phones.
      </p>
    </Page>
  )
}
