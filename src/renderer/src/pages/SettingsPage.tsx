import type { FolderSetting, Settings } from '../../../shared/api'
import { Page, useAction } from '../ui'

export function SettingsPage({ settings, onChange }: { settings: Settings | null; onChange: (s: Settings) => void }) {
  const action = useAction()
  const apply = (work: () => Promise<Settings>) => action.run(async () => onChange(await work()))
  if (!settings) return <Page title="Settings" intro="Preferences"><p>Loading…</p></Page>

  const folder = (key: FolderSetting, label: string, fallback: string) => (
    <div className="card">
      <h2>{label}</h2>
      <span>{settings[key] || fallback}</span>
      <span className="buttons">
        <button disabled={action.busy} onClick={() => apply(() => window.studio.chooseFolder(key))}>Choose folder…</button>
        <button disabled={action.busy || !settings[key]} onClick={() => apply(() => window.studio.resetFolder(key))}>
          Use default
        </button>
      </span>
    </div>
  )

  return (
    <Page title="Settings" intro="Preferences for this computer">
      <form>
        <label>
          Theme
          <select value={settings.theme}
            onChange={(e) => apply(() => window.studio.updateSettings({ theme: e.target.value as Settings['theme'] }))}>
            <option value="system">Match Windows</option>
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </select>
        </label>
        <label>
          Scan for devices every
          <select value={settings.scan_interval}
            onChange={(e) => apply(() => window.studio.updateSettings({ scan_interval: e.target.value }))}>
            {['3', '5', '10', '30'].map((s) => <option key={s} value={s}>{s} seconds</option>)}
          </select>
        </label>
      </form>
      {folder('download_dir', 'Download folder', 'Default: inside the app data folder')}
      {folder('platform_tools_dir', 'Android Platform-Tools folder', 'Default: found automatically')}
      <small>Choose only a Platform-Tools folder you downloaded from Google. The app runs adb and fastboot from it.</small>
      {action.view}
    </Page>
  )
}
