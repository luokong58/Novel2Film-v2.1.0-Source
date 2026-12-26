# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH)
backend = root / "backend"
frontend = root / "frontend" / "dist"
icon = root / "Novel2Film.ico"
if not (frontend / "index.html").is_file():
    raise SystemExit("Run npm.cmd run build in frontend first.")

a = Analysis(
    [str(backend / "windows_app.py")],
    pathex=[str(backend)],
    datas=[(str(frontend), "frontend/dist"), (str(icon), ".")],
    hiddenimports=[
        "webview.platforms.winforms", "webview.platforms.edgechromium",
        "uvicorn.loops.asyncio", "uvicorn.protocols.http.h11_impl",
        "uvicorn.lifespan.on", "sqlalchemy.dialects.sqlite.pysqlite",
        "app.services.pdf_worker", "clr", "pythonnet", "clr_loader",
    ],
    excludes=["tkinter", "pytest", "playwright", "PIL", "IPython", "webview.platforms.cef",
              "webview.platforms.qt", "webview.platforms.gtk", "webview.platforms.cocoa"],
)
# EdgeChrome enumerates all three loader directories, even on x64.
def windows_files(entries):
    skip = ("pywebview-android.jar", "WebBrowserInterop.x86.dll")
    return [item for item in entries if not any(name in item[0] for name in skip)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="Novel2Film",
    console=False, icon=str(icon), upx=False, contents_directory="runtime",
    version=str(root / "desktop" / "version.txt"),
)
coll = COLLECT(exe, windows_files(a.binaries), windows_files(a.datas), upx=False, name="Novel2Film")
