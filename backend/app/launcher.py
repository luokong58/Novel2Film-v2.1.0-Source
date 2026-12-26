"""Launch the installed local application without Vite or remote deployment."""
import argparse
import json
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
import uvicorn
from app.desktop import create_desktop, DIST


def open_when_ready(url,server):
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(100):
        if not server.started:
            time.sleep(.15)
            continue
        try:
            with http.open(url+"/api/health",timeout=1) as res:
                if res.status==200 and json.load(res).get("status")=="ok":
                    webbrowser.open(url)
                    return
        except Exception:
            pass
        time.sleep(.15)


def main():
    parser=argparse.ArgumentParser(description="Novel2Film 本地运行")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--db",type=Path,help="可选：指定已存在的父目录中的 SQLite 文件")
    args=parser.parse_args()
    if not 1024<=args.port<=65535:
        parser.error("端口须为 1024–65535")
    if args.db and (not args.db.parent.is_dir() or args.db.suffix.lower() not in (".db",".sqlite",".sqlite3")):
        parser.error("数据库路径须位于已存在的目录中，使用 .db/.sqlite/.sqlite3 扩展名")
    try:
        application=create_desktop(args.db)
    except RuntimeError as e:
        parser.error(str(e))
    url=f"http://127.0.0.1:{args.port}"
    print(f"Novel2Film: {url}  (Ctrl+C 停止)",flush=True)
    server=uvicorn.Server(uvicorn.Config(application,host="127.0.0.1",port=args.port,access_log=False))
    if not args.no_browser:
        threading.Thread(target=open_when_ready,args=(url,server),daemon=True).start()
    server.run()


if __name__=="__main__":
    main()
