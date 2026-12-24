"""Entry point: bind a loopback port, report it to the parent, then serve.

The parent (Electron main) holds our stdin open. When it closes, we shut down,
so no orphan backend survives a crashed or killed desktop app.
"""

import json
import socket
import sys
import threading

import uvicorn

from .config import load_settings
from .main import create_app


def _exit_when_parent_closes(server: uvicorn.Server) -> None:
    try:
        while sys.stdin.buffer.read(1024):
            pass
    finally:
        server.should_exit = True


def main() -> None:
    app = create_app(load_settings())

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen()

    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    threading.Thread(target=_exit_when_parent_closes, args=(server,), daemon=True).start()

    print(json.dumps({"event": "ready", "port": sock.getsockname()[1]}), flush=True)
    server.run(sockets=[sock])


if __name__ == "__main__":
    main()
