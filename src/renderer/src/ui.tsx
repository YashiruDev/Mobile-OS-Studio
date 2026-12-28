import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'

export function message(error: unknown): string {
  const text = error instanceof Error ? error.message : String(error)
  return text.replace(/^Error invoking remote method '[^']+': (Error: )?/, '')
}

/** Load, then reload every `everyMs`. A new load starts only after the last one ends. */
export function usePoll<T>(load: () => Promise<T>, everyMs: number) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const loader = useRef(load)
  loader.current = load

  const refresh = useCallback(async () => {
    try {
      setData(await loader.current())
      setError('')
    } catch (failure) {
      setError(message(failure))
    }
  }, [])

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const tick = async () => {
      await refresh()
      if (active) timer = setTimeout(tick, everyMs)
    }
    void tick()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [refresh, everyMs])

  return { data, error, refresh }
}

/** Run a user action once at a time and keep its result or error for display. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ error: boolean; text: string } | null>(null)
  async function run(action: () => Promise<string | void>) {
    setBusy(true)
    setNotice(null)
    try {
      const text = await action()
      if (text) setNotice({ error: false, text })
    } catch (failure) {
      setNotice({ error: true, text: message(failure) })
    } finally {
      setBusy(false)
    }
  }
  const view = notice && <p role={notice.error ? 'alert' : 'status'}>{notice.text}</p>
  return { busy, run, view }
}

export function Page({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <>
      <header>
        <h1>{title}</h1>
        <p>{intro}</p>
      </header>
      {children}
    </>
  )
}

export function Card({ title, value, note }: { title: string; value: string; note?: string }) {
  return (
    <article className="card">
      <h2>{title}</h2>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </article>
  )
}

export function Table({ head, rows, empty }: { head: string[]; rows: ReactNode[][]; empty: string }) {
  if (rows.length === 0) return <p className="empty">{empty}</p>
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {head.map((name) => (
              <th key={name}>{name}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((cells, row) => (
            <tr key={row}>
              {cells.map((cell, column) => (
                <td key={column}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Badge({ children, tone }: { children: ReactNode; tone?: 'good' | 'warn' | 'bad' }) {
  return <span className={`badge ${tone ?? ''}`}>{children}</span>
}

export const when = (value: string) => new Date(value).toLocaleString()
export const size = (bytes: number) =>
  bytes >= 1e9 ? `${(bytes / 1e9).toFixed(2)} GB` : `${(bytes / 1e6).toFixed(1)} MB`
