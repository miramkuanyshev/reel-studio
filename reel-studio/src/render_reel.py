#!/usr/bin/env python3
"""Turn prepared stills into a 9:16 H.264 reel. No generative models."""

import json
import math
import os
import subprocess
import time
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
IN_BG = ROOT / "input" / "backgrounds"
IN_CH = ROOT / "input" / "characters"
IN_OB = ROOT / "input" / "objects"
IN_AU = ROOT / "input" / "audio"
IN_SC = ROOT / "input" / "scripts"
OUT = ROOT / "output"

W, H = 1080, 1920
FPS = 30
DURATION = int(os.environ.get("REEL_SECONDS", "15"))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def ensure_dirs():
    for p in (IN_BG, IN_CH, IN_OB, IN_AU, IN_SC, OUT):
        p.mkdir(parents=True, exist_ok=True)


def save_rgba(path, arr):
    Image.fromarray(arr, "RGBA").save(path)


def make_sky(path, top, bottom, moon, warm=False):
    h, w = 2300, 1500
    yy = np.linspace(0, 1, h)[:, None]
    col = (np.array(top) * (1 - yy) + np.array(bottom) * yy).astype(np.uint8)
    img = np.repeat(col[:, None, :], w, axis=1)
    rng = np.random.default_rng(7 if not warm else 11)
    stars = rng.integers(0, [h, w], size=(180, 2))
    bright = rng.integers(180, 255, size=180)
    for (y, x), b in zip(stars, bright):
        img[y, x] = b
        if x + 1 < w:
            img[y, x + 1] = b // 2
    canvas = Image.fromarray(img, "RGB")
    draw = ImageDraw.Draw(canvas)
    mx, my, mr = moon
    glow = (255, 214, 150) if warm else (210, 220, 245)
    draw.ellipse((mx - mr * 2, my - mr * 2, mx + mr * 2, my + mr * 2), fill=glow)
    core = (255, 236, 190) if warm else (245, 246, 255)
    draw.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=core)
    canvas.save(path)


def make_hills(path, color):
    w, h = 1500, 980
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(0, 620), (180, 430), (340, 560), (520, 300), (760, 520),
               (980, 260), (1220, 500), (1500, 380), (1500, 980), (0, 980)], fill=color)
    for x in range(80, 1400, 150):
        d.polygon([(x, 700), (x + 34, 560), (x + 68, 700)], fill=(color[0] - 8, color[1] - 8, color[2] - 6, 255))
    img.save(path)


def make_character(path):
    img = Image.new("RGBA", (520, 980), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(150, 280), (260, 150), (370, 280), (400, 860), (120, 860)], fill=(28, 42, 74, 255))
    d.ellipse((190, 150, 330, 300), fill=(28, 42, 74, 255))
    d.ellipse((214, 196, 306, 292), fill=(232, 206, 184, 255))
    d.polygon([(170, 300), (350, 300), (390, 430), (130, 430)], fill=(176, 58, 62, 255))
    d.polygon([(150, 820), (230, 820), (210, 970), (140, 970)], fill=(18, 24, 38, 255))
    d.polygon([(290, 820), (370, 820), (390, 970), (300, 970)], fill=(18, 24, 38, 255))
    d.ellipse((228, 230, 252, 254), fill=(40, 36, 48, 255))
    d.ellipse((274, 230, 298, 254), fill=(40, 36, 48, 255))
    img.save(path)


def make_lantern(path):
    img = Image.new("RGBA", (180, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((78, 16, 102, 58), fill=(90, 70, 40, 255))
    d.rounded_rectangle((48, 58, 132, 190), radius=16, fill=(255, 186, 70, 230))
    d.rectangle((58, 78, 122, 168), fill=(255, 236, 170, 255))
    d.rectangle((70, 190, 110, 214), fill=(90, 70, 40, 255))
    img.save(path)


def make_flake(path):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = (255, 255, 255, 230)
    d.line((32, 4, 32, 60), fill=c, width=3)
    d.line((6, 32, 58, 32), fill=c, width=3)
    d.line((12, 12, 52, 52), fill=c, width=2)
    d.line((52, 12, 12, 52), fill=c, width=2)
    img.save(path)


def build_assets():
    make_sky(IN_BG / "night.png", (8, 14, 36), (28, 46, 88), (1120, 280, 70), warm=False)
    make_sky(IN_BG / "dawn.png", (48, 28, 52), (214, 132, 86), (1180, 340, 90), warm=True)
    make_hills(IN_BG / "hills-night.png", (16, 24, 40, 255))
    make_hills(IN_BG / "hills-dawn.png", (62, 36, 40, 255))
    make_character(IN_CH / "walker.png")
    make_lantern(IN_OB / "lantern.png")
    make_flake(IN_OB / "flake.png")
    (IN_SC / "scene.json").write_text(json.dumps({
        "format": "1080x1920",
        "fps": FPS,
        "duration": DURATION,
        "scenes": [
            {"t": 0, "name": "night", "camera": "slow push, lateral drift"},
            {"t": 7.0, "name": "dawn crossfade", "camera": "continues"},
        ],
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def smooth(t, a, b):
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    x = (t - a) / (b - a)
    return x * x * (3 - 2 * x)


def blit(dst, src, x, y):
    sh, sw = src.shape[:2]
    x0, y0 = int(round(x)), int(round(y))
    x1, y1 = x0 + sw, y0 + sh
    cx0, cy0 = max(0, x0), max(0, y0)
    cx1, cy1 = min(dst.shape[1], x1), min(dst.shape[0], y1)
    if cx0 >= cx1 or cy0 >= cy1:
        return
    sx0, sy0 = cx0 - x0, cy0 - y0
    sx1, sy1 = sx0 + (cx1 - cx0), sy0 + (cy1 - cy0)
    crop = src[sy0:sy1, sx0:sx1]
    if crop.shape[2] == 3:
        dst[cy0:cy1, cx0:cx1] = crop
        return
    alpha = crop[:, :, 3:4].astype(np.float32) * (1 / 255)
    base = dst[cy0:cy1, cx0:cx1].astype(np.float32)
    dst[cy0:cy1, cx0:cx1] = (base * (1 - alpha) + crop[:, :, :3].astype(np.float32) * alpha).astype(np.uint8)


def window(img, z, ox, oy):
    ih, iw = img.shape[:2]
    vw, vh = W / z, H / z
    x0 = iw * 0.5 + ox - vw * 0.5
    y0 = ih * 0.5 + oy - vh * 0.5
    x0 = float(np.clip(x0, 0, iw - vw))
    y0 = float(np.clip(y0, 0, ih - vh))
    m = np.array([[W / vw, 0, -x0 * W / vw], [0, H / vh, -y0 * H / vh]], np.float32)
    return cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_LINEAR)


def scale_sprite(img, scale):
    nh, nw = max(1, int(img.shape[0] * scale)), max(1, int(img.shape[1] * scale))
    return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)


def make_audio():
    sr = 44100
    n = sr * DURATION
    t = np.arange(n, dtype=np.float32) / sr
    pad = 0.07 * np.sin(2 * math.pi * 98 * t) + 0.035 * np.sin(2 * math.pi * 196 * t)
    pad += 0.02 * np.sin(2 * math.pi * 147 * t + 0.6)
    tick = np.zeros(n, np.float32)
    for i in range(DURATION * 2):
        start = int(i * 0.5 * sr)
        length = int(0.16 * sr)
        env = np.exp(-np.arange(length) / (0.035 * sr)).astype(np.float32)
        wave_n = np.sin(2 * math.pi * (520 if i % 4 else 780) * np.arange(length) / sr).astype(np.float32)
        tick[start:start + length] += 0.12 * env * wave_n
    chime_at = int(8.0 * sr)
    length = int(1.2 * sr)
    env = np.exp(-np.arange(length) / (0.35 * sr)).astype(np.float32)
    chime = env * (0.18 * np.sin(2 * math.pi * 880 * np.arange(length) / sr)
                   + 0.08 * np.sin(2 * math.pi * 1320 * np.arange(length) / sr)).astype(np.float32)
    if chime_at < n:
        end = min(n, chime_at + length)
        tick[chime_at:end] += chime[: end - chime_at]
    audio = np.clip(pad + tick, -1, 1)
    path = IN_AU / "bed.wav"
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())
    return path


def caption(text):
    plate = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
    draw = ImageDraw.Draw(plate)
    font = ImageFont.truetype(FONT, 42)
    box = draw.textbbox((0, 0), text, font=font)
    tw = box[2] - box[0]
    draw.rounded_rectangle((W / 2 - tw / 2 - 28, 18, W / 2 + tw / 2 + 28, 96), radius=18, fill=(0, 0, 0, 120))
    draw.text(((W - tw) / 2, 32), text, font=font, fill=(255, 255, 255, 235))
    return np.array(plate)


def render():
    night = cv2.imread(str(IN_BG / "night.png"))
    dawn = cv2.imread(str(IN_BG / "dawn.png"))
    hills_n = cv2.imread(str(IN_BG / "hills-night.png"), cv2.IMREAD_UNCHANGED)
    hills_d = cv2.imread(str(IN_BG / "hills-dawn.png"), cv2.IMREAD_UNCHANGED)
    walker = cv2.imread(str(IN_CH / "walker.png"), cv2.IMREAD_UNCHANGED)
    lantern = cv2.imread(str(IN_OB / "lantern.png"), cv2.IMREAD_UNCHANGED)
    flake = cv2.imread(str(IN_OB / "flake.png"), cv2.IMREAD_UNCHANGED)
    walker = cv2.cvtColor(walker, cv2.COLOR_BGRA2RGBA)
    lantern = cv2.cvtColor(lantern, cv2.COLOR_BGRA2RGBA)
    hills_n = cv2.cvtColor(hills_n, cv2.COLOR_BGRA2RGBA)
    hills_d = cv2.cvtColor(hills_d, cv2.COLOR_BGRA2RGBA)
    flake = cv2.cvtColor(flake, cv2.COLOR_BGRA2RGBA)
    night = cv2.cvtColor(night, cv2.COLOR_BGR2RGB)
    dawn = cv2.cvtColor(dawn, cv2.COLOR_BGR2RGB)

    cap_a = caption("камера  ·  параллакс  ·  снег")
    cap_b = caption("рассвет  ·  переход  ·  звук")
    rng = np.random.default_rng(4)
    snow = np.stack([
        rng.random(110) * W,
        rng.random(110) * H,
        rng.uniform(70, 180, 110),
        rng.uniform(0.35, 1.0, 110),
        rng.uniform(0, math.tau, 110),
    ], axis=1)

    audio = make_audio()
    out_path = OUT / "reel-test.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", str(audio),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.perf_counter()
    frames = FPS * DURATION
    try:
        for i in range(frames):
            t = i / FPS
            mix = smooth(t, 7.0, 8.6)
            z = 1.0 + 0.07 * (t / DURATION)
            drift = math.sin(t * 0.45) * 36
            sky = window(night, z, drift * 0.35, math.sin(t * 0.2) * 10, )
            sky_d = window(dawn, z, drift * 0.35, math.sin(t * 0.2) * 10)
            frame = (sky.astype(np.float32) * (1 - mix) + sky_d.astype(np.float32) * mix).astype(np.uint8)
            hill_n = scale_sprite(hills_n, 1300 / hills_n.shape[1])
            hill_d = scale_sprite(hills_d, 1300 / hills_d.shape[1])
            hill = (hill_n.astype(np.float32) * (1 - mix) + hill_d.astype(np.float32) * mix).astype(np.uint8)
            blit(frame, hill, -80 - drift * 1.4, 1080)

            bob = math.sin(t * 2.1) * 10
            scale = (1.02 + 0.03 * z) 
            person = scale_sprite(walker, scale)
            px = 280 + math.sin(t * 0.8) * 26
            py = 760 + bob
            blit(frame, person, px, py)
            lamp = scale_sprite(lantern, scale * 0.85)
            lx = px + person.shape[1] * 0.62
            ly = py + person.shape[0] * 0.42 + math.sin(t * 2.1 + 0.4) * 6
            glow = np.zeros((H, W, 3), np.float32)
            cx, cy = int(lx + lamp.shape[1] * 0.5), int(ly + lamp.shape[0] * 0.45)
            cv2.circle(glow, (cx, cy), 150, (1.0, 0.72, 0.28), -1)
            x0, x1 = max(0, cx - 220), min(W, cx + 220)
            y0, y1 = max(0, cy - 220), min(H, cy + 220)
            patch = cv2.GaussianBlur(glow[y0:y1, x0:x1], (0, 0), 28)
            base = frame[y0:y1, x0:x1].astype(np.float32)
            frame[y0:y1, x0:x1] = np.clip(base + patch * 70, 0, 255).astype(np.uint8)
            blit(frame, lamp, lx, ly)

            for s in snow:
                s[1] += s[2] / FPS
                s[0] += math.sin(t + s[4]) * 0.6
                if s[1] > H + 8:
                    s[1] = -8
                    s[0] = (s[0] + 173) % W
                depth = s[3]
                if depth < 0.55 and py > 0:
                    pass
                size = 0.28 + depth * 0.55
                sprite = flake if depth > 0.72 else scale_sprite(flake, size)
                yy = s[1]
                if depth < 0.55 and yy > py + 200:
                    continue
                tint = sprite.copy()
                tint[:, :, 3] = (tint[:, :, 3].astype(np.float32) * (0.35 + depth * 0.6)).astype(np.uint8)
                blit(frame, tint, s[0], yy)

            cap = cap_b if t >= 8.6 else cap_a
            blit(frame, cap, 0, 1680)
            proc.stdin.write(np.ascontiguousarray(frame).tobytes())
    finally:
        proc.stdin.close()
        code = proc.wait()
    elapsed = time.perf_counter() - t0
    if code != 0:
        raise SystemExit(f"ffmpeg failed: {code}")
    return out_path, elapsed, frames


def moviepy_probe():
    from moviepy import ImageClip
    still = str(IN_BG / "night.png")
    clip = ImageClip(still).with_duration(1).resized((540, 960))
    path = OUT / "moviepy-probe.mp4"
    clip.write_videofile(str(path), fps=12, codec="libx264", audio=False, logger=None)
    clip.close()
    return path


def main():
    ensure_dirs()
    build_assets()
    probe = moviepy_probe()
    video, elapsed, frames = render()
    probe_meta = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,codec_name,avg_frame_rate,nb_frames", "-of", "json", str(video)],
        text=True,
    )
    report = {
        "video": str(video),
        "seconds": DURATION,
        "frames": frames,
        "render_seconds": round(elapsed, 2),
        "frames_per_second_produced": round(frames / elapsed, 2),
        "ffprobe": json.loads(probe_meta),
        "moviepy_probe": str(probe),
        "bytes": video.stat().st_size,
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
