import type { DownloadAction, DownloadItem } from '../../../shared/api'
import { Page, size, useAction, usePoll, when } from '../ui'

export function Downloads() {
  const downloads = usePoll(() => window.studio.listDownloads(), 1000)
  const action = useAction()
  const act = (item: DownloadItem, what: DownloadAction) => () =>
    action.run(async () => {
      await window.studio.downloadAction(item.id, what)
      await downloads.refresh()
    })
  return (
    <Page title="Download Manager" intro="Downloads you started. Nothing is installed automatically.">
      {action.view}
      {downloads.data?.length === 0 && <p className="empty">No downloads. Start one from Firmware Center.</p>}
      {downloads.data?.map((item) => (
        <article className="card" key={item.id}>
          <h3>{item.path.split(/[\\/]/).pop()}</h3>
          <progress max={item.total_bytes ?? undefined} value={item.total_bytes ? item.bytes_done : undefined} />
          <span>
            {item.state} · {size(item.bytes_done)}
            {item.total_bytes ? ` of ${size(item.total_bytes)}` : ''}
            {item.speed > 0 ? ` · ${size(item.speed)}/s` : ''}
          </span>
          <small>{item.path} · started {when(item.created_at)}</small>
          {item.error && <p role="alert">{item.error}</p>}
          <span className="buttons">
            {(item.state === 'downloading' || item.state === 'queued') && <button onClick={act(item, 'pause')}>Pause</button>}
            {(item.state === 'paused' || item.state === 'failed') && <button onClick={act(item, 'resume')}>Resume</button>}
            {!['completed', 'cancelled', 'verifying'].includes(item.state) && <button onClick={act(item, 'cancel')}>Cancel</button>}
          </span>
        </article>
      ))}
    </Page>
  )
}
