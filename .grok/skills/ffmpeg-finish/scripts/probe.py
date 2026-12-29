#!/usr/bin/env python3
"""Summarise media files as JSON: duration, video size/fps/codec, audio rate/channels.

    python3 tools/probe.py clip1.mp4 clip2.mov vo.wav

Run this on every input before planning an edit: mismatched sizes, frame rates
and sample rates are the usual cause of broken joins and drifting audio.
Standard library + ffprobe only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from typing import Any


def _fps(rate: str | None) -> float | None:
    if not rate or rate in {"0/0", "0"}:
        return None
    try:
        return round(float(Fraction(rate)), 3)
    except (ValueError, ZeroDivisionError):
        return None


def probe(path: str) -> dict[str, Any]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0:
        return {"path": path, "error": out.stderr.strip()[:300]}
    data = json.loads(out.stdout)
    fmt = data.get("format", {})
    info: dict[str, Any] = {
        "path": path,
        "duration": round(float(fmt.get("duration", 0) or 0), 3),
        "container": fmt.get("format_name"),
        "video": None,
        "audio": None,
    }
    for stream in data.get("streams", []):
        kind = stream.get("codec_type")
        if kind == "video" and info["video"] is None and stream.get("disposition", {}).get("attached_pic") != 1:
            rotation = 0
            for side in stream.get("side_data_list", []) or []:
                if "rotation" in side:
                    rotation = int(side["rotation"])
            w, h = stream.get("width"), stream.get("height")
            if rotation in (90, -90, 270, -270):
                w, h = h, w
            info["video"] = {
                "width": w,
                "height": h,
                "fps": _fps(stream.get("avg_frame_rate")) or _fps(stream.get("r_frame_rate")),
                "codec": stream.get("codec_name"),
                "pix_fmt": stream.get("pix_fmt"),
                "rotation": rotation,
                "aspect": f"{w}:{h}" if w and h else None,
            }
        elif kind == "audio" and info["audio"] is None:
            info["audio"] = {
                "codec": stream.get("codec_name"),
                "sample_rate": int(stream.get("sample_rate", 0) or 0),
                "channels": stream.get("channels"),
            }
    return info


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip())
        return 64
    results = [probe(path) for path in argv]
    print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    return 1 if any("error" in r for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
