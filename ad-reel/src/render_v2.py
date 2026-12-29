#!/usr/bin/env python3
"""Picture reel: painted scenes, one calm voice, short captions."""

import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
NARR = "/workspace/artifacts/workspace/ad-reel/audio/narration.mp3"
OUT = Path("/workspace/ad-reel/output/grok-bot-reel.mp4")
COVER = Path("/workspace/ad-reel/output/cover.png")
TMP = Path("/workspace/ad-reel/audio/v2")

# source in, source out, place at (seconds)
PHRASES = [
    (0.08, 2.18, 0.7, "Спокойной ночи.\nК утру нужен ролик."),
    (2.18, 6.93, 8.2, "Одному человеку это целая ночь:\nпридумать, снять, наговорить и склеить."),
    (6.93, 8.77, 16.0, "Боту хватило одной фразы."),
    (8.77, 11.26, 19.4, "Пока хозяин спал,\nон сам всё собрал."),
    (11.26, 12.08, 28.2, "Готово."),
    (12.08, 14.72, 36.6, "Забери инструкцию\nи сделай себе такого же."),
]

CLIPS = [
    ("/workspace/artifacts/imagine_videos/3457923e-3d48-4d66-9f38-9ff45f11a7ed.mp4", 7.6),
    ("/workspace/artifacts/imagine_videos/6aba53e6-43ac-4866-b553-63c476e92e4f.mp4", 7.6),
    ("/workspace/artifacts/imagine_videos/a129cd1d-1dc0-4961-bb19-e5f11a5cc27c.mp4", 12.4),
    ("/workspace/artifacts/imagine_videos/20cd3c29-c66e-47dc-8dd8-d62d6ba58c68.mp4", 8.6),
]
CTA = 6.4


def read_wav(path):
    with wave.open(str(path)) as handle:
        sr = handle.getframerate()
        raw = handle.readframes(handle.getnframes())
        ch = handle.getnchannels()
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    return sr, audio


def build_audio(duration):
    TMP.mkdir(parents=True, exist_ok=True)
    sr = 48000
    mix = np.zeros(int(duration * sr), np.float32)
    cues = []
    for i, (a, b, at, text) in enumerate(PHRASES):
        dest = TMP / f"p{i}.wav"
        subprocess.check_call([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", NARR,
            "-ac", "1", "-ar", str(sr), str(dest),
        ])
        _, audio = read_wav(dest)
        fade = min(len(audio), int(0.02 * sr))
        audio[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        audio[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        begin = int(at * sr)
        end = min(len(mix), begin + len(audio))
        mix[begin:end] += audio[: end - begin]
        cues.append((at, at + len(audio) / sr, text))
    tt = np.arange(len(mix), dtype=np.float32) / sr
    drone = (0.035 * np.sin(2 * np.pi * 98 * tt)
             + 0.018 * np.sin(2 * np.pi * 146.8 * tt)
             + 0.01 * np.sin(2 * np.pi * 196 * tt))
    # soft pulse, not a click track
    pulse = np.exp(-8 * ((tt * 0.5) % 1.0)) * 0.012
    bed = drone * (0.65 + 0.35 * np.sin(2 * np.pi * 0.05 * tt)) + pulse
    env = np.clip(np.abs(mix) * 10, 0, 1)
    kernel = np.ones(int(sr * 0.12), np.float32) / int(sr * 0.12)
    ducked = np.convolve(env, kernel, mode="same")
    bed *= 0.55 * (1 - 0.72 * np.clip(ducked, 0, 1))
    mix = np.clip(mix * 1.15 + bed, -1, 1)
    wav = TMP / "mix.wav"
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(wav), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(pcm.tobytes())
    return wav, cues


def load_clip(path):
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(cv2.resize(frame, (W, H), interpolation=cv2.INTER_LANCZOS4))
    cap.release()
    if not frames:
        raise SystemExit(f"empty clip {path}")
    return frames


def caption(text, size=48, max_w=920):
    face = ImageFont.truetype(FONT, size)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    lines = []
    for paragraph in text.split("\n"):
        cur = ""
        for word in paragraph.split():
            trial = word if not cur else f"{cur} {word}"
            if probe.textlength(trial, font=face) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    heights, widths = [], []
    for line in lines:
        box = probe.textbbox((0, 0), line, font=face)
        widths.append(box[2] - box[0])
        heights.append(box[3] - box[1])
    block_w = max(widths) + 64
    block_h = sum(heights) + 14 * (len(lines) - 1) + 40
    img = Image.new("RGBA", (block_w, block_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, block_w - 1, block_h - 1), 24, fill=(8, 8, 12, 176))
    y = 18
    for line, h, lw in zip(lines, heights, widths):
        draw.text(((block_w - lw) / 2, y), line, font=face, fill=(255, 248, 236, 255))
        y += h + 14
    return img


def paste(frame_rgb, sprite, x, y):
    base = Image.fromarray(frame_rgb)
    base.paste(sprite, (int(x), int(y)), sprite)
    return np.asarray(base)


def active_caption(cues, t, cache):
    for start, end, text in cues:
        if start <= t <= end + 0.15:
            if text not in cache:
                cache[text] = caption(text)
            return cache[text]
    return None


def main():
    duration = sum(length for _, length in CLIPS) + CTA
    audio, cues = build_audio(duration)
    cache = {}
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", str(audio),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        str(OUT),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t = 0.0
    prev = None
    cover_saved = False
    try:
        for path, length in CLIPS:
            frames = load_clip(path)
            count = int(round(length * FPS))
            for i in range(count):
                src = min(len(frames) - 1, int(i / count * len(frames)))
                bgr = frames[src]
                if prev is not None and i < 8:
                    bgr = cv2.addWeighted(prev, 1 - i / 8, bgr, i / 8, 0)
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                cap_img = active_caption(cues, t, cache)
                if cap_img is not None:
                    rgb = paste(rgb, cap_img, (W - cap_img.width) / 2, H - cap_img.height - 120)
                if not cover_saved and t >= 0.45:
                    Image.fromarray(rgb).save(COVER)
                    cover_saved = True
                proc.stdin.write(np.ascontiguousarray(rgb).tobytes())
                t += 1 / FPS
            prev = frames[-1]
            del frames
        # end card on the last dawn frame
        base = cv2.cvtColor(prev, cv2.COLOR_BGR2RGB).astype(np.float32)
        base = np.clip(base * 0.38, 0, 255).astype(np.uint8)
        title = caption("Забери инструкцию.\nСделай себе такого же.", size=54, max_w=860)
        note = caption("PDF — под этим роликом", size=36, max_w=860)
        end = paste(base, title, (W - title.width) / 2, 780)
        end = paste(end, note, (W - note.width) / 2, 780 + title.height + 28)
        spoken = None
        for _ in range(int(round(CTA * FPS))):
            proc.stdin.write(np.ascontiguousarray(end).tobytes())
            t += 1 / FPS
    finally:
        proc.stdin.close()
        code = proc.wait()
    if code != 0:
        raise SystemExit(f"ffmpeg failed {code}")
    print(f"WROTE {OUT} {t:.2f}s")


if __name__ == "__main__":
    main()
