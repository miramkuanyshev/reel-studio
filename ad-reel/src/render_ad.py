#!/usr/bin/env python3
"""Vertical ad. Stills, local voice, local sound. No second TTS process."""

import json
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30
ROOT = Path("/workspace/ad-reel")
AUDIO = ROOT / "audio"
OUT = ROOT / "output"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

NAMES = ["hook", "hook2", "problem", "one", "demo", "machine", "result", "cta"]
HOLDS = {"problem": 1.15, "one": 0.85, "demo": 0.7, "result": 1.15, "cta": 3.2}


def read_wav(path):
    with wave.open(str(path)) as handle:
        sr = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        frames = handle.readframes(handle.getnframes())
    if width != 2:
        raise SystemExit(f"unexpected wav width {width} in {path}")
    audio = np.frombuffer(frames, np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    return sr, audio


def fade(audio, sr, seconds=0.03):
    n = min(len(audio), int(seconds * sr))
    if n < 2:
        return audio
    ramp = np.linspace(0, 1, n, dtype=np.float32)
    audio = audio.copy()
    audio[:n] *= ramp
    audio[-n:] *= ramp[::-1]
    return audio


def build_timeline():
    rows = json.loads((AUDIO / "lines.json").read_text(encoding="utf-8"))
    sr = None
    clips = []
    for name, row in zip(NAMES, rows):
        rate, audio = read_wav(row["path"])
        sr = rate
        clips.append({"name": name, "text": row["text"], "audio": fade(audio, rate)})

    lead = 1.15
    gap = 0.32
    cursor = lead
    cues = []
    voice = []
    for clip in clips:
        cues.append({
            "name": clip["name"],
            "text": clip["text"],
            "t0": cursor,
            "t1": cursor + len(clip["audio"]) / sr,
        })
        voice.append((cursor, clip["audio"]))
        cursor += len(clip["audio"]) / sr + gap + HOLDS.get(clip["name"], 0.0)
    duration = cursor + 0.4
    total = int(duration * sr)
    mix = np.zeros(total, np.float32)
    for start, audio in voice:
        begin = int(start * sr)
        mix[begin:begin + len(audio)] += audio

    tt = np.arange(total, dtype=np.float32) / sr
    drone = (0.045 * np.sin(2 * math.pi * 92 * tt)
             + 0.02 * np.sin(2 * math.pi * 138 * tt)
             + 0.012 * np.sin(2 * math.pi * 184 * tt))
    tick = ((tt * 2.0) % 1.0)
    tick = np.exp(-28 * tick) * 0.04
    music = drone + tick
    voice_present = np.clip(np.abs(mix) * 8, 0, 1)
    # Short smoothing so the bed ducks under speech.
    kernel = np.ones(int(sr * 0.08), np.float32)
    kernel /= kernel.sum()
    ducked = np.convolve(voice_present, kernel, mode="same")
    music *= (0.55 - 0.4 * np.clip(ducked, 0, 1))
    problem = next(c for c in cues if c["name"] == "problem")
    for i in range(5):
        burst_at = problem["t0"] + 0.12 + i * 0.16
        begin = int(burst_at * sr)
        if begin < 0 or begin >= total - 400:
            continue
        noise = np.random.default_rng(20 + i).uniform(-1, 1, 900).astype(np.float32)
        noise *= np.exp(-np.linspace(0, 7, 900)).astype(np.float32) * 0.18
        mix[begin:begin + 900] += noise
    mix = np.clip(mix + music, -1, 1)
    out = AUDIO / "mix.wav"
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(out), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(pcm.tobytes())
    return cues, duration, out


def font(size, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, size)


def wrap(draw, text, face, width):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else f"{cur} {word}"
        if draw.textlength(trial, font=face) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def text_card(text, size, fill, max_w, bold=True, align="center", spacing=8):
    face = font(size, bold)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    lines = wrap(probe, text, face, max_w)
    heights = []
    for line in lines:
        box = probe.textbbox((0, 0), line, font=face)
        heights.append(box[3] - box[1])
    width = max(int(probe.textlength(line, font=face)) for line in lines) + 4
    height = sum(heights) + spacing * (len(lines) - 1) + 8
    img = Image.new("RGBA", (max(width, 4), height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    y = 0
    for line, h in zip(lines, heights):
        lw = draw.textlength(line, font=face)
        x = 0 if align == "left" else (img.width - lw) / 2
        draw.text((x, y), line, font=face, fill=fill)
        y += h + spacing
    return img


def rounded(size, radius, fill, outline=None, width=1):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=fill, outline=outline, width=width)
    return img


def paste(frame, sprite, x, y):
    sprite = sprite if sprite.mode == "RGBA" else sprite.convert("RGBA")
    x, y = int(x), int(y)
    sw, sh = sprite.size
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + sw), min(H, y + sh)
    if x0 >= x1 or y0 >= y1:
        return
    crop = sprite.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    frame.alpha_composite(crop, (x0, y0))


def make_backgrounds():
    yy = np.linspace(0, 1, H)[:, None]
    night_c = (np.array([7, 9, 20]) * (1 - yy) + np.array([22, 16, 28]) * yy)
    dawn_c = (np.array([28, 22, 40]) * (1 - yy) + np.array([92, 58, 42]) * yy)
    night = np.repeat(night_c[:, None, :], W, axis=1).astype(np.uint8)
    dawn = np.repeat(dawn_c[:, None, :], W, axis=1).astype(np.uint8)
    glow = np.zeros((H, W), np.float32)
    cy, cx = 1180, W // 2
    ys, xs = np.ogrid[:H, :W]
    dist = np.sqrt((ys - cy) ** 2 + (xs - cx) ** 2)
    glow = np.clip(1 - dist / 820, 0, 1) ** 1.6
    lamp = np.array([255, 176, 86], np.float32)
    night = np.clip(night.astype(np.float32) + glow[:, :, None] * lamp * 0.55, 0, 255).astype(np.uint8)
    dawn = np.clip(dawn.astype(np.float32) + glow[:, :, None] * lamp * 0.28, 0, 255).astype(np.uint8)
    vign = np.clip(dist / 1100, 0, 1) ** 1.4
    return night, dawn, vign.astype(np.float32)


def make_assets():
    slips = []
    labels = ["сценарий", "озвучка", "кадры", "монтаж", "экспорт"]
    for label in labels:
        card = rounded((860, 132), 28, (244, 236, 220, 245))
        shadow = rounded((860, 132), 28, (0, 0, 0, 70))
        words = text_card(label, 54, (28, 24, 22, 255), 760)
        paste_local(card, words, (card.width - words.width) / 2, (card.height - words.height) / 2)
        slips.append((shadow, card))
    note = rounded((900, 460), 36, (246, 239, 224, 250))
    line_a = text_card("Я спать.", 92, (24, 20, 18, 255), 780)
    line_b = text_card("Ролик — к утру.", 72, (24, 20, 18, 255), 800)
    paste_local(note, line_a, (note.width - line_a.width) / 2, 90)
    paste_local(note, line_b, (note.width - line_b.width) / 2, 250)
    task_text = text_card("Сделай вертикальный ролик к утру.", 58, (255, 244, 230, 255), 820)
    who = text_card("одна фраза для Grok Bot", 34, (255, 196, 120, 255), 760, bold=False)
    task_h = task_text.height + who.height + 110
    task = rounded((920, task_h), 32, (16, 18, 28, 235), outline=(255, 196, 120, 255), width=3)
    paste_local(task, task_text, (task.width - task_text.width) / 2, 40)
    paste_local(task, who, (task.width - who.width) / 2, 60 + task_text.height)
    chips = []
    for label, detail in (
        ("01  сценарий", "текст этого ролика"),
        ("02  картинка", "Python, без камеры"),
        ("03  голос", "локальный TTS"),
        ("04  монтаж", "FFmpeg, H.264"),
    ):
        card = rounded((880, 150), 26, (18, 20, 32, 235), outline=(255, 214, 160, 180), width=2)
        a = text_card(label, 42, (255, 236, 214, 255), 800, align="left")
        b = text_card(detail, 30, (190, 198, 214, 255), 800, bold=False, align="left")
        paste_local(card, a, 36, 24)
        paste_local(card, b, 36, 86)
        chips.append(card)
    done = rounded((900, 280), 32, (246, 239, 224, 250))
    done_t = text_card("Готово к утру.", 78, (24, 20, 18, 255), 780)
    paste_local(done, done_t, (done.width - done_t.width) / 2, 90)
    cta_a = text_card("Забери инструкцию.", 76, (255, 244, 230, 255), 920)
    cta_b = text_card("Собери своего AI-сотрудника.", 52, (255, 214, 160, 255), 940)
    cta_c = text_card("PDF и Markdown — рядом с роликом", 34, (210, 214, 224, 255), 860, bold=False)
    subs = {}
    return {
        "slips": slips,
        "note": note,
        "task": task,
        "chips": chips,
        "done": done,
        "cta": (cta_a, cta_b, cta_c),
        "subs": subs,
    }


def paste_local(base, sprite, x, y):
    base.alpha_composite(sprite, (int(x), int(y)))


def subtitle(cache, text):
    if text in cache:
        return cache[text]
    face = font(44, True)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    lines = wrap(probe, text, face, 900)
    block = text_card(text, 44, (255, 255, 255, 255), 900)
    bar = rounded((min(980, block.width + 64), block.height + 36), 22, (0, 0, 0, 150))
    paste_local(bar, block, (bar.width - block.width) / 2, 16)
    cache[text] = bar
    return bar


def section(cues, t):
    current = cues[0]
    for cue in cues:
        if t >= cue["t0"] - 0.02:
            current = cue
    span = max(0.2, current["t1"] - current["t0"])
    local = min(1.2, max(0.0, (t - current["t0"]) / span))
    return current, local


def ease(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3


def render():
    OUT.mkdir(parents=True, exist_ok=True)
    cues, duration, mix_path = build_timeline()
    night, dawn, vign = make_backgrounds()
    assets = make_assets()
    frames = int(round(duration * FPS))
    out_path = OUT / "grok-bot-reel.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", str(mix_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cover_saved = False
    try:
        for index in range(frames):
            t = index / FPS
            cue, local = section(cues, t)
            name = cue["name"]
            warm = 1.0 if name in ("result", "cta") else (0.35 if name == "machine" else 0.0)
            base = night.astype(np.float32) * (1 - warm) + dawn.astype(np.float32) * warm
            flicker = 1 + 0.03 * math.sin(t * 2.4)
            base *= (1 - vign[:, :, None] * 0.45) * (0.97 + 0.03 * flicker)
            frame = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
            sway = math.sin(t * 0.8) * 10

            if name in ("hook", "hook2"):
                alpha = ease(t / 0.6)
                note = assets["note"].copy()
                if alpha < 1:
                    note.putalpha(note.getchannel("A").point(lambda p: int(p * alpha)))
                paste(frame, note, (W - note.width) / 2 + sway, 620)
            elif name == "problem":
                for i, (shadow, card) in enumerate(assets["slips"]):
                    appear = ease((t - cue["t0"] - i * 0.16) / 0.28)
                    if appear <= 0:
                        continue
                    y = 250 + i * 168 + (1 - appear) * -80
                    x = (W - card.width) / 2 + sway * 0.3
                    paste(frame, shadow, x + 10, y + 12)
                    paste(frame, card, x, y)
            elif name == "one":
                card = assets["task"]
                y = 640 + (1 - ease(local / 0.35)) * 40
                paste(frame, card, (W - card.width) / 2, y)
            elif name in ("demo", "machine"):
                shown = 4 if name == "machine" else 1 + min(3, int(max(0, t - cue["t0"]) / 0.42))
                shown = max(1, min(4, shown))
                for i in range(shown):
                    card = assets["chips"][i]
                    y = 300 + i * 180
                    pop = ease((t - cue["t0"] - i * 0.18) / 0.25) if name == "demo" else 1
                    paste(frame, card, (W - card.width) / 2, y + (1 - pop) * 30)
            elif name == "result":
                card = assets["done"]
                paste(frame, card, (W - card.width) / 2 + sway * 0.4, 700)
                cap = text_card("Камеры не было. Это собрал Grok Bot.", 36, (255, 228, 196, 255), 960)
                paste(frame, cap, (W - cap.width) / 2, 1080)
            else:
                a, b, c = assets["cta"]
                paste(frame, a, (W - a.width) / 2, 700)
                paste(frame, b, (W - b.width) / 2, 900)
                paste(frame, c, (W - c.width) / 2, 1080)

            if name != "cta" and t >= cues[0]["t0"] - 0.05:
                bar = subtitle(assets["subs"], cue["text"])
                paste(frame, bar, (W - bar.width) / 2, 1620)

            rgb = np.ascontiguousarray(frame.convert("RGB"))
            proc.stdin.write(rgb.tobytes())
            if not cover_saved and t >= 0.9:
                frame.convert("RGB").save(OUT / "cover.png")
                cover_saved = True
            if index % (FPS * 5) == 0:
                print(f"frame {index}/{frames}", flush=True)
    finally:
        proc.stdin.close()
        code = proc.wait()
    if code != 0:
        raise SystemExit(f"ffmpeg failed: {code}")
    meta = {"duration": duration, "frames": frames, "cues": cues, "video": str(out_path)}
    (OUT / "timeline.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("WROTE", out_path, "seconds", round(duration, 2))


if __name__ == "__main__":
    render()
