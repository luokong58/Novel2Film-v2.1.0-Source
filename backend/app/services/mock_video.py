"""Actual local placeholder clips with a visible MOCK badge, not AI video."""
from pathlib import Path
from tempfile import TemporaryDirectory
from app.services.media_codec import MIME_EXT, local_command, inspect

LETTERS = {
    "M": ("10001","11011","10101","10101","10001","10001","10001"),
    "O": ("01110","10001","10001","10001","10001","10001","01110"),
    "C": ("01111","10000","10000","10000","10000","10000","01111"),
    "K": ("10001","10010","10100","11000","10100","10010","10001"),
}


def badge(path):
    width, height = 118, 42
    pixels = bytearray([24, 25, 29] * (width * height))
    for i, letter in enumerate("MOCK"):
        for y, row in enumerate(LETTERS[letter]):
            for x, bit in enumerate(row):
                if bit == "1":
                    for dy in range(4):
                        for dx in range(4):
                            pos = ((7 + y*4+dy)*width + 10 + i*25 + x*4+dx)*3
                            pixels[pos:pos+3] = bytes([255, 193, 120])
    path.write_bytes(f"P6\n{width} {height}\n255\n".encode()+pixels)


def render(seconds, reference=None):
    with TemporaryDirectory(prefix="n2f-mock-") as folder:
        directory = Path(folder)
        output = directory/"mock.mp4"
        mark = directory/"badge.ppm"
        badge(mark)
        if reference:
            mime, data = reference
            image = directory/("reference"+MIME_EXT[mime])
            image.write_bytes(data)
            source = ["-protocol_whitelist","file,pipe","-f","image2","-loop","1","-framerate","24","-i",str(image)]
        else:
            source = ["-f","lavfi","-i","testsrc2=size=960x540:rate=24"]
        local_command(["ffmpeg","-nostdin","-v","error","-y","-threads","1",*source,
                       "-i",str(mark),"-filter_complex_threads","1",
                       "-filter_complex","[0:v]scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:(ow-iw)/2:(oh-ih)/2,setsar=1[base];[base][1:v]overlay=16:16:repeatlast=1[v]",
                       "-map","[v]","-t",str(seconds),"-r","24","-c:v","libx264",
                       "-pix_fmt","yuv420p","-threads","1","-preset","fast","-movflags","+faststart",str(output)], timeout=60)
        data=output.read_bytes()
    return data, inspect(data,"clip")
