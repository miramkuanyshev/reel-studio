#!/usr/bin/env python3
"""Render one motion card from a JSON scene. Pillow + ffmpeg. No browser, no API.

scene.json:
  {"width":1080,"height":1920,"fps":30,"duration":4,
   "background":"bg.png",
   "title":"СТУДИЯ","subtitle":"локальный конвейер",
   "ink":"#14110e","paper":"#f4efe4","accent":"#c4552a",
   "output":"out/title.mp4"}
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def cover(image: Image.Image, width: int, height: int, drift: float) -> Image.Image:
    scale = max(width / image.width, height / image.height) * 1.06
    resized = image.resize((int(image.width * scale), int(image.height * scale)), Image.Resampling.LANCZOS)
    x = (resized.width - width) // 2
    y = (resized.height - height) // 2 + int(drift)
    return resized.crop((x, y, x + width, y + height))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: motion.py scene.json")
        return 64
    scene_path = Path(argv[0]).resolve()
    scene = json.loads(scene_path.read_text())
    width, height = int(scene["width"]), int(scene["height"])
    fps = int(scene["fps"])
    duration = float(scene["duration"])
    frames = int(round(duration * fps))
    base = Image.open(scene_path.parent / scene["background"]).convert("RGB")
    face = ImageFont.truetype(FONT, int(scene.get("title_size", 92)))
    small = ImageFont.truetype(FONT, int(scene.get("sub_size", 40)))
    paper, accent = hex_rgb(scene.get("paper", "#f4efe4")), hex_rgb(scene.get("accent", "#c4552a"))
    out = (scene_path.parent / scene["output"]).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-shortest",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    title = scene.get("title", "")
    subtitle = scene.get("subtitle", "")
    try:
        for i in range(frames):
            t = i / fps
            shown = ease(t / 0.7)
            drift = (i / max(frames - 1, 1) - 0.5) * 80
            plate = cover(base, width, height, drift)
            draw = ImageDraw.Draw(plate)
            bar = int(420 * shown)
            draw.rounded_rectangle((width // 2 - bar // 2, height // 2 - 210, width // 2 + bar // 2, height // 2 - 198), 6, fill=accent)
            if title:
                box = draw.textbbox((0, 0), title, font=face)
                tw = box[2] - box[0]
                alpha_y = int((1 - shown) * 36)
                draw.text(((width - tw) / 2, height // 2 - 80 + alpha_y), title, font=face, fill=paper)
            if subtitle and shown > 0.35:
                box = draw.textbbox((0, 0), subtitle, font=small)
                sw = box[2] - box[0]
                draw.text(((width - sw) / 2, height // 2 + 50), subtitle, font=small, fill=paper)
            proc.stdin.write(np.ascontiguousarray(np.asarray(plate)).tobytes())
    finally:
        proc.stdin.close()
        code = proc.wait()
    if code != 0:
        return code
    print(json.dumps({"output": str(out), "frames": frames}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
