"""One Russian line through the already installed 0.6B model."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from speech import generate_speech

TEXT = (
    "Привет! Меня зовут Кощей. Добро пожаловать в наш новый мультсериал. "
    "Сегодня нас ждёт кое-что интересное!"
)


def main():
    report = generate_speech(
        TEXT,
        voice="Uncle_Fu",
        output_path="output/koschei-ru.wav",
        language="Russian",
    )
    second = generate_speech(
        "Раз.",
        voice="ryan",
        output_path="output/reuse-check.wav",
        language="Russian",
    )
    print(json.dumps({"main": report, "reuse": second}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
