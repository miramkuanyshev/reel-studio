#!/usr/bin/env python3
"""Check style.json, characters.json and shots.json before any render."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def fail(errors: list[str]) -> int:
    print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: validate_bible.py <project>")
        return 64
    root = Path(argv[0])
    errors: list[str] = []
    try:
        style = json.loads((root / "style.json").read_text())
        cast = json.loads((root / "characters.json").read_text())
        board = json.loads((root / "shots.json").read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return fail([str(exc)])

    palette = style.get("palette") or {}
    if not 2 <= len(palette) <= 5:
        errors.append("palette must have 2 to 5 named colours")
    for name, colour in palette.items():
        if not (isinstance(colour, str) and len(colour) == 7 and colour.startswith("#")):
            errors.append(f"palette.{name} must be #rrggbb")
    if len(style.get("fonts") or []) > 2:
        errors.append("at most two font families")
    if style.get("aspect") not in {"9:16", "16:9", "1:1"}:
        errors.append("aspect must be 9:16, 16:9 or 1:1")

    seen = set()
    for person in cast.get("characters") or []:
        if not person.get("name") or not person.get("look"):
            errors.append("every character needs name and look")
        if person.get("name") in seen:
            errors.append(f"duplicate character {person.get('name')}")
        seen.add(person.get("name"))

    shots = board.get("shots") or []
    if not shots:
        errors.append("shots.json has no shots")
    cursor = 0.0
    for shot in shots:
        start, end = shot.get("start"), shot.get("end")
        if not all(isinstance(n, (int, float)) for n in (start, end)) or end <= start:
            errors.append(f"{shot.get('id')}: bad start/end")
            continue
        if abs(start - cursor) > 0.05:
            errors.append(f"{shot.get('id')}: gap or overlap at {start} (expected {cursor})")
        if not shot.get("action") or not shot.get("camera"):
            errors.append(f"{shot.get('id')}: needs action and camera")
        cursor = float(end)
    expected = float(board.get("duration") or 0)
    if shots and abs(cursor - expected) > 0.05:
        errors.append(f"shots end at {cursor:.2f}s, duration says {expected:.2f}s")
    return fail(errors)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
