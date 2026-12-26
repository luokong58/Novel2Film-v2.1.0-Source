"""Windowed entry point. Spawned PDF workers exit before any UI or database work."""
import ctypes
import logging
import multiprocessing
import os
import sqlite3
import sys
import threading
from pathlib import Path


def alert(message, flags=0x40):
    return ctypes.windll.user32.MessageBoxW(None, message, "Novel2Film", flags | 0x10000)


def webview_version():
    import webview

    loader = Path(webview.__file__).parent / "lib/runtimes/win-x64/native/WebView2Loader.dll"
    if not loader.is_file():
        raise RuntimeError("WebView2Loader.dll 缺失，请重新解压完整的 Novel2Film 压缩包。")
    query = ctypes.WinDLL(str(loader)).GetAvailableCoreWebView2BrowserVersionString
    query.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_wchar_p)]
    version = ctypes.c_wchar_p()
    try:
        if query(None, ctypes.byref(version)) or not version.value:
            raise RuntimeError(
                "未检测到 Microsoft Edge WebView2 Runtime。\n"
                "请从 https://developer.microsoft.com/microsoft-edge/webview2/ "
                "安装 Evergreen Runtime（x64），然后重新打开 Novel2Film。"
            )
        return version.value
    finally:
        if version:
            ctypes.windll.ole32.CoTaskMemFree(version)


def instance_lock(root):
    import hashlib

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    mutex = kernel.CreateMutexW
    mutex.restype = ctypes.c_void_p
    mutex.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    key = hashlib.sha256(str(root.resolve()).casefold().encode()).hexdigest()
    handle = mutex(None, False, "Local\\Novel2Film-" + key)
    if not handle:
        raise OSError("mutex")
    # Windows releases the handle on exit, including an unexpected process exit.
    return ctypes.get_last_error() != 183


def open_window(root, database, service, version, media):
    import webview
    from webview.menu import Menu, MenuAction, MenuSeparator
    from app.windows_data import backup_database

    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["ALLOW_FILE_URLS"] = False
    window = webview.create_window(
        "Novel2Film", service.url, width=1440, height=900,
        min_size=(720, 480), resizable=True, shadow=False, background_color="#f8f4ee",
    )
    closed = threading.Event()
    ready = threading.Event()
    window.events.closed += closed.set

    def repaint():
        # Restore the WebView2 child after WinForms has finished its size change.
        from System import Action

        form = window.native

        def redraw():
            if form.IsDisposed or not form.Visible:
                return
            form.PerformLayout()
            form.webview.Hide()
            form.webview.Show()
            form.Refresh()
            form.webview.Focus()

        if not closed.wait(0.2) and form is not None and form.IsHandleCreated:
            form.BeginInvoke(Action(redraw))

    window.events.restored += repaint
    window.events.maximized += repaint

    def check_page():
        try:
            for _ in range(50):
                if window.evaluate_js("Boolean(document.querySelector('#root .topbar'))"):
                    ready.set()
                    return
                if closed.wait(0.2):
                    return
        except Exception:
            pass

    def guard():
        for _ in range(60):
            if closed.wait(0.5) or ready.is_set():
                return
        alert("工作台启动超时。请检查 WebView2 和 runtime 文件夹，完整解压后重试。", 0x10)
        if not closed.is_set():
            window.destroy()

    def backup():
        try:
            path = backup_database(database, root / "backups")
        except Exception:
            alert("备份失败。请检查磁盘空间和目录权限后重试。", 0x10)
            return
        alert(f"数据库已备份并校验。\n{path}\n\n恢复前请先退出软件，按使用手册保留当前数据库。")

    def status():
        state = "已连接，SQLite 正常" if service.healthy() else "无法连接，请重新启动"
        alert(f"本地服务　{state}\n{service.url}\nWebView2　{version}\n媒体工具　{media or '不可用'}")

    def about():
        alert("Novel2Film  2.1.0  ·  Windows x64\n小说影视化创作工作台\n"
              "默认使用本地 Mock。软件升级前请先备份数据库。\n\n第三方组件说明见 LICENSES 文件夹。")

    menu = [
        Menu("应用", [
            MenuAction("打开数据目录", lambda: os.startfile(root)),
            MenuAction("备份数据库", backup),
            MenuAction("打开日志目录", lambda: os.startfile(root / "logs")),
            MenuSeparator(),
            MenuAction("安全退出", window.destroy),
        ]),
        Menu("帮助", [MenuAction("服务状态", status), MenuAction("关于 Novel2Film", about)]),
    ]
    window.events.loaded += check_page
    threading.Thread(target=guard, daemon=True).start()
    try:
        icon = Path(sys._MEIPASS) / "Novel2Film.ico" if getattr(sys, "frozen", False) else None
        webview.start(gui="edgechromium", menu=menu, private_mode=False, icon=str(icon) if icon else None,
                      storage_path=str(root / "config" / "WebView2"))
    finally:
        closed.set()


def main():
    logging.basicConfig(handlers=[logging.NullHandler()], force=True)
    try:
        version = webview_version()
    except RuntimeError as exc:
        alert(str(exc), 0x10)
        return 1

    from app.windows_data import DatabaseError, initialize, prepare_database
    from app.windows_server import LocalServer
    from app.services.media_codec import media_version, stop_media_processes

    root = Path(os.environ["LOCALAPPDATA"]) / "Novel2Film"
    if not instance_lock(root):
        alert("Novel2Film 已在运行。请切换到已打开的窗口，或等待上次退出完成。")
        return 0
    log = initialize(root)
    log.info("Starting Novel2Film 2.1.0")
    try:
        source = None
        if len(sys.argv) > 1:
            source = Path(sys.argv[1]).resolve()
            if not source.is_file() or source.suffix.lower() not in (".db", ".sqlite", ".sqlite3"):
                raise DatabaseError("请拖入 .sqlite3、.sqlite 或 .db 格式的 Novel2Film 数据库副本。")
            if alert(f"是否先备份以下旧库，再导入新目录？\n{source}\n\n请先关闭旧版。已有桌面数据库时会停止导入。", 0x24) != 6:
                return 0
        database = prepare_database(root, source)
        media = media_version()
        if not media:
            log.warning("Media tools unavailable")
            alert("FFmpeg 或 ffprobe 缺失，或 H.264 / AAC 自检失败。\n"
                  "请重新解压完整安装包，检查 runtime\\ffmpeg。仍可使用小说与工作台。", 0x30)
        dist = Path(sys._MEIPASS) / "frontend/dist" if getattr(sys, "frozen", False) else None
        with LocalServer(database, dist) as service:
            log.info("Service ready %s", service.url)
            try:
                open_window(root, database, service, version, media)
            finally:
                stop_media_processes()
        log.info("Service stopped")
        return 0
    except DatabaseError as exc:
        log.error("Startup failed (%s)", type(exc).__name__)
        alert(str(exc), 0x10)
        return 1
    except sqlite3.Error as exc:
        log.error("SQLite check failed (%s)", type(exc).__name__)
        alert("无法读取或备份数据库。请先关闭使用该文件的程序，检查磁盘空间和写入权限。"
              "如文件已损坏，请保留原库并按使用手册恢复备份。", 0x10)
        return 1
    except Exception as exc:
        import traceback
        frames = traceback.extract_tb(exc.__traceback__)
        trace = " > ".join(f"{Path(frame.filename).name}:{frame.lineno}" for frame in frames)
        log.error("Startup failed (%s) %s", type(exc).__name__, trace)
        raise


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        sys.exit(main())
    except Exception:
        alert("Novel2Film 启动失败。请检查数据目录写入权限、WebView2 和安装包完整性。请参阅故障排查.md。", 0x10)
        sys.exit(1)
