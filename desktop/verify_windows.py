"""Run the packaged app twice with temporary data and a private test-only CDP endpoint."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, build_opener
from urllib.parse import urlsplit

import psutil

ROOT = Path(__file__).resolve().parents[1]
HTTP = build_opener(ProxyHandler({}))


def wait_for_window(process, endpoint):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Early exit {process.returncode}")
        try:
            with HTTP.open(endpoint + "/json/list", timeout=1) as response:
                for tab in json.load(response):
                    url = urlsplit(tab["url"])
                    if url.hostname == "127.0.0.1" and url.port and "Novel2Film" in tab["title"]:
                        return url.port
        except OSError:
            pass
        time.sleep(0.2)
    raise TimeoutError("WebView2 startup")


def launch(exe, folder, mode):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    endpoint = f"http://127.0.0.1:{port}"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ("N2F_", "PYTHON", "NODE_", "NOVEL2FILM_", "WEBVIEW2_", "VIRTUAL_ENV")
    )}
    env.update(
        LOCALAPPDATA=str(folder), PATH=os.environ["SystemRoot"] + r"\System32",
        N2F_ALLOW_CLOUD="0", N2F_ALLOW_VIDEO_CLOUD="0", LOCAL_MODEL="",
        WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=f"--remote-debugging-port={port} --remote-debugging-address=127.0.0.1",
    )
    for tool in ("python.exe", "node.exe", "ffmpeg.exe", "ffprobe.exe"):
        assert not shutil.which(tool, path=env["PATH"]), tool
    process = subprocess.Popen([exe], cwd=exe.parent, env=env)
    try:
        api_port = wait_for_window(process, endpoint)
        print("Loopback", api_port, "PID", process.pid, flush=True)
        proc = psutil.Process(process.pid)
        listeners = [c.laddr for c in proc.net_connections(kind="tcp") if c.status == "LISTEN"]
        assert listeners == [("127.0.0.1", api_port)], listeners
        loaded = {Path(m.path).name.lower(): Path(m.path) for m in proc.memory_maps()}
        for name in ("python312.dll", "sqlite3.dll", "webview2loader.dll"):
            assert loaded[name].is_relative_to(exe.parent / "runtime"), loaded[name]
        subprocess.run([
            sys.executable, "-u", ROOT / "frontend/tests/windows_e2e.py",
            endpoint, mode, folder / "导出", exe.parent / "runtime/ffmpeg/ffmpeg.exe",
        ], check=True, timeout=180)
        if mode == "new":
            print("Simulating an unexpected exit in the disposable profile", flush=True)
            process.kill()
            process.wait(10)
        else:
            print("Close the test window to verify graceful exit.", flush=True)
            assert process.wait(600) == 0
            log = (folder / "Novel2Film/logs/desktop.log").read_text("utf-8")
            assert "Service stopped" in log
            assert "小林在站台" not in log and "API_KEY" not in log
        with socket.socket() as probe:
            probe.settimeout(1)
            assert probe.connect_ex(("127.0.0.1", api_port)) != 0
        print("Listener released", api_port, flush=True)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("exe", type=Path, nargs="?", default=ROOT / "dist/Novel2Film/Novel2Film.exe")
    args = parser.parse_args()
    if not args.exe.is_file() or args.exe.name != "Novel2Film.exe":
        parser.error("Choose the packaged Novel2Film.exe")
    with TemporaryDirectory(prefix="Novel2Film 中文 验收 ", ignore_cleanup_errors=True) as directory:
        for mode in ("new", "restart"):
            launch(args.exe.resolve(), Path(directory), mode)
        print("Windows desktop regression passed.")
