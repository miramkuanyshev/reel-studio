#!/usr/bin/env python3
"""Colour-grade and clean up a video with named looks, and compare before/after.

    python3 tools/grade.py in.mp4 --look warm-film -o graded.mp4
    python3 tools/grade.py in.mp4 --look teal-orange --preview compare.png --at 3.2   # still only
    python3 tools/grade.py in.mp4 --look clean --lut my.cube --grain 6 --vignette -o out.mp4
    python3 tools/grade.py --list

Looks are ffmpeg filter chains (see LOOKS). Extras stack after the look in a
fixed, sensible order: stabilise -> denoise -> look -> LUT -> sharpen ->
vignette -> grain. --preview writes a side-by-side (left original, right
graded) of one frame so the change can be judged by looking, before spending
a full render. Standard library + ffmpeg only.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

LOOKS = {
    "clean": "eq=contrast=1.04:saturation=1.06,curves=all='0/0.01 0.5/0.5 1/0.99'",
    "ugc-clean": "eq=brightness=0.02:contrast=1.03:saturation=1.04",
    "warm-film": "colorbalance=rs=0.04:bs=-0.04:rm=0.03:bm=-0.02:rh=0.02:bh=-0.03,"
                 "curves=all='0/0.04 0.25/0.23 0.75/0.78 1/0.97',eq=saturation=0.92",
    "teal-orange": "colorbalance=rs=-0.07:gs=0.01:bs=0.09:rh=0.08:gh=0.02:bh=-0.09,"
                   "curves=all='0/0.02 0.3/0.27 0.7/0.74 1/0.98',vibrance=intensity=0.12",
    "moody": "eq=contrast=1.12:brightness=-0.03:saturation=0.8,"
             "colorbalance=bs=0.05:bm=0.02,curves=all='0/0.03 0.4/0.33 1/0.94'",
    "bleach-bypass": "eq=contrast=1.25:saturation=0.45,curves=all='0/0 0.5/0.47 1/1'",
    "bw-contrast": "hue=s=0,eq=contrast=1.2,curves=all='0/0.02 0.5/0.48 1/0.98'",
    "vintage": "curves=preset=vintage,eq=saturation=0.85,colorbalance=rh=0.03:bs=0.03",
    "night-neon": "eq=contrast=1.1:saturation=1.2,colorbalance=bs=0.08:rs=-0.02:rh=0.06:bh=0.04",
}


def chain(args: argparse.Namespace) -> tuple[str, str | None]:
    parts: list[str] = []
    transforms = None
    if args.stabilize:
        transforms = tempfile.mktemp(suffix=".trf")
        parts.append(f"vidstabtransform=input={transforms}:smoothing=20:zoom=2,unsharp=5:5:0.4")
    if args.denoise:
        parts.append("hqdn3d=2:1.5:3:3")
    if args.look:
        parts.append(LOOKS[args.look])
    if args.lut:
        parts.append(f"lut3d=file='{os.path.abspath(args.lut)}'")
    if args.sharpen:
        parts.append(f"unsharp=5:5:{args.sharpen}")
    if args.vignette:
        parts.append("vignette=PI/5")
    if args.grain:
        parts.append(f"noise=alls={args.grain}:allf=t")
    parts.append("format=yuv420p")
    return ",".join(parts), transforms


def run(cmd: list[str]) -> None:
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"grade: ffmpeg failed:\n{out.stderr[-1500:]}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", nargs="?")
    p.add_argument("-o", "--output")
    p.add_argument("--look", choices=sorted(LOOKS))
    p.add_argument("--lut", help=".cube LUT applied after the look")
    p.add_argument("--stabilize", action="store_true", help="two-pass vidstab (handheld shake)")
    p.add_argument("--denoise", action="store_true")
    p.add_argument("--sharpen", type=float, nargs="?", const=0.6, help="unsharp amount (default 0.6)")
    p.add_argument("--vignette", action="store_true")
    p.add_argument("--grain", type=int, help="film grain strength, 4-10 is subtle")
    p.add_argument("--preview", help="write a before/after PNG instead of rendering")
    p.add_argument("--at", type=float, default=1.0, help="time of the preview frame")
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--list", action="store_true")
    args = p.parse_args()

    if args.list:
        print(json.dumps(LOOKS, indent=1))
        return 0
    if not args.input or not (args.output or args.preview):
        p.error("give an input and -o OUTPUT or --preview PNG")
    vf, transforms = chain(args)
    if transforms:
        run(["ffmpeg", "-hide_banner", "-y", "-i", args.input, "-vf",
             f"vidstabdetect=shakiness=6:accuracy=12:result={transforms}", "-f", "null", "-"])
    if args.preview:
        graph = f"[0:v]split=2[a][b];[b]{vf}[g];[a]format=yuv420p[o];[o][g]hstack=inputs=2,scale='min(1600,iw)':-2"
        run(["ffmpeg", "-hide_banner", "-y", "-ss", str(args.at), "-i", args.input,
             "-filter_complex", graph, "-frames:v", "1", args.preview])
        print(json.dumps({"preview": args.preview, "left": "original", "right": args.look or "graded"}))
    else:
        run(["ffmpeg", "-hide_banner", "-y", "-i", args.input, "-vf", vf, "-c:v", "libx264",
             "-crf", str(args.crf), "-preset", "medium", "-c:a", "copy", "-movflags", "+faststart", args.output])
        print(json.dumps({"output": args.output, "filters": vf}))
    if transforms and os.path.exists(transforms):
        os.remove(transforms)
    return 0


if __name__ == "__main__":
    sys.exit(main())
