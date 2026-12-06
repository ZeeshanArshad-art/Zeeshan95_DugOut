"""Run the local app, opening the team builder once the server is ready."""

import os
import socket
import threading
import time
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORT = 8000


def open_browser() -> None:
    for _ in range(100):
        time.sleep(0.1)
        try:
            with socket.create_connection((HOST, PORT), timeout=0.25):
                pass
        except OSError:
            continue
        webbrowser.open(f"http://{HOST}:{PORT}/builder")
        return


if __name__ == "__main__":
    if not os.environ.get("DUGOUT_NO_BROWSER"):
        threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("dugout.api:app", host=HOST, port=PORT)
