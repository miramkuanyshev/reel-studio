#!/usr/bin/env python3
"""Create an empty local video project. Nothing is rendered."""
from __future__ import annotations

import json
import sys
from pathlib import Path

BRIEF = """# Бриф

- Что это:
- Для кого:
- Что человек должен почувствовать, потом сделать:
- Формат: 9:16, 1080x1920, 30 fps
- Длина:
- Что уже есть (кадры, голос, музыка):
- Чего нельзя: платные API, чужие лица без согласия, неподтверждённые обещания
"""

STYLE = {
    "name": "untitled",
    "aspect": "9:16",
    "size": [1080, 1920],
    "fps": 30,
    "palette": {"ink": "#14110e", "paper": "#f4efe4", "accent": "#c4552a"},
    "fonts": ["DejaVu Sans"],
    "safe": {"top": 220, "bottom": 420, "side": 80},
    "motion": "ease-out, one idea per shot, no logo splash",
}

CHARACTERS = {"characters": []}
SHOTS = {"duration": 0, "shots": []}


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: new_project.py <folder>")
        return 64
    root = Path(argv[0])
    for name in ("assets", "prompts", "out"):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "brief.md").write_text(BRIEF)
    (root / "style.json").write_text(json.dumps(STYLE, indent=2, ensure_ascii=False) + "\n")
    (root / "characters.json").write_text(json.dumps(CHARACTERS, indent=2, ensure_ascii=False) + "\n")
    (root / "shots.json").write_text(json.dumps(SHOTS, indent=2, ensure_ascii=False) + "\n")
    (root / "log.md").write_text("# Журнал\n\n- проект создан\n")
    print(root.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
