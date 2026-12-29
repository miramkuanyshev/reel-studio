#!/usr/bin/env python3
"""Automated QA for a finished video, plus a contact sheet to look at.

    python3 tools/qa.py out/final.mp4 --expect 1080x1920@30 --duration 30 --sheet out/sheet.png

Checks (each pass / warn / fail):
  spec         H.264 + yuv420p + AAC, and the expected size / fps / duration
  faststart    moov atom before mdat (starts playing before fully downloaded)
  av_sync      audio and video streams end together
  loudness     integrated loudness near target (default -14 LUFS), true peak <= -1 dBTP
  black        black stretches (fail if > 1 s inside the video; edges only warn)
  freeze       frozen stretches > 2 s (warn: holds can be deliberate)
  silence      silent gaps > 1.5 s inside the video (warn)

--sheet writes a grid of evenly spaced frames with timestamps: open it and look.
Automated checks catch broken files; only looking catches bad framing, cut-off
text, ugly transitions and captions over faces.
Prints JSON; exit 0 when nothing failed, 1 otherwise. Standard library + ffmpeg.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def ffprobe(path: str) -> dict[str, Any]:
    out = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path])
    if out.returncode:
        raise SystemExit(f"qa: cannot read {path}: {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)


def atom_order(path: str) -> list[str]:
    order = []
    with open(path, "rb") as fh:
        while True:
            header = fh.read(8)
            if len(header) < 8:
                break
            size = int.from_bytes(header[:4], "big")
            kind = header[4:8].decode("latin-1")
            order.append(kind)
            if size == 1:
                size = int.from_bytes(fh.read(8), "big")
                fh.seek(size - 16, 1)
            elif size == 0:
                break
            else:
                fh.seek(size - 8, 1)
    return order


def intervals(stderr: str, start_key: str, end_key: str) -> list[tuple[float, float]]:
    found, current = [], None
    for line in stderr.splitlines():
        m = re.search(rf"{start_key}[:=]\s*([\d.]+)", line)
        if m:
            current = float(m.group(1))
        m = re.search(rf"{end_key}[:=]\s*([\d.]+)", line)
        if m and current is not None:
            found.append((current, float(m.group(1))))
            current = None
    if current is not None:
        found.append((current, float("inf")))
    return found


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--expect", help="WIDTHxHEIGHT@FPS, e.g. 1080x1920@30")
    p.add_argument("--duration", type=float, help="expected duration in seconds")
    p.add_argument("--tolerance", type=float, default=0.15, help="duration tolerance in seconds")
    p.add_argument("--lufs", type=float, default=-14.0, help="loudness target")
    p.add_argument("--no-audio-ok", action="store_true", help="a silent video is intended")
    p.add_argument("--sheet", help="write a contact sheet PNG here")
    p.add_argument("--sheet-frames", type=int, default=12)
    args = p.parse_args()

    info = ffprobe(args.video)
    fmt = info.get("format", {})
    duration = float(fmt.get("duration", 0) or 0)
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    checks: list[dict[str, Any]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    # spec
    problems = []
    if not v:
        problems.append("no video stream")
    else:
        if v.get("codec_name") != "h264":
            problems.append(f"video codec {v.get('codec_name')} (want h264)")
        if v.get("pix_fmt") != "yuv420p":
            problems.append(f"pix_fmt {v.get('pix_fmt')} (want yuv420p: other formats fail on phones)")
        if args.expect:
            m = re.fullmatch(r"(\d+)x(\d+)(?:@([\d.]+))?", args.expect)
            if not m:
                raise SystemExit("qa: --expect must look like 1080x1920@30")
            w, h, fps = int(m.group(1)), int(m.group(2)), m.group(3)
            if (v.get("width"), v.get("height")) != (w, h):
                problems.append(f"size {v.get('width')}x{v.get('height')} (want {w}x{h})")
            if fps:
                num, den = (v.get("avg_frame_rate") or "0/1").split("/")
                actual = float(num) / float(den or 1) if float(den or 1) else 0
                if abs(actual - float(fps)) > 0.05:
                    problems.append(f"fps {actual:.3f} (want {fps})")
    if a is None and not args.no_audio_ok:
        problems.append("no audio stream")
    elif a is not None and a.get("codec_name") != "aac":
        problems.append(f"audio codec {a.get('codec_name')} (want aac)")
    if args.duration and abs(duration - args.duration) > args.tolerance:
        problems.append(f"duration {duration:.2f}s (want {args.duration:.2f}s ±{args.tolerance})")
    add("spec", "fail" if problems else "pass", "; ".join(problems) or f"{duration:.2f}s OK")

    # faststart
    order = atom_order(args.video)
    if "moov" in order and "mdat" in order:
        ok = order.index("moov") < order.index("mdat")
        add("faststart", "pass" if ok else "warn", "moov before mdat" if ok else "re-mux with -movflags +faststart")

    # av sync
    if v and a:
        vd, ad = float(v.get("duration", duration) or duration), float(a.get("duration", duration) or duration)
        gap = abs(vd - ad)
        add("av_sync", "pass" if gap <= 0.1 else "warn" if gap <= 0.5 else "fail",
            f"video {vd:.2f}s, audio {ad:.2f}s")

    # loudness
    if a:
        out = run(["ffmpeg", "-hide_banner", "-nostats", "-i", args.video, "-af",
                   "loudnorm=print_format=json", "-f", "null", "-"])
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", out.stderr, re.S)
        if m:
            data = json.loads(m.group(0))
            lufs, tp = float(data["input_i"]), float(data["input_tp"])
            off = abs(lufs - args.lufs)
            status = "pass" if off <= 1.5 and tp <= -0.9 else "warn" if off <= 3 and tp <= 0 else "fail"
            add("loudness", status, f"{lufs:.1f} LUFS (target {args.lufs:g}), true peak {tp:.1f} dBTP")

    # black, freeze, silence (one decode each; fast enough for social lengths)
    if v:
        out = run(["ffmpeg", "-hide_banner", "-nostats", "-i", args.video, "-vf",
                   "blackdetect=d=0.25:pix_th=0.10", "-an", "-f", "null", "-"])
        blacks = intervals(out.stderr, "black_start", "black_end")
        inner = [(s, e) for s, e in blacks if s > 0.1 and e < duration - 0.1 and e - s > 1.0]
        edge = [(s, e) for s, e in blacks if (s, e) not in inner]
        if inner:
            add("black", "fail", "black inside the video: " + ", ".join(f"{s:.2f}-{e:.2f}s" for s, e in inner))
        elif edge:
            add("black", "warn", "black at an edge or brief: " + ", ".join(f"{s:.2f}-{min(e, duration):.2f}s" for s, e in edge))
        else:
            add("black", "pass", "none")
        out = run(["ffmpeg", "-hide_banner", "-nostats", "-i", args.video, "-vf",
                   "freezedetect=n=0.002:d=2", "-an", "-f", "null", "-"])
        freezes = intervals(out.stderr, "freeze_start", "freeze_end")
        add("freeze", "warn" if freezes else "pass",
            ", ".join(f"{s:.2f}-{min(e, duration):.2f}s" for s, e in freezes) or "none")
    if a:
        out = run(["ffmpeg", "-hide_banner", "-nostats", "-i", args.video, "-af",
                   "silencedetect=noise=-50dB:d=1.5", "-vn", "-f", "null", "-"])
        gaps = [(s, e) for s, e in intervals(out.stderr, "silence_start", "silence_end")
                if s > 0.2 and e < duration - 0.2]
        add("silence", "warn" if gaps else "pass",
            ", ".join(f"{s:.2f}-{e:.2f}s" for s, e in gaps) or "no gaps inside the video")

    sheet = None
    if args.sheet and v and duration > 0:
        n = max(args.sheet_frames, 1)
        cols = 4 if n > 4 else n
        rows = -(-n // cols)
        tmp = Path(args.sheet).with_suffix("") 
        tmp = Path(str(args.sheet) + ".frames")
        if tmp.exists():
            for old in tmp.glob("*.jpg"):
                old.unlink()
        tmp.mkdir(parents=True, exist_ok=True)
        out = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", args.video,
                   "-vf", f"fps={n}/{duration:.3f}", "-frames:v", str(n), str(tmp / "%02d.jpg")])
        if out.returncode != 0:
            sheet = f"failed: {out.stderr.strip()[:200]}"
        else:
            from PIL import Image, ImageDraw, ImageFont
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
            thumbs = []
            for index, frame_path in enumerate(sorted(tmp.glob("*.jpg"))):
                im = Image.open(frame_path).convert("RGB")
                im.thumbnail((360, 640))
                stamp = ImageDraw.Draw(im)
                stamp.rectangle((0, 0, 150, 32), fill=(0, 0, 0))
                stamp.text((8, 4), f"{index * duration / n:05.2f}s", font=font, fill=(255, 255, 255))
                thumbs.append(im)
            tile = Image.new("RGB", (cols * 360 + 12, rows * 640 + 12), (30, 30, 30))
            for index, im in enumerate(thumbs):
                tile.paste(im, (6 + (index % cols) * 360, 6 + (index // cols) * 640))
            tile.save(args.sheet)
            sheet = args.sheet

    failed = any(c["status"] == "fail" for c in checks)
    print(json.dumps({"video": args.video, "duration": round(duration, 3), "pass": not failed,
                      "checks": checks, "sheet": sheet}, indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
