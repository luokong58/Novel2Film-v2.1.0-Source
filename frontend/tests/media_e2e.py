"""Real browser test of the project media library."""
from projects_e2e import *
from pathlib import Path

def exercise(page, site):
    p=page.request.post(site+"/api/projects",data={"name":"素材项目"}).json()["id"]
    page.goto(site+"/projects/"+p)
    page.get_by_role("button",name="媒体素材库",exact=True).click()
    dialog=page.get_by_role("dialog",name="媒体素材库")
    expect(dialog).to_be_visible()
    dialog.get_by_label("选择媒体文件").set_input_files(FRONTEND.parent/"examples/Mock.png")
    dialog.get_by_label("素材名称").fill("角色参考")
    dialog.get_by_role("button",name="保存素材").click()
    expect(dialog.get_by_alt_text("角色参考")).to_be_visible(timeout=15000)
    with page.expect_download() as download:
        dialog.get_by_role("button",name="下载素材").click()
    assert download.value.path().read_bytes()==(FRONTEND.parent/"examples/Mock.png").read_bytes()
    dialog.get_by_role("button",name="关闭素材库").click()
    page.reload()
    page.get_by_role("button",name="媒体素材库",exact=True).click()
    dialog.get_by_role("button",name="角色参考",exact=False).click()
    expect(dialog.get_by_alt_text("角色参考")).to_be_visible()
    dialog.get_by_label("筛选素材").select_option("clip")
    expect(dialog.get_by_text("没有匹配素材")).to_be_visible()
    dialog.get_by_role("button",name="关闭素材库").click()
    page.get_by_role("button",name="删除项目",exact=True).click()
    expect(page.get_by_text("1 个媒体素材",exact=False)).to_be_visible()
    page.get_by_role("button",name="确认删除",exact=True).click()
    expect(page.get_by_text("还没有项目",exact=True)).to_be_visible()
    print("Media E2E: upload, preview, byte-exact download, filter, refresh, confirmed cascade passed")

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        port,web=free_port(),free_port()
        api,site=f"http://{HOST}:{port}",f"http://{HOST}:{web}"
        with (
          server(BACKEND,[PYTHON,"-m","uvicorn","app.main:app","--host",HOST,"--port",str(port)],api+"/api/health",NOVEL2FILM_DB_PATH=str(Path(folder)/"db.sqlite3"),N2F_ALLOW_CLOUD="0",LOCAL_MODEL=""),
          server(FRONTEND,["node","--input-type=module","-e",PREVIEW],site,TEST_PORT=str(web),TEST_API=api),
          sync_playwright() as pw,
        ):
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            page=browser.new_page()
            page.set_default_timeout(10000)
            exercise(page,site)
            browser.close()
