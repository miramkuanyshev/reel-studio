#!/usr/bin/env python3
"""Word timestamps from faster-whisper.

Writes JSON that skills/ffmpeg-finish/scripts/captions.py already accepts
(segments[].words) and that the Remotion Plates composition can read
({words: [{word, start, end}]}).

    python3 scripts/whisper_timestamps.py --input voice.wav --output words.json
    python3 scripts/whisper_timestamps.py --input voice.wav --output words.json --ass captions.ass --srt captions.srt
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def use_project_venv() -> None:
    venv_root = repo_root() / "whisper" / ".venv"
    venv_python = venv_root / "bin" / "python"
    if not venv_python.exists():
        return
    if Path(sys.prefix).resolve() == venv_root.resolve():
        return
    os.execv(str(venv_python), [str(venv_python), *sys.argv])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="audio or video file")
    parser.add_argument("--output", required=True, help="JSON path")
    parser.add_argument("--language", default="ru")
    parser.add_argument("--model", default="small")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--srt", help="also write an .srt")
    parser.add_argument("--ass", help="also write karaoke .ass for ffmpeg")
    return parser.parse_args()


def load_model(name: str, compute_type: str, cache: Path):
    from faster_whisper import WhisperModel

    return WhisperModel(name, device="cpu", compute_type=compute_type, download_root=str(cache))


def main() -> int:
    use_project_venv()
    args = parse_args()
    cache = Path(os.environ.get("WHISPER_CACHE", repo_root() / "whisper" / "models"))
    cache.mkdir(parents=True, exist_ok=True)
    try:
        model = load_model(args.model, args.compute_type, cache)
        used = args.model
    except Exception as exc:
        if args.model == "base":
            raise
        print(f"model {args.model} failed ({exc}); falling back to base", file=sys.stderr)
        model = load_model("base", args.compute_type, cache)
        used = "base"

    segments, info = model.transcribe(
        args.input,
        language=args.language,
        word_timestamps=True,
        vad_filter=True,
    )
    words: list[dict[str, float | str]] = []
    packed_segments = []
    for segment in segments:
        seg_words = []
        for word in segment.words or []:
            item = {
                "word": word.word.strip(),
                "start": round(float(word.start), 3),
                "end": round(float(word.end), 3),
            }
            if not item["word"]:
                continue
            seg_words.append(item)
            words.append(item)
        packed_segments.append(
            {
                "start": round(float(segment.start), 3),
                "end": round(float(segment.end), 3),
                "text": segment.text.strip(),
                "words": seg_words,
            }
        )
    if not words:
        raise SystemExit("whisper: no words")
    payload = {
        "language": info.language or args.language,
        "model": used,
        "words": words,
        "segments": packed_segments,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    if args.ass or args.srt:
        captions = repo_root() / "skills" / "ffmpeg-finish" / "scripts" / "captions.py"
        ass_path = args.ass or str(output.with_suffix(".ass"))
        command = [
            sys.executable,
            str(captions),
            "--words",
            str(output),
            "--style",
            "karaoke",
            "--width",
            "1080",
            "--height",
            "1920",
            "-o",
            ass_path,
        ]
        if args.srt:
            command.extend(["--srt", args.srt])
        subprocess.check_call(command)
        if not args.ass:
            Path(ass_path).unlink(missing_ok=True)
            Path(ass_path + ".words.json").unlink(missing_ok=True)
    print(json.dumps({"output": str(output), "words": len(words), "model": used}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
