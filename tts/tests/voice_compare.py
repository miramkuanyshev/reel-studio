"""Compare every CustomVoice speaker on one line, then speak problem words."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from speech import generate_speech

LINE = "Я Кощей. И поверь мне, сегодня у нас будет очень интересная ночь."
VOICES = [
    "uncle_fu",
    "ryan",
    "serena",
    "vivian",
    "aiden",
    "dylan",
    "eric",
    "ono_anna",
    "sohee",
]
WORDS = ["Кощей", "Подъезд", "мультсериал", "Бессмертный", "Новогодний", "Снегопад"]


def rss_mb():
    for line in open("/proc/self/status", encoding="utf-8"):
        if line.startswith("VmRSS:"):
            return round(int(line.split()[1]) / 1024, 1)
    return None


def main():
    reports = []
    for voice in VOICES:
        report = generate_speech(
            LINE,
            voice=voice,
            output_path=f"output/voice-test/{voice}.wav",
            language="Russian",
        )
        report["rss_after_mb"] = rss_mb()
        reports.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)

    words = []
    for word in WORDS:
        report = generate_speech(
            word,
            voice="uncle_fu",
            output_path=f"output/voice-test/words/{word}.wav",
            language="Russian",
        )
        report["word"] = word
        report["rss_after_mb"] = rss_mb()
        words.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)

    out = Path(__file__).resolve().parents[1] / "output" / "voice-test" / "report.json"
    out.write_text(
        json.dumps({"line": LINE, "voices": reports, "words": words}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("WROTE", out)


if __name__ == "__main__":
    main()
