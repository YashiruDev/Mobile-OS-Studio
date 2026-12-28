import { useState, type FormEvent } from 'react'
import type { Firmware, FirmwareInput } from '../../../shared/api'
import { Badge, Page, size, useAction, usePoll } from '../ui'

const EMPTY = {
  manufacturer: 'OPPO', model: 'CPH2591', region: '', build: '', android_version: '',
  package_type: 'unknown', source_url: '', size_bytes: '', sha256: ''
}

const FIELDS: [keyof typeof EMPTY, string, boolean][] = [
  ['manufacturer', 'Manufacturer', true], ['model', 'Model', true], ['region', 'Region', true],
  ['build', 'Build number', true], ['android_version', 'Android version', true],
  ['source_url', 'Official download address (https)', true], ['size_bytes', 'File size in bytes', false],
  ['sha256', 'SHA-256 published by the manufacturer', false]
]

export function FirmwareCenter() {
  const firmware = usePoll(() => window.studio.listFirmware(), 10_000)
  const action = useAction()
  const [form, setForm] = useState(EMPTY)

  function submit(event: FormEvent) {
    event.preventDefault()
    const input: FirmwareInput = {
      ...form,
      size_bytes: form.size_bytes ? Number(form.size_bytes) : null,
      sha256: form.sha256.trim() || null
    }
    void action.run(async () => {
      await window.studio.addFirmware(input)
      setForm(EMPTY)
      await firmware.refresh()
      return 'Firmware record added.'
    })
  }

  return (
    <Page title="Firmware Center" intro="Records of official packages and their checks. Nothing is installed on a phone.">
      <p className="note">
        No firmware is included, and no official direct download for the CPH2591 has been verified. OPPO provides
        its own update tool; see Recovery Center for the link.
      </p>
      {action.view}
      {firmware.error && <p role="alert">{firmware.error}</p>}
      {firmware.data?.length === 0 && <p className="empty">The catalog is empty.</p>}
      {firmware.data?.map((item) => (
        <Entry key={item.id} item={item} busy={action.busy} run={action.run} refresh={firmware.refresh} />
      ))}
      <details>
        <summary>Add a package from an official source</summary>
        <form onSubmit={submit}>
          {FIELDS.map(([key, label, required]) => (
            <label key={key}>
              {label}
              <input required={required} value={form[key]} inputMode={key === 'size_bytes' ? 'numeric' : undefined}
                pattern={key === 'size_bytes' ? '[0-9]*' : undefined}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
            </label>
          ))}
          <label>
            Package type
            <select value={form.package_type} onChange={(e) => setForm({ ...form, package_type: e.target.value })}>
              {['full OTA', 'incremental OTA', 'service package', 'unknown'].map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <button disabled={action.busy} type="submit">Add record</button>
        </form>
      </details>
    </Page>
  )
}

interface EntryProps {
  item: Firmware
  busy: boolean
  run: (action: () => Promise<string | void>) => Promise<void>
  refresh: () => Promise<void>
}

function Entry({ item, busy, run, refresh }: EntryProps) {
  const outcome = item.compatibility.outcome
  const act = (work: () => Promise<string | void>) => () => run(async () => {
    const text = await work()
    await refresh()
    return text
  })
  return (
    <article className="card">
      <h3>{item.manufacturer} {item.model} · {item.build}</h3>
      <span>
        <Badge tone={outcome === 'Compatible' ? 'good' : outcome === 'Incompatible' ? 'bad' : 'warn'}>{outcome}</Badge>{' '}
        {item.region} · Android {item.android_version} · {item.package_type}
        {item.size_bytes ? ` · ${size(item.size_bytes)}` : ''}
      </span>
      <small>Source: {item.source_url}</small>
      <small>SHA-256: {item.sha256 ?? 'none published'} · Check: {item.verification} · Details entered by a user</small>
      <ul>{item.compatibility.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      <span className="buttons">
        <button disabled={busy} onClick={act(async () => {
          await window.studio.downloadFirmware(item.id)
          return 'Download started. See Download Manager.'
        })}>Download</button>
        <button disabled={busy} onClick={act(async () => {
          const status = await window.studio.verifyFirmwareFile(item.id)
          return status ? `Check result: ${status}` : undefined
        })}>Verify a file…</button>
        <button disabled={busy} onClick={() => {
          if (window.confirm('Remove this record? Downloaded files are kept.')) {
            void act(() => window.studio.removeFirmware(item.id))()
          }
        }}>Remove</button>
        <button disabled title="No recovery procedure has been verified">Flash (disabled)</button>
      </span>
    </article>
  )
}
