"""One TTS pass for the ad. Exits when done so RAM is free for the render."""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/workspace/tts/scripts")
from speech import generate_speech

LINES = [
    "Он ушёл спать.",
    "А ролик пообещал к утру.",
    "Обычно это пять разных работ.",
    "Здесь хватило одной фразы.",
    "Сценарий. Кадры. Голос. Сборка.",
    "Всё это сделал облачный компьютер.",
    "Этот ролик собран так же.",
    "Забери инструкцию и собери своего сотрудника.",
]

OUT = Path("/workspace/ad-reel/audio")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, text in enumerate(LINES, start=1):
        report = generate_speech(
            text,
            voice="eric",
            output_path=str(OUT / f"{i:02d}.wav"),
            language="Russian",
        )
        report["text"] = text
        rows.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    (OUT / "lines.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
