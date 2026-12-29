#!/usr/bin/env python3
"""Assemble the promo: bible check, end card, paced voice, one edit, QA."""
from __future__ import annotations

import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent
WS = ROOT.parents[1]
SKILL = WS / ".grok" / "skills"
os.environ["PATH"] = str(WS / "video-studio" / "bin") + os.pathsep + os.environ["PATH"]

CLIPS = {
    "leave.mp4": "/workspace/artifacts/imagine_videos/3457923e-3d48-4d66-9f38-9ff45f11a7ed.mp4",
    "mess.mp4": "/workspace/artifacts/imagine_videos/6aba53e6-43ac-4866-b553-63c476e92e4f.mp4",
    "clerk.mp4": "/workspace/artifacts/imagine_videos/a129cd1d-1dc0-4961-bb19-e5f11a5cc27c.mp4",
    "dawn.mp4": "/workspace/artifacts/imagine_videos/20cd3c29-c66e-47dc-8dd8-d62d6ba58c68.mp4",
}

# source in, source out, place at
LINES = [
    (0.08, 2.21, 1.0, "Спокойной ночи.\\NК утру нужен ролик."),
    (2.21, 4.44, 8.2, "Одному человеку\\Nэто целая ночь."),
    (4.44, 6.27, 15.0, "Боту хватило\\Nодной фразы."),
    (6.27, 8.96, 18.6, "Пока хозяин спал,\\Nон сам всё собрал."),
    (8.96, 9.82, 25.4, "Готово."),
    (9.82, 11.19, 32.3, "Забери инструкцию."),
]


def run(cmd: list[str]) -> None:
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT)


def read_wav(path: Path):
    with wave.open(str(path)) as handle:
        sr = handle.getframerate()
        raw = handle.readframes(handle.getnframes())
        ch = handle.getnchannels()
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    return sr, audio


def ass_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def main() -> int:
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    (ROOT / "out").mkdir(exist_ok=True)
    for name, src in CLIPS.items():
        dest = assets / name
        if not dest.exists():
            dest.symlink_to(src)

    frame = assets / "dawn-frame.png"
    subprocess.check_call([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "3", "-i", str(assets / "dawn.mp4"), "-frames:v", "1", str(frame),
    ])
    image = Image.open(frame).convert("RGB")
    image = ImageEnhance.Brightness(image).enhance(0.42)
    image.save(assets / "end-bg.png")

    run([sys.executable, str(SKILL / "film-bible" / "scripts" / "validate_bible.py"), str(ROOT)])
    run([sys.executable, str(SKILL / "motion-local" / "scripts" / "motion.py"), str(ROOT / "end.json")])

    sr = 48000
    total = 37.4
    mix = np.zeros(int(total * sr), np.float32)
    events = []
    for i, (a, b, at, text) in enumerate(LINES):
        clip = assets / f"line{i}.wav"
        subprocess.check_call([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(assets / "vo.mp3"),
            "-ac", "1", "-ar", str(sr), str(clip),
        ])
        _, audio = read_wav(clip)
        fade = min(len(audio), int(0.02 * sr))
        audio[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        audio[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        begin = int(at * sr)
        end = min(len(mix), begin + len(audio))
        mix[begin:end] += audio[: end - begin]
        events.append((at, at + len(audio) / sr, text))
    paced = assets / "vo_paced.wav"
    with wave.open(str(paced), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())

    t = np.arange(int(40 * sr), dtype=np.float32) / sr
    tone = (0.28 * np.sin(2 * np.pi * 98 * t)
            + 0.12 * np.sin(2 * np.pi * 146.8 * t)
            + 0.06 * np.sin(2 * np.pi * 196 * t))
    tone *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.05 * t)
    bed = assets / "bed.wav"
    with wave.open(str(bed), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((np.clip(tone, -1, 1) * 32767).astype(np.int16).tobytes())

    cues = [
        "Dialogue: 0,{start},{end},Box,,0,0,0,,{text}".format(
            start=ass_time(a), end=ass_time(b), text=text
        )
        for a, b, text in events
    ]
    (ROOT / "captions.ass").write_text(
        "\n".join([
            "[Script Info]",
            "ScriptType: v4.00+",
            "PlayResX: 1080",
            "PlayResY: 1920",
            "WrapStyle: 0",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            "Style: Box,DejaVu Sans,52,&H00E4EFF4,&H000000FF,&H0014100E,&H0014100E,-1,0,0,0,100,100,0,0,3,18,0,2,90,90,360,1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            *cues,
            "",
        ]),
        encoding="utf-8",
    )

    run([sys.executable, str(SKILL / "ffmpeg-finish" / "scripts" / "render_edl.py"), str(ROOT / "edit.json")])
    run([
        sys.executable, str(SKILL / "ffmpeg-finish" / "scripts" / "qa.py"),
        str(ROOT / "out" / "final.mp4"),
        "--expect", "1080x1920@30", "--duration", "37.4", "--tolerance", "0.4",
        "--sheet", str(ROOT / "out" / "sheet.png"),
    ])
    return 0


if __name__ == "__main__":
    sys.exit(main())
