"""Real browser test for local and manual video tasks."""
from projects_e2e import *

def exercise(page,site,folder):
    p=page.request.post(site+"/api/projects",data={"name":"视频制作"}).json()["id"]
    n=page.request.post(site+f"/api/projects/{p}/novel",headers={"X-Project-ID":p},data={
        "title":"潮声","content":"第一章 港口\n林舟走进灯塔。\n第二章 码头\n林舟看见船只。"}).json()
    page.goto(site+"/projects/"+p)
    page.locator(".openstudio").click()
    page.get_by_role("button",name="运行全部",exact=True).click()
    page.get_by_role("button",name="进入影视制作",exact=True).click(timeout=15000)
    d=page.get_by_role("dialog",name="影视制作")
    expect(d.get_by_label("制作渠道")).to_be_visible()
    expect(d.get_by_label("制作渠道").locator("option[value=kling]")).to_have_attribute("disabled","")
    expect(d.get_by_label("制作渠道").locator("option[value=seedance]")).to_have_attribute("disabled","")
    d.get_by_label("目标时长（秒）").fill("1")
    d.get_by_role("button",name="创建视频任务").click()
    d.get_by_role("button",name="生成 Mock 片段").click()
    expect(d.locator("video")).to_be_visible(timeout=25000)
    with page.expect_download() as dl:
        d.get_by_role("button",name="下载素材").click()
    clip=Path(folder)/"mock.mp4"
    dl.value.save_as(clip)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(clip),"-f","null","-"],check=True)
    d.get_by_label("关联镜头").select_option("1")
    d.get_by_label("制作渠道").select_option("manual-kling")
    d.get_by_label("目标时长（秒）").fill("1")
    d.get_by_role("button",name="创建视频任务").click()
    d.get_by_role("button",name="开始手工制作").click()
    expect(d.get_by_label("关联视频片段")).to_be_visible()
    # Generate a non-Mock test fixture and import as a user file.
    manual=Path(folder)/"manual.mp4"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=96x64:r=24","-t","1",
                    "-c:v","libx264","-threads","1","-pix_fmt","yuv420p",str(manual)],check=True)
    d.get_by_role("button",name="打开素材库").click()
    library=page.get_by_role("dialog",name="媒体素材库")
    library.get_by_label("素材类别").select_option("clip")
    library.get_by_label("选择媒体文件").set_input_files(manual)
    library.get_by_role("button",name="保存素材").click()
    expect(library.locator("video")).to_be_visible(timeout=15000)
    library.get_by_role("button",name="关闭素材库").click()
    select=d.get_by_label("关联视频片段")
    expect(select.locator("option")).to_have_count(2)
    select.select_option(index=1)
    d.get_by_role("button",name="确认关联片段").click()
    expect(d.locator("video")).to_be_visible(timeout=15000)
    expect(d.get_by_text("镜头 2 · 已完成",exact=True)).to_be_visible()
    film=d.get_by_role("region",name="成片合成")
    choose=film.get_by_label("选择完成片段")
    expect(choose.locator("option")).to_have_count(3)
    choose.select_option(index=1); film.get_by_role("button",name="加入成片").click()
    choose.select_option(index=1); film.get_by_role("button",name="加入成片").click()
    film.get_by_role("button",name="上移片段 2").click()
    film.get_by_role("button",name="合成 MP4").click()
    expect(film.get_by_text("已保存成片：",exact=False)).to_be_visible(timeout=60000)
    with page.expect_download() as dl:
        film.get_by_role("button",name="下载素材").click()
    dst=Path(folder)/"film.mp4";dl.value.save_as(dst)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(dst),"-f","null","-"],check=True)
    d.get_by_role("button",name="关闭影视制作").click()
    page.get_by_role("button",name="关闭工作台").click()
    page.reload()
    page.locator(".openstudio").click()
    page.get_by_role("button",name="影视分镜 完成").click()
    page.get_by_role("button",name="进入影视制作").click()
    expect(d.get_by_text("视频任务 · 2")).to_be_visible()
    d.get_by_role("button",name="打开素材库").click()
    library=page.get_by_role("dialog",name="媒体素材库")
    library.get_by_label("筛选素材").select_option("film")
    library.get_by_role("button",name="潮声 · 成片",exact=False).click()
    expect(library.locator("video")).to_be_visible()
    library.get_by_text("项目全部视频任务（含历史原文版本）",exact=True).click()
    expect(library.get_by_text("潮声 · V1 · 镜头 1",exact=True)).to_be_visible()
    expect(library.get_by_text("潮声 · V1 · 镜头 2",exact=True)).to_be_visible()
    print("Assembly E2E: ordered clips, MP4 download/decode, film stored after refresh")
    print("Video E2E: local mock MP4 decoded, manual prompt task + imported clip, persistence passed")

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        port,web=free_port(),free_port()
        api,site=f"http://{HOST}:{port}",f"http://{HOST}:{web}"
        with (
          server(BACKEND,[PYTHON,"-m","uvicorn","app.main:app","--host",HOST,"--port",str(port)],api+"/api/health",NOVEL2FILM_DB_PATH=str(Path(folder)/"db.sqlite3"),N2F_ALLOW_CLOUD="0",N2F_ALLOW_VIDEO_CLOUD="0",LOCAL_MODEL=""),
          server(FRONTEND,["node","--input-type=module","-e",PREVIEW],site,TEST_PORT=str(web),TEST_API=api),
          sync_playwright() as pw,
        ):
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            page=browser.new_page()
            page.set_default_timeout(10000)
            exercise(page,site,folder)
            browser.close()
