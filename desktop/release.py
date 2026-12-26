"""Finish the onedir build with documentation, dependency notices and a verified ZIP."""
import json
import shutil
import sys
from hashlib import file_digest
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dist" / "Novel2Film"
VERSION = "2.1.0"
NAME = f"Novel2Film-v{VERSION}"
LICENSES = APP / "LICENSES"


def notices():
    shutil.copytree(ROOT / "desktop/licenses", LICENSES, dirs_exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", LICENSES / "Python.txt")
    components = [f"Python {sys.version.split()[0]}", "FFmpeg 9.1 Essentials (Gyan, GPL v3)",
                  "Microsoft.Web.WebView2 SDK 1.0.3856.49"]
    python_packages = (
        "fastapi uvicorn pydantic pydantic-core starlette anyio h11 click colorama "
        "sqlalchemy greenlet python-dotenv pypdf defusedxml pywebview pythonnet "
        "clr-loader cffi pycparser bottle proxy-tools idna annotated-doc annotated-types "
        "typing-inspection typing-extensions packaging setuptools pyinstaller opentelemetry-api"
    )
    for name in python_packages.split():
        package = distribution(name)
        components.append(f"{name} {package.version}")
        for member in package.files or []:
            if ".dist-info/" not in str(member):
                continue
            if not member.name.lower().startswith(("license", "copying", "notice", "authors")):
                continue
            target = LICENSES / "python" / name / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(member.locate(), target)
    for name in ("react", "react-dom", "scheduler", "tailwindcss"):
        module = ROOT / "frontend/node_modules" / name
        version = json.loads((module / "package.json").read_text("utf-8"))["version"]
        components.append(f"{name} {version}")
        shutil.copyfile(module / "LICENSE", LICENSES / f"{name}.txt")
    (LICENSES / "versions.txt").write_text("\n".join(components) + "\n", encoding="utf-8")


def package():
    for file in ("Novel2Film.exe", "runtime/python312.dll", "runtime/sqlite3.dll",
                 "runtime/ffmpeg/ffmpeg.exe", "runtime/ffmpeg/ffprobe.exe",
                 "runtime/frontend/dist/index.html", "runtime/Novel2Film.ico",
                 "runtime/webview/lib/runtimes/win-x64/native/WebView2Loader.dll",
                 "LICENSES/FFmpeg/GPLv3.txt"):
        if not (APP / file).is_file():
            raise FileNotFoundError(file)
    notices()
    for file in ("README.md", "使用手册.md", "故障排查.md"):
        shutil.copyfile(ROOT / "desktop" / file, APP / file)
    docs = APP / "docs"
    docs.mkdir(exist_ok=True)
    for file in ("STUDIO.md", "VIDEO.md", "Windows验收报告.md", "OpenAPI.json"):
        shutil.copyfile(ROOT / "docs" / file, docs / file)
    destination = APP.parent / f"{NAME}-Windows-Desktop.zip"
    temp = destination.with_suffix(".partial")
    try:
        with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=6) as out:
            for path in sorted(APP.rglob("*")):
                if not path.is_file():
                    continue
                relative = path.relative_to(APP)
                if (path.is_symlink() or path.name.lower().startswith(".env")
                        or path.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".log", ".pem", ".key"}
                        or set(relative.parts) & {"node_modules", ".venv", "__pycache__", ".git"}):
                    raise RuntimeError(f"Unexpected build file: {relative}")
                out.write(path, NAME + "/" + relative.as_posix())
        with ZipFile(temp) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("CRC verification failed")
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)
    with destination.open("rb") as stream:
        checksum = file_digest(stream, "sha256").hexdigest()
    destination.with_suffix(".zip.sha256").write_text(f"{checksum}  {destination.name}\n", "ascii")
    print(destination, checksum)


if __name__ == "__main__":
    package()
