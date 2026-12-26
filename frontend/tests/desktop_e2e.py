"""Actual single-port production launch, UI video/film workflow and restart."""
from projects_e2e import *
from video_e2e import exercise

if __name__=="__main__":
    with TemporaryDirectory() as folder:
        db=Path(folder)/"desktop.sqlite3"
        port=free_port()
        site=f"http://{HOST}:{port}"
        command=[PYTHON,"-m","app.launcher","--no-browser","--port",str(port),"--db",str(db)]
        env=dict(N2F_ALLOW_CLOUD="0",N2F_ALLOW_VIDEO_CLOUD="0",LOCAL_MODEL="")
        with server(BACKEND,command,site+"/api/health",**env),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            page=browser.new_page()
            page.set_default_timeout(10000)
            exercise(page,site,folder)
            browser.close()
        with server(BACKEND,command,site+"/api/health",**env),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            page=browser.new_page()
            page.goto(site)
            expect(page.get_by_text("后端已连接",exact=True)).to_be_visible()
            projects=page.request.get(site+"/api/projects").json()
            assert len(projects)==1
            p=projects[0]["id"]
            media=page.request.get(site+f"/api/projects/{p}/media",headers={"X-Project-ID":p}).json()
            film=next(a for a in media if a["kind"]=="film")
            raw=page.request.get(site+f"/api/projects/{p}/media/{film['id']}/content",headers={"X-Project-ID":p}).body()
            import hashlib
            assert hashlib.sha256(raw).hexdigest()==film["sha256"]
            assert page.request.get(site+"/api/nonexistent").status==404
            page.goto(site+"/projects/"+p)
            expect(page.get_by_text("视频制作",exact=True)).to_be_visible()
            browser.close()
        print("Desktop E2E: single-port launcher, real production UI, restart and film SHA-256 passed")
