#!/usr/bin/env python3
"""Render an edit decision list (EDL, JSON) to a finished video with ONE ffmpeg pass.

    python3 tools/render_edl.py edit.json            # render
    python3 tools/render_edl.py edit.json --dry-run  # print the ffmpeg command only

Why one pass: every re-encode costs quality, and a single filter graph keeps
audio and video in sync by construction. The exact command is also written to
<output>.cmd.txt so any render can be reproduced or hand-tuned.

EDL shape (paths are relative to the EDL file; see examples/edl.example.json):

{
  "output": {"path": "out/final.mp4", "width": 1080, "height": 1920, "fps": 30,
             "crf": 18, "audio_bitrate": "192k"},
  "fit": "cover",                      # cover | contain | blur  (how sources fill the frame)
  "clips": [
    {"src": "a.mp4", "in": 1.0, "out": 4.5},                        # trim
    {"src": "b.mp4", "in": 0, "out": 6, "speed": 2.0, "mute": true}, # 2x, silent
    {"image": "still.png", "duration": 3, "motion": "zoom-in",       # Ken Burns still
     "transition": {"type": "fade", "duration": 0.5}}                # transition INTO this clip
  ],
  "audio": {
    "clip_audio_volume": 1.0,
    "voiceover": {"src": "vo.wav", "start": 0.3, "volume": 1.0},
    "music": {"src": "bed.mp3", "start": 0, "volume": 0.3, "duck": true,
              "fade_in": 0.5, "fade_out": 2.0},
    "loudness": -14                    # integrated LUFS target (-14 social, -16 podcasts/YouTube-safe)
  },
  "captions": "captions.ass",          # burned in (from tools/captions.py)
  "overlays": [{"src": "logo.png", "position": "top-right", "width": 160, "margin": 48,
                "start": 0, "end": null}]
}

Transitions: any ffmpeg xfade name (fade, fadeblack, fadewhite, dissolve, wipeleft,
wiperight, slideup, slidedown, circleopen, smoothleft, ...). No transition = hard cut.
Standard library + ffmpeg only.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

POSITIONS = {
    "top-left": ("{m}", "{m}"),
    "top-right": ("W-w-{m}", "{m}"),
    "bottom-left": ("{m}", "H-h-{m}"),
    "bottom-right": ("W-w-{m}", "H-h-{m}"),
    "center": ("(W-w)/2", "(H-h)/2"),
    "top-center": ("(W-w)/2", "{m}"),
    "bottom-center": ("(W-w)/2", "H-h-{m}"),
}


class EdlError(ValueError):
    pass


def _num(value: Any, name: str, *, minimum: float | None = None) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise EdlError(f"{name} must be a number") from exc
    if minimum is not None and number < minimum:
        raise EdlError(f"{name} must be >= {minimum}")
    return number


def _atempo_chain(speed: float) -> str:
    """atempo accepts 0.5..2.0 per stage; chain stages for larger changes."""
    stages = []
    remaining = speed
    while remaining > 2.0:
        stages.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        stages.append("atempo=0.5")
        remaining /= 0.5
    stages.append(f"atempo={remaining:.6f}")
    return ",".join(stages)


def _has_audio(path: str) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
        capture_output=True,
        text=True,
    )
    return bool(out.stdout.strip())


def _duration(path: str) -> float | None:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True,
        text=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def _escape_filter_path(path: str) -> str:
    # ffmpeg filter args: escape backslash, colon and quote.
    return path.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def build(edl: dict[str, Any], base: Path) -> tuple[list[str], float, Path]:
    out_cfg = edl.get("output") or {}
    width = int(out_cfg.get("width", 1080))
    height = int(out_cfg.get("height", 1920))
    fps = _num(out_cfg.get("fps", 30), "output.fps", minimum=1)
    if width % 2 or height % 2:
        raise EdlError("output width and height must be even")
    out_path = (base / out_cfg.get("path", "out/final.mp4")).resolve()
    fit = edl.get("fit", "cover")
    if fit not in {"cover", "contain", "blur"}:
        raise EdlError("fit must be cover, contain or blur")
    clips = edl.get("clips") or []
    if not clips:
        raise EdlError("clips is empty")
    audio_cfg = edl.get("audio") or {}
    clip_volume = _num(audio_cfg.get("clip_audio_volume", 1.0), "audio.clip_audio_volume", minimum=0)

    inputs: list[str] = []
    graph: list[str] = []
    n_inputs = 0

    def add_input(args: list[str]) -> int:
        nonlocal n_inputs
        inputs.extend(args)
        n_inputs += 1
        return n_inputs - 1

    if fit == "cover":
        fit_chain = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    elif fit == "contain":
        fit_chain = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
        )
    else:
        fit_chain = None  # built per clip (needs split)

    segments: list[tuple[str, str, float, dict[str, Any] | None]] = []
    for i, clip in enumerate(clips):
        label = f"clip {i + 1}"
        transition = clip.get("transition") if i > 0 else None
        if "image" in clip:
            src = str((base / clip["image"]).resolve())
            if not os.path.exists(src):
                raise EdlError(f"{label}: missing image {src}")
            dur = _num(clip.get("duration"), f"{label}.duration", minimum=0.1)
            idx = add_input(["-loop", "1", "-framerate", f"{fps:g}", "-t", f"{dur:.3f}", "-i", src])
            frames = max(int(round(dur * fps)), 1)
            motion = clip.get("motion", "none")
            pre = f"[{idx}:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,crop={width * 2}:{height * 2}"
            if motion == "zoom-in":
                zoom = f"zoompan=z='1+0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={fps:g}"
            elif motion == "zoom-out":
                zoom = f"zoompan=z='1.12-0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={fps:g}"
            elif motion in {"none", None}:
                zoom = f"scale={width}:{height}"
            else:
                raise EdlError(f"{label}: motion must be zoom-in, zoom-out or none")
            graph.append(f"{pre},{zoom},fps={fps:g},format=yuv420p,setsar=1,settb=AVTB[v{i}]")
            graph.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS[a{i}]")
            segments.append((f"[v{i}]", f"[a{i}]", dur, transition))
            continue

        src = str((base / clip["src"]).resolve())
        if not os.path.exists(src):
            raise EdlError(f"{label}: missing source {src}")
        t_in = _num(clip.get("in", 0), f"{label}.in", minimum=0)
        t_out = _num(clip.get("out"), f"{label}.out")
        if t_out <= t_in:
            raise EdlError(f"{label}: out must be after in")
        src_len = _duration(src)
        if src_len is not None and t_out > src_len + 0.05:
            raise EdlError(f"{label}: out {t_out:g}s is past the end of {clip['src']} ({src_len:.2f}s)")
        speed = _num(clip.get("speed", 1.0), f"{label}.speed", minimum=0.1)
        src_dur = t_out - t_in
        dur = src_dur / speed
        idx = add_input(["-ss", f"{t_in:.3f}", "-t", f"{src_dur:.3f}", "-i", src])
        vchain = f"[{idx}:v]setpts=(PTS-STARTPTS)/{speed:g}"
        if fit == "blur":
            graph.append(f"{vchain},split=2[bg{i}][fg{i}]")
            graph.append(
                f"[bg{i}]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=24:2[bgb{i}]"
            )
            graph.append(f"[fg{i}]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs{i}]")
            graph.append(
                f"[bgb{i}][fgs{i}]overlay=(W-w)/2:(H-h)/2,fps={fps:g},format=yuv420p,setsar=1,settb=AVTB[v{i}]"
            )
        else:
            graph.append(f"{vchain},{fit_chain},fps={fps:g},format=yuv420p,setsar=1,settb=AVTB[v{i}]")
        if not clip.get("mute") and _has_audio(src):
            achain = f"[{idx}:a]asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
            if speed != 1.0:
                achain += "," + _atempo_chain(speed)
            achain += f",volume={clip_volume:g},apad,atrim=0:{dur:.3f}[a{i}]"
            graph.append(achain)
        else:
            graph.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur:.3f},asetpts=PTS-STARTPTS[a{i}]")
        segments.append((f"[v{i}]", f"[a{i}]", dur, transition))

    # Join: xfade/acrossfade where a transition is set, concat otherwise.
    cur_v, cur_a, total, _ = segments[0]
    for j, (v, a, dur, transition) in enumerate(segments[1:], start=1):
        if transition:
            t_type = str(transition.get("type", "fade"))
            t_dur = _num(transition.get("duration", 0.5), f"clip {j + 1}.transition.duration", minimum=0.04)
            if t_dur >= min(total, dur):
                raise EdlError(f"clip {j + 1}: transition longer than a neighbouring clip")
            offset = total - t_dur
            graph.append(f"{cur_v}{v}xfade=transition={t_type}:duration={t_dur:.3f}:offset={offset:.3f}[jv{j}]")
            graph.append(f"{cur_a}{a}acrossfade=d={t_dur:.3f}[ja{j}]")
            total = total + dur - t_dur
        else:
            graph.append(f"{cur_v}{cur_a}{v}{a}concat=n=2:v=1:a=1[jv{j}][ja{j}]")
            total = total + dur
        cur_v, cur_a = f"[jv{j}]", f"[ja{j}]"

    # Overlays (logos, stickers, lower-thirds rendered as PNG).
    for k, ov in enumerate(edl.get("overlays") or []):
        src = str((base / ov["src"]).resolve())
        if not os.path.exists(src):
            raise EdlError(f"overlay {k + 1}: missing {src}")
        idx = add_input(["-loop", "1", "-t", f"{total:.3f}", "-i", src])
        ow = int(ov.get("width", 160))
        margin = int(ov.get("margin", 48))
        pos = POSITIONS.get(ov.get("position", "top-right"))
        if pos is None:
            raise EdlError(f"overlay {k + 1}: position must be one of {', '.join(POSITIONS)}")
        x, y = (p.format(m=margin) for p in pos)
        start = _num(ov.get("start", 0), "overlay.start", minimum=0)
        end = ov.get("end")
        enable = f"between(t,{start:.3f},{_num(end, 'overlay.end'):.3f})" if end is not None else f"gte(t,{start:.3f})"
        graph.append(f"[{idx}:v]scale={ow}:-1,format=rgba[ov{k}]")
        graph.append(f"{cur_v}[ov{k}]overlay={x}:{y}:enable='{enable}':shortest=1[ovo{k}]")
        cur_v = f"[ovo{k}]"

    captions = edl.get("captions")
    if captions:
        cap = str((base / captions).resolve())
        if not os.path.exists(cap):
            raise EdlError(f"missing captions file {cap}")
        graph.append(f"{cur_v}ass='{_escape_filter_path(cap)}'[vcap]")
        cur_v = "[vcap]"

    # Audio: clip bed + voiceover + (ducked) music, then loudness.
    mix_inputs = [cur_a]
    vo_cfg = audio_cfg.get("voiceover")
    vo_sidechain = None
    if vo_cfg:
        src = str((base / vo_cfg["src"]).resolve())
        if not os.path.exists(src):
            raise EdlError(f"missing voiceover {src}")
        idx = add_input(["-i", src])
        delay = int(_num(vo_cfg.get("start", 0), "voiceover.start", minimum=0) * 1000)
        vol = _num(vo_cfg.get("volume", 1.0), "voiceover.volume", minimum=0)
        graph.append(
            f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"adelay={delay}|{delay},volume={vol:g},apad,atrim=0:{total:.3f},asplit=2[vo][vosc]"
        )
        mix_inputs.append("[vo]")
        vo_sidechain = "[vosc]"
    music_cfg = audio_cfg.get("music")
    if music_cfg:
        src = str((base / music_cfg["src"]).resolve())
        if not os.path.exists(src):
            raise EdlError(f"missing music {src}")
        idx = add_input(["-stream_loop", "-1", "-i", src]) if music_cfg.get("loop") else add_input(["-i", src])
        delay = int(_num(music_cfg.get("start", 0), "music.start", minimum=0) * 1000)
        vol = _num(music_cfg.get("volume", 0.3), "music.volume", minimum=0)
        fade_in = _num(music_cfg.get("fade_in", 0), "music.fade_in", minimum=0)
        fade_out = _num(music_cfg.get("fade_out", 2.0), "music.fade_out", minimum=0)
        chain = (
            f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"adelay={delay}|{delay},volume={vol:g},apad,atrim=0:{total:.3f}"
        )
        if fade_in:
            chain += f",afade=t=in:st={delay / 1000:.3f}:d={fade_in:.3f}"
        if fade_out:
            chain += f",afade=t=out:st={max(total - fade_out, 0):.3f}:d={fade_out:.3f}"
        if music_cfg.get("duck", True) and vo_sidechain:
            graph.append(chain + "[mus]")
            graph.append(f"[mus]{vo_sidechain}sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[musd]")
            mix_inputs.append("[musd]")
        else:
            graph.append(chain + "[musd]")
            mix_inputs.append("[musd]")
            if vo_sidechain:
                graph.append(f"{vo_sidechain}anullsink")
    elif vo_sidechain:
        graph.append(f"{vo_sidechain}anullsink")

    loudness = _num(audio_cfg.get("loudness", -14), "audio.loudness")
    if len(mix_inputs) > 1:
        graph.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0[mix]")
        mixed = "[mix]"
    else:
        mixed = cur_a
    graph.append(f"{mixed}loudnorm=I={loudness:g}:TP=-1.5:LRA=11,aresample=48000[aout]")

    crf = int(out_cfg.get("crf", 18))
    cmd = [
        "ffmpeg", "-hide_banner", "-y", *inputs,
        "-filter_complex", ";\n".join(graph),
        "-map", cur_v, "-map", "[aout]",
        "-t", f"{total:.3f}", "-r", f"{fps:g}",
        "-c:v", "libx264", "-preset", str(out_cfg.get("preset", "medium")), "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", str(out_cfg.get("audio_bitrate", "192k")),
        "-ar", "48000", "-movflags", "+faststart", str(out_path),
    ]
    return cmd, total, out_path


def main(argv: list[str]) -> int:
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__.strip())
        return 64
    edl_path = Path(argv[0]).resolve()
    dry_run = "--dry-run" in argv
    try:
        edl = json.loads(edl_path.read_text())
        cmd, total, out_path = build(edl, edl_path.parent)
    except (EdlError, KeyError, json.JSONDecodeError) as exc:
        print(f"render_edl: {exc}", file=sys.stderr)
        return 2
    printable = " ".join(shlex.quote(part) for part in cmd)
    if dry_run:
        print(printable)
        print(f"# duration {total:.3f}s", file=sys.stderr)
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Path(str(out_path) + ".cmd.txt").write_text(printable + "\n")
    print(f"render_edl: rendering {total:.2f}s -> {out_path}", file=sys.stderr)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:], file=sys.stderr)
        return 1
    print(json.dumps({"output": str(out_path), "duration": round(total, 3)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
