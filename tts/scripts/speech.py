"""Local Qwen3-TTS. The model stays in memory after the first call."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_LIBS = ROOT / "vendor" / "libs" / "root" / "usr" / "lib" / "x86_64-linux-gnu"
if _LIBS.is_dir():
    prev = os.environ.get("LD_LIBRARY_PATH", "")
    lib = str(_LIBS)
    if lib not in prev.split(":"):
        os.environ["LD_LIBRARY_PATH"] = f"{lib}:{prev}" if prev else lib

os.environ.setdefault("HF_HOME", str(ROOT / "models"))
os.environ.setdefault("HF_HUB_CACHE", str(ROOT / "models"))
os.environ.setdefault("OMP_NUM_THREADS", "2")

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
DEFAULT_VOICE = "Uncle_Fu"
DEFAULT_LANGUAGE = "Russian"

_lock = threading.Lock()
_model = None
_load_seconds = None


class SpeechError(RuntimeError):
    pass


def _import_stack():
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    return sf, torch, Qwen3TTSModel


def load_model():
    """Load weights once. Later calls return the same object."""
    global _model, _load_seconds
    if _model is not None:
        return _model
    with _lock:
        if _model is not None:
            return _model
        sf, torch, Qwen3TTSModel = _import_stack()
        started = time.perf_counter()
        try:
            _model = Qwen3TTSModel.from_pretrained(
                MODEL_ID,
                device_map="cpu",
                dtype=torch.bfloat16,
                attn_implementation="eager",
            )
        except Exception as exc:
            raise SpeechError(f"Не удалось загрузить {MODEL_ID}: {exc}") from exc
        _load_seconds = time.perf_counter() - started
        _ = sf  # soundfile must import before the first write
        return _model


def supported_voices():
    model = load_model()
    getter = getattr(model.model, "get_supported_speakers", None)
    if callable(getter):
        return list(getter())
    return []


def generate_speech(text, voice=DEFAULT_VOICE, output_path="output/speech.wav", language=DEFAULT_LANGUAGE, instruct=None):
    """Synthesize one line to a WAV file. Returns the output path."""
    if not isinstance(text, str) or not text.strip():
        raise SpeechError("Текст пустой.")
    out = Path(output_path)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    model = load_model()
    voices = supported_voices()
    if voices:
        by_lower = {name.lower(): name for name in voices}
        resolved = by_lower.get(voice.lower())
        if resolved is None:
            raise SpeechError(f"Голос {voice!r} не найден. Доступны: {', '.join(voices)}")
        voice = resolved

    kwargs = {}
    if instruct:
        kwargs["instruct"] = instruct
    started = time.perf_counter()
    try:
        wavs, sample_rate = model.generate_custom_voice(
            text=text.strip(),
            speaker=voice,
            language=language,
            non_streaming_mode=True,
            **kwargs,
        )
    except Exception as exc:
        raise SpeechError(f"Генерация не удалась: {exc}") from exc
    elapsed = time.perf_counter() - started
    if not wavs or wavs[0] is None or len(wavs[0]) == 0:
        raise SpeechError("Модель вернула пустое аудио.")

    import soundfile as sf

    audio = wavs[0]
    sf.write(str(out), audio, sample_rate)
    duration = len(audio) / float(sample_rate)
    rss_kb = 0
    try:
        for line in open("/proc/self/status", encoding="utf-8"):
            if line.startswith("VmRSS:"):
                rss_kb = int(line.split()[1])
                break
    except OSError:
        rss_kb = 0
    return {
        "path": str(out),
        "voice": voice,
        "language": language,
        "sample_rate": int(sample_rate),
        "audio_seconds": round(duration, 3),
        "generate_seconds": round(elapsed, 3),
        "load_seconds": None if _load_seconds is None else round(_load_seconds, 3),
        "realtime_factor": round(elapsed / duration, 3) if duration else None,
        "rss_mb": round(rss_kb / 1024, 1),
    }


def generate_batch(lines, voice=DEFAULT_VOICE, output_dir="output", language=DEFAULT_LANGUAGE):
    """Synthesize several lines. One failure does not stop the rest."""
    if isinstance(lines, str):
        lines = [lines]
    folder = Path(output_dir)
    if not folder.is_absolute():
        folder = ROOT / folder
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for index, text in enumerate(lines, start=1):
        target = folder / f"{index:03d}.wav"
        try:
            results.append(generate_speech(text, voice=voice, output_path=target, language=language))
        except SpeechError as exc:
            results.append({"path": str(target), "error": str(exc), "text": text})
    return results
