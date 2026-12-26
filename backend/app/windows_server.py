"""Keep the loopback socket reserved from port allocation to Uvicorn shutdown."""
import json
import socket
import threading
import time
from urllib.request import ProxyHandler, build_opener

import uvicorn

from app.desktop import DIST, create_desktop


class LocalServer:
    def __init__(self, database, dist=None):
        application = create_desktop(database, dist or DIST)
        config = uvicorn.Config(
            application, host="127.0.0.1", port=0, log_config=None, access_log=False,
            proxy_headers=False, ws="none", http="h11", loop="asyncio",
            timeout_graceful_shutdown=15,
        )
        self.server = uvicorn.Server(config)
        self.http = build_opener(ProxyHandler({}))
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [self.socket]}, name="Novel2Film-API",
        )

    def healthy(self):
        try:
            with self.http.open(self.url + "/api/health", timeout=1) as response:
                data = json.load(response)
                return (response.status == 200 and data.get("service") == "novel2film"
                        and data.get("status") == data.get("database") == "ok")
        except (OSError, ValueError):
            return False

    def __enter__(self):
        try:
            self.socket.bind(("127.0.0.1", 0))
            self.url = f"http://127.0.0.1:{self.socket.getsockname()[1]}"
            self.thread.start()
            limit = time.monotonic() + 20
            while self.thread.is_alive() and time.monotonic() < limit:
                if self.server.started and self.healthy():
                    return self
                time.sleep(0.1)
            raise TimeoutError("Local service did not become ready")
        except BaseException:
            self.stop()
            raise

    def stop(self):
        self.server.should_exit = True
        if self.thread.is_alive():
            self.thread.join()
        self.socket.close()

    def __exit__(self, *exc):
        self.stop()
