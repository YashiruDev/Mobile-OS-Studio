# Architecture

```
React renderer (sandboxed)
   | window.studio: fixed methods (preload, contextBridge)
Electron main  -- validates the IPC sender
   | HTTP on 127.0.0.1, random port, per-launch bearer token
FastAPI backend
   | sqlite3
SQLite (in the app's user data folder)
```

| Path | Contents |
|---|---|
| `src/main` | Window, IPC handlers, backend process, `app://` protocol |
| `src/preload` | The only bridge to the renderer |
| `src/renderer` | React dashboard |
| `src/shared` | IPC contract |
| `backend/app` | API, settings, database and migrations |
| `backend/app/devices` | Detection, identification, command allowlist |
| `backend/tests`, `tests` | Python and TypeScript tests |

## Security decisions

- The renderer has no Node access and never receives the backend token or port.
- Production pages load from `app://bundle` with a restrictive CSP.
- Navigation, new windows, webviews and permission requests are denied.
- The backend checks the token and `Host` header, and serves no API docs.
- The backend exits when the desktop app closes its stdin.
- Database migrations are append-only. A newer schema is refused.
