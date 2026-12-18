import os
import socket
import threading
import time
import uvicorn
import webview

from mock_api.app import app, set_shutdown_callback


class DesktopApi:
    def __init__(self) -> None:
        self.window = None

    def close_app(self) -> None:
        if self.window is not None:
            self.window.destroy()


def find_free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def main() -> None:
    host = "127.0.0.1"
    port = find_free_port(host)
    url = f"http://{host}:{port}/"

    config = uvicorn.Config(app=app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config=config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    # Wait briefly with a timeout so startup never deadlocks forever
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)

    api = DesktopApi()
    window = webview.create_window(
        title="CoreBank Desktop",
        url=url,
        width=1100,
        height=750,
        js_api=api,
    )
    api.window = window

    def shutdown_from_api() -> None:
        server.should_exit = True
        try:
            window.destroy()
        except Exception:
            os._exit(0)

    set_shutdown_callback(shutdown_from_api)

    webview.start()

    server.should_exit = True
    server_thread.join(timeout=3)


if __name__ == "__main__":
    main()