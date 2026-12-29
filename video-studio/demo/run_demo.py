#!/usr/bin/env python3
"""Prove the local pipeline: bible → motion → edit → QA. No paid API, no TTS."""
from __future__ import annotations

import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
WS = ROOT.parents[1]
SKILL = WS / ".grok" / "skills"
os.environ["PATH"] = str(WS / "video-studio" / "bin") + os.pathsep + os.environ["PATH"]


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT)


def bed() -> None:
    sr = 48000
    n = int(12 * sr)
    t = np.arange(n, dtype=np.float32) / sr
    tone = (0.2 * np.sin(2 * np.pi * 110 * t)
            + 0.08 * np.sin(2 * np.pi * 164.8 * t)
            + 0.04 * np.sin(2 * np.pi * 220 * t))
    tone *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.08 * t)
    pcm = np.clip(tone, -1, 1)
    path = ROOT / "assets" / "bed.wav"
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((pcm * 32767).astype(np.int16).tobytes())


def main() -> int:
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    (ROOT / "out").mkdir(exist_ok=True)
    night = WS / "reel-studio" / "input" / "backgrounds" / "night.png"
    still = WS / "ad-reel" / "output" / "cover.png"
    for src, dest in ((night, assets / "night.png"), (still, assets / "still.png")):
        if not dest.exists():
            dest.symlink_to(src)
    bed()
    run([sys.executable, str(SKILL / "film-bible" / "scripts" / "validate_bible.py"), str(ROOT)])
    run([sys.executable, str(SKILL / "motion-local" / "scripts" / "motion.py"), str(ROOT / "title.json")])
    run([sys.executable, str(SKILL / "motion-local" / "scripts" / "motion.py"), str(ROOT / "end.json")])
    run([sys.executable, str(SKILL / "ffmpeg-finish" / "scripts" / "render_edl.py"), str(ROOT / "edit.json")])
    run([
        sys.executable, str(SKILL / "ffmpeg-finish" / "scripts" / "qa.py"),
        str(ROOT / "out" / "final.mp4"),
        "--expect", "1080x1920@30", "--duration", "11.75", "--tolerance", "0.25",
        "--sheet", str(ROOT / "out" / "sheet.png"),
    ])
    return 0


if __name__ == "__main__":
    sys.exit(main())
