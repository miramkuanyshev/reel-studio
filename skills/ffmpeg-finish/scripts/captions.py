#!/usr/bin/env python3
"""Build burned-in caption files (.ass, optionally .srt) for social video.

Word timings come from, best first:
  --words whisper.json       word timestamps from Whisper / faster-whisper / any
                             [{"word","start","end"}] list  (exact)
  --script vo.txt --audio vo.wav   the script, spread over the speech the audio
                             actually contains (silences found with ffmpeg)  (close)
  --script vo.txt --duration 30    the script spread evenly over N seconds  (rough)

    python3 tools/captions.py --words words.json --style karaoke -o captions.ass
    python3 tools/captions.py --script vo.txt --audio vo.wav --offset 0.3 -o captions.ass --srt captions.srt

Styles: bold (white, heavy outline), karaoke (active word highlighted),
boxed (text on a dark box), minimal (small, clean). Lines are 1-3 words by
default, broken at punctuation, never shorter than 0.35 s on screen.
Also writes <output>.words.json with the timings used, so they can be checked
and corrected. Standard library + ffmpeg only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

STYLES = {
    # name: (primary, outline colour, back colour, border style, outline, shadow, bold, size factor, margin factor)
    "bold": ("&H00FFFFFF", "&H00000000", "&H64000000", 1, 6, 0, -1, 0.052, 0.20),
    "karaoke": ("&H00FFFFFF", "&H00000000", "&H64000000", 1, 6, 0, -1, 0.052, 0.20),
    "boxed": ("&H00FFFFFF", "&H99000000", "&H99000000", 3, 14, 0, -1, 0.042, 0.18),
    "minimal": ("&H00FFFFFF", "&H40000000", "&H00000000", 1, 2, 1, 0, 0.036, 0.08),
}
HIGHLIGHT = "&H0000D7FF"  # ASS is BGR: this is warm yellow (#FFD700)


def load_words(path: str) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text())
    words: list[dict[str, Any]] = []
    if isinstance(data, dict) and "segments" in data:
        for seg in data["segments"]:
            for w in seg.get("words") or []:
                words.append({"word": w.get("word", "").strip(), "start": float(w["start"]), "end": float(w["end"])})
    elif isinstance(data, list):
        for w in data:
            words.append({"word": str(w["word"]).strip(), "start": float(w["start"]), "end": float(w["end"])})
    else:
        raise SystemExit("captions: --words must be Whisper JSON (segments[].words) or a [{word,start,end}] list")
    return [w for w in words if w["word"]]


def speech_spans(audio: str, noise_db: int = -35, min_silence: float = 0.25) -> tuple[list[tuple[float, float]], float]:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", audio],
        capture_output=True, text=True,
    )
    duration = float(probe.stdout.strip() or 0)
    run = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", audio, "-af",
         f"silencedetect=noise={noise_db}dB:d={min_silence}", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    silences: list[list[float]] = []
    for line in run.stderr.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            silences.append([float(m.group(1)), duration])
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and silences:
            silences[-1][1] = float(m.group(1))
    spans: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in silences:
        if start - cursor > 0.05:
            spans.append((cursor, start))
        cursor = end
    if duration - cursor > 0.05:
        spans.append((cursor, duration))
    return spans or [(0.0, duration)], duration


def _weights(tokens: list[str]) -> list[int]:
    # spoken length ~ letters + a beat per word; punctuation adds a small pause
    return [max(len(re.sub(r"\W", "", t)), 1) + 1 + (2 if re.search(r"[.!?;:,]$", t) else 0) for t in tokens]


def spread(tokens: list[str], spans: list[tuple[float, float]]) -> list[dict[str, Any]]:
    """Place the script on the speech spans.

    Pauses in speech usually fall at punctuation, so each gap between spans is
    matched to the script break (after . ! ? ; : or ,) whose share of the text
    is closest to the share of speech time before the gap. Inside a span,
    words get time in proportion to their length.
    """
    weights = _weights(tokens)
    total_weight = sum(weights)
    span_time = [e - s for s, e in spans]
    total_time = sum(span_time) or 1.0
    cum_weight = [0]
    for w in weights:
        cum_weight.append(cum_weight[-1] + w)
    breaks = [i + 1 for i, t in enumerate(tokens[:-1]) if re.search(r"[.!?;:,]$", t)]
    cuts = [0]
    elapsed = 0.0
    for k in range(len(spans) - 1):
        elapsed += span_time[k]
        target = elapsed / total_time * total_weight
        remaining_spans = len(spans) - 1 - k
        pool = [b for b in breaks if b > cuts[-1] and b <= len(tokens) - remaining_spans] or [
            b for b in range(cuts[-1] + 1, len(tokens) - remaining_spans + 1)
        ]
        if not pool:
            cuts.append(cuts[-1])
            continue
        cuts.append(min(pool, key=lambda b: abs(cum_weight[b] - target)))
    cuts.append(len(tokens))
    words: list[dict[str, Any]] = []
    for k, (start, end) in enumerate(spans):
        chunk = list(range(cuts[k], cuts[k + 1]))
        if not chunk:
            continue
        chunk_weight = sum(weights[i] for i in chunk)
        cursor = start
        for i in chunk:
            dur = (end - start) * weights[i] / chunk_weight
            words.append({"word": tokens[i], "start": round(cursor, 3), "end": round(cursor + dur, 3)})
            cursor += dur
    return words


def group(words: list[dict[str, Any]], max_words: int, max_chars: int) -> list[list[dict[str, Any]]]:
    lines: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for w in words:
        text = " ".join(x["word"] for x in current + [w])
        if current and (len(current) >= max_words or len(text) > max_chars or w["start"] - current[-1]["end"] > 0.6):
            lines.append(current)
            current = []
        current.append(w)
        if re.search(r"[.!?,;:]$", w["word"]):
            lines.append(current)
            current = []
    if current:
        lines.append(current)
    return lines


def ts(seconds: float, srt: bool = False) -> str:
    seconds = max(seconds, 0)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if srt:
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}"
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def build_ass(lines, style: str, width: int, height: int, font: str, upper: bool) -> str:
    primary, outline_c, back_c, border, outline, shadow, bold, size_f, margin_f = STYLES[style]
    size = round(height * size_f) if height >= width else round(height * size_f * 1.3)
    margin_v = round(height * margin_f)
    out = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Main,{font},{size},{primary},{HIGHLIGHT},{outline_c},{back_c},{bold},0,0,0,100,100,0,0,"
        f"{border},{outline},{shadow},2,{round(width * 0.08)},{round(width * 0.08)},{margin_v},1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for i, line in enumerate(lines):
        start = line[0]["start"]
        end = max(line[-1]["end"], start + 0.35)
        if i + 1 < len(lines):
            end = min(end, lines[i + 1][0]["start"])
        words = [ass_escape(w["word"].upper() if upper else w["word"]) for w in line]
        if style == "karaoke":
            # one event per word: the whole line, with the spoken word highlighted
            for j, w in enumerate(line):
                w_start = w["start"] if j else start
                w_end = line[j + 1]["start"] if j + 1 < len(line) else end
                text = " ".join(
                    f"{{\\c{HIGHLIGHT}\\fscx108\\fscy108}}{t}{{\\r}}" if k == j else t for k, t in enumerate(words)
                )
                out.append(f"Dialogue: 0,{ts(w_start)},{ts(max(w_end, w_start + 0.05))},Main,,0,0,0,,{text}")
        else:
            out.append(f"Dialogue: 0,{ts(start)},{ts(end)},Main,,0,0,0,,{' '.join(words)}")
    return "\n".join(out) + "\n"


def build_srt(lines) -> str:
    blocks = []
    for i, line in enumerate(lines, 1):
        start, end = line[0]["start"], max(line[-1]["end"], line[0]["start"] + 0.35)
        blocks.append(f"{i}\n{ts(start, True)} --> {ts(end, True)}\n{' '.join(w['word'] for w in line)}\n")
    return "\n".join(blocks)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--words", help="Whisper JSON or [{word,start,end}]")
    src.add_argument("--script", help="plain-text script (what is said, in order)")
    p.add_argument("--audio", help="voiceover audio, to place the script on real speech")
    p.add_argument("--duration", type=float, help="seconds to spread the script over (no audio)")
    p.add_argument("--offset", type=float, default=0.0, help="shift every caption (e.g. VO start in the edit)")
    p.add_argument("--style", choices=sorted(STYLES), default="bold")
    p.add_argument("--width", type=int, default=1080)
    p.add_argument("--height", type=int, default=1920)
    p.add_argument("--font", default="DejaVu Sans")
    p.add_argument("--max-words", type=int, default=3)
    p.add_argument("--max-chars", type=int, default=20)
    p.add_argument("--upper", action="store_true", help="UPPERCASE captions")
    p.add_argument("-o", "--output", required=True, help="output .ass")
    p.add_argument("--srt", help="also write an .srt (for platforms that take sidecar captions)")
    args = p.parse_args()

    if args.words:
        words = load_words(args.words)
    else:
        tokens = Path(args.script).read_text().split()
        if not tokens:
            raise SystemExit("captions: the script is empty")
        if args.audio:
            spans, _ = speech_spans(args.audio)
        elif args.duration:
            spans = [(0.0, args.duration)]
        else:
            raise SystemExit("captions: --script needs --audio or --duration")
        words = spread(tokens, spans)
    for w in words:
        w["start"] = round(w["start"] + args.offset, 3)
        w["end"] = round(w["end"] + args.offset, 3)
    lines = group(words, args.max_words, args.max_chars)
    Path(args.output).write_text(build_ass(lines, args.style, args.width, args.height, args.font, args.upper))
    Path(args.output + ".words.json").write_text(json.dumps(words, indent=1))
    if args.srt:
        Path(args.srt).write_text(build_srt(lines))
    print(json.dumps({"output": args.output, "lines": len(lines), "words": len(words),
                      "first": words[0]["start"], "last": words[-1]["end"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
