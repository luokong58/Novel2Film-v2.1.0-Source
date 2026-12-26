"""Install only the verified release tools and upstream notices into a fresh build."""
from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
from sys import argv
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip"
DIGEST = "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd"
ROOT = Path(__file__).resolve().parents[1]


def install(archive, destination):
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        partial = archive.with_suffix(".part")
        with urlopen(URL, timeout=60) as source, partial.open("wb") as out:
            copyfileobj(source, out)
        with partial.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != DIGEST:
                raise RuntimeError("FFmpeg download checksum mismatch")
        partial.replace(archive)
    with archive.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise RuntimeError("FFmpeg checksum mismatch")
    files = {
        "bin/ffmpeg.exe": "runtime/ffmpeg/ffmpeg.exe",
        "bin/ffprobe.exe": "runtime/ffmpeg/ffprobe.exe",
        "LICENSE": "LICENSES/FFmpeg/GPLv3.txt",
        "README.txt": "LICENSES/FFmpeg/README.txt",
    }
    with ZipFile(archive) as package:
        for src, name in files.items():
            target = destination / name
            target.parent.mkdir(exist_ok=True, parents=True)
            with package.open("ffmpeg-9.1-essentials_build/" + src) as data, target.open("wb") as dst:
                copyfileobj(data, dst)


if __name__ == "__main__":
    archive = Path(argv[1]) if len(argv) > 1 else ROOT / "build" / URL.split("/")[-1]
    install(archive, ROOT / "dist" / "Novel2Film")
