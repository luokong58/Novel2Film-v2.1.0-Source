"""Constrained local FFmpeg processing. No user paths, URLs or shell commands."""
import json
import math
import shutil
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from app.services.chapters import ChapterError

IMAGE_LIMIT = 8 * 1024 * 1024
VIDEO_LIMIT = 64 * 1024 * 1024
PROJECT_LIMIT = 512 * 1024 * 1024
IMAGE_KINDS = ("character", "scene", "keyframe")
VIDEO_KINDS = ("clip", "film")
MIME_EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
            "video/mp4": ".mp4", "video/webm": ".webm"}
DEMUX = {"image/png": "png_pipe", "image/jpeg": "jpeg_pipe", "image/webp": "webp_pipe",
         "video/mp4": "mov", "video/webm": "matroska"}


def executable(name):
    if getattr(sys, "frozen", False):
        path = Path(sys._MEIPASS) / "ffmpeg" / (name + ".exe")
        return str(path) if path.is_file() else None
    return shutil.which(name)


NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_process_lock = threading.Lock()
_active_tools = set()
_exiting = False


def stop_media_processes():
    """Called once, when the desktop process is exiting."""
    global _exiting
    with _process_lock:
        _exiting = True
        for process in _active_tools:
            if process.poll() is None:
                process.terminate()


@lru_cache(maxsize=1)
def media_version():
    ffmpeg, probe = executable("ffmpeg"), executable("ffprobe")
    if not ffmpeg or not probe:
        return None

    def run(*args):
        return subprocess.check_output(
            args, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8,
            creationflags=NO_WINDOW,
        ).decode("utf-8", "replace")

    try:
        version = run(ffmpeg, "-version").split()[2]
        if run(probe, "-version").split()[2] != version:
            return None
        with TemporaryDirectory(prefix="n2f-check-") as folder:
            sample = str(Path(folder) / "check.mp4")
            run(ffmpeg, "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=s=64x64",
                "-f", "lavfi", "-i", "anullsrc", "-t", "0.16", "-c:v", "libx264",
                "-threads", "1", "-c:a", "aac", sample)
            codecs = run(probe, "-v", "error", "-show_entries", "stream=codec_name",
                         "-of", "csv=p=0", sample).splitlines()
            if {"h264", "aac"}.issubset(codecs):
                return version
    except (OSError, subprocess.SubprocessError, IndexError):
        return None
    return None


def tools_ready():
    if getattr(sys, "frozen", False):
        return bool(media_version() and executable("ffmpeg") and executable("ffprobe"))
    return bool(executable("ffmpeg") and executable("ffprobe"))


def require_tools():
    if not tools_ready():
        raise ChapterError(503, "MEDIA_TOOLS", "请检查 FFmpeg 和 ffprobe，桌面版请重新解压完整程序包。")


def sniff(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and len(data) > 16:
        return "video/mp4"
    if data.startswith(bytes.fromhex("1a45dfa3")):
        return "video/webm"
    raise ChapterError(422, "MEDIA_FORMAT", "仅支持有效 PNG、JPEG、WebP、MP4、WebM 媒体")


def input_args(path, mime):
    args = ["-protocol_whitelist", "file,pipe", "-f", DEMUX[mime]]
    if mime == "video/mp4":
        args += ["-enable_drefs", "0", "-use_absolute_path", "0"]
    return args + ["-i", str(path)]


def local_command(args, timeout=45, capture=False, *, cwd=None):
    # Executable names are resolved locally, never from a request.
    require_tools()
    try:
        with _process_lock:
            if _exiting:
                raise ChapterError(503, "MEDIA_STOPPED", "桌面程序正在关闭，媒体处理已停止")
            process = subprocess.Popen(
                [executable(args[0]), *args[1:]], creationflags=NO_WINDOW, cwd=cwd,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, shell=False,
            )
            _active_tools.add(process)
        try:
            with process:
                try:
                    output, _ = process.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                    raise
                if process.returncode:
                    raise subprocess.CalledProcessError(process.returncode, process.args)
                return output
        finally:
            with _process_lock:
                _active_tools.discard(process)
    except (subprocess.SubprocessError, OSError):
        raise ChapterError(422, "MEDIA_PROCESS", "媒体无法解析、解码或处理超时，请检查文件和 FFmpeg 支持") from None


def inspect(data, kind):
    mime = sniff(data)
    image = kind in IMAGE_KINDS
    if kind not in IMAGE_KINDS + VIDEO_KINDS or image != mime.startswith("image/"):
        raise ChapterError(422, "MEDIA_KIND", "素材分类与文件类型不一致")
    if len(data) > (IMAGE_LIMIT if image else VIDEO_LIMIT):
        raise ChapterError(413, "MEDIA_SIZE", "图片限 8 MiB，视频限 64 MiB")
    with TemporaryDirectory(prefix="n2f-probe-") as folder:
        path = Path(folder) / ("media" + MIME_EXT[mime])
        path.write_bytes(data)
        raw = local_command(["ffprobe", "-v", "error", *input_args(path, mime),
                             "-show_entries", "stream=codec_type,codec_name,width,height:format=duration,format_name",
                             "-of", "json"], timeout=12, capture=True)
        try:
            meta = json.loads(raw)
            tracks = meta["streams"]
            videos = [v for v in tracks if v["codec_type"] == "video"]
            if len(videos) != 1:
                raise ValueError
            video = videos[0]
            w, h = int(video["width"]), int(video["height"])
            if not (1 <= w <= 4096 and 1 <= h <= 4096 and w*h <= 9_000_000):
                raise ValueError
            if image:
                seconds = None
            else:
                seconds = float(meta["format"]["duration"])
                if not math.isfinite(seconds) or not 0 < seconds <= (180 if kind == "film" else 60):
                    raise ValueError
                if mime == "video/webm" and video["codec_name"] not in ("vp8", "vp9", "av1"):
                    raise ValueError
                if mime == "video/mp4" and video["codec_name"] not in ("h264", "hevc", "av1", "mpeg4"):
                    raise ValueError
            audio = any(t["codec_type"] == "audio" for t in tracks)
            if image and audio:
                raise ValueError
        except (KeyError, ValueError, TypeError, IndexError, OverflowError):
            raise ChapterError(422, "MEDIA_METADATA", "无效媒体轨道、尺寸、编码或时长（单片段最多 60 秒）") from None
        # Full video/audio decode within a bounded subprocess. No URL playlists,
        # attachments, subtitles or data streams are used. Inspect isn't a sandbox.
        local_command(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1",
                       *input_args(path, mime), "-map", "0:v:0", "-map", "0:a:0?",
                       "-threads", "1", "-f", "null", "-"], timeout=45)
    return dict(mime=mime, width=w, height=h, seconds=seconds, has_audio=audio)
