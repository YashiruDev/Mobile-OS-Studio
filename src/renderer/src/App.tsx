import { useEffect, useState } from 'react'
import type { Settings, SystemStatus } from '../../shared/api'
import { About } from './pages/About'
import { Dashboard } from './pages/Dashboard'
import { DeviceManager } from './pages/DeviceManager'
import { Diagnostics } from './pages/Diagnostics'
import { Downloads } from './pages/Downloads'
import { FirmwareCenter } from './pages/FirmwareCenter'
import { History } from './pages/History'
import { RecoveryCenter } from './pages/RecoveryCenter'
import { SettingsPage } from './pages/SettingsPage'
import { usePoll } from './ui'

const PAGES = [
  ['Dashboard', 'M3 3h8v8H3zM13 3h8v5h-8zM13 10h8v11h-8zM3 13h8v8H3z'],
  ['Device Manager', 'M7 2h10v20H7zM11 18h2'],
  ['Diagnostics', 'M3 12h4l3-8 4 16 3-8h4'],
  ['Firmware Center', 'M6 6h12v12H6zM9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4'],
  ['Recovery Center', 'M12 3a9 9 0 1 0 9 9M12 3v6M12 3l4 3'],
  ['Download Manager', 'M12 3v12M7 11l5 5 5-5M4 21h16'],
  ['Operation History', 'M4 6h16M4 12h16M4 18h10'],
  ['Settings', 'M4 7h10M18 7h2M4 17h4M12 17h8M16 5v4M10 15v4'],
  ['About', 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 11v6M12 7v1']
] as const

export function App() {
  const [page, setPage] = useState<string>('Dashboard')
  const [settings, setSettings] = useState<Settings | null>(null)
  const status = usePoll<SystemStatus>(() => window.studio.getStatus(), 5000)
  const interval = Number(settings?.scan_interval ?? 5) * 1000
  const devices = usePoll(() => window.studio.scanDevices(), interval)

  const ready = status.data?.backend === 'ready'
  useEffect(() => {
    if (ready) window.studio.getSettings().then(setSettings).catch(() => undefined)
  }, [ready])
  useEffect(() => {
    document.documentElement.dataset['theme'] = settings?.theme ?? 'system'
  }, [settings?.theme])

  const shared = { status: status.data, snapshot: devices.data }
  return (
    <div className="layout">
      <nav aria-label="Sections">
        <strong>Mobile OS Studio</strong>
        {PAGES.map(([name, icon]) => (
          <button key={name} aria-current={page === name ? 'page' : undefined} onClick={() => setPage(name)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon} /></svg>
            {name}
          </button>
        ))}
      </nav>
      <main>
        {status.data?.backend === 'unavailable' && <p role="alert">{status.data.reason}</p>}
        {page === 'Dashboard' && <Dashboard {...shared} />}
        {page === 'Device Manager' && <DeviceManager snapshot={devices.data} failed={devices.error} rescan={devices.refresh} />}
        {page === 'Diagnostics' && <Diagnostics snapshot={devices.data} />}
        {page === 'Firmware Center' && <FirmwareCenter />}
        {page === 'Recovery Center' && <RecoveryCenter snapshot={devices.data} />}
        {page === 'Download Manager' && <Downloads />}
        {page === 'Operation History' && <History />}
        {page === 'Settings' && <SettingsPage settings={settings} onChange={setSettings} />}
        {page === 'About' && <About {...shared} />}
      </main>
    </div>
  )
}
