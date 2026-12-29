#!/bin/bash
# Ставит ту же студию: речь Qwen3-TTS и Blender 4.2.16 тоже.
set -euo pipefail
ROOT=/workspace
cd "$ROOT"

if ! command -v ffmpeg >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    apt-get update
    apt-get install -y ffmpeg
  else
    echo "ffmpeg не найден и apt-get нет. Поставь ffmpeg и запусти скрипт снова." >&2
    exit 1
  fi
fi

python3 -m venv "$ROOT/tts/.venv"
PIP="$ROOT/tts/.venv/bin/pip"
"$PIP" install -U pip
"$PIP" install torch==2.14.1+cpu torchaudio==2.11.1+cpu --index-url https://download.pytorch.org/whl/cpu
grep -v -E '^(torch|torchaudio)==' "$ROOT/video-studio/zhizn-groka/requirements-tts.txt" > /tmp/tts-reqs.txt
"$PIP" install -r /tmp/tts-reqs.txt
"$PIP" install -r "$ROOT/video-studio/zhizn-groka/requirements.txt"

export HF_HOME="$ROOT/tts/models"
"$ROOT/tts/.venv/bin/huggingface-cli" download Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice
"$ROOT/tts/.venv/bin/huggingface-cli" download Systran/faster-whisper-tiny

mkdir -p "$ROOT/reel-studio/tools"
BLENDER="$ROOT/reel-studio/tools/blender-4.2.16-linux-x64/blender"
if [ ! -x "$BLENDER" ]; then
  TAR="$ROOT/reel-studio/tools/blender-4.2.16-linux-x64.tar.xz"
  curl -L --fail -o "$TAR" https://download.blender.org/release/Blender4.2/blender-4.2.16-linux-x64.tar.xz
  tar -C "$ROOT/reel-studio/tools" -xf "$TAR"
fi

echo "READY ffmpeg=$(ffmpeg -version | head -1)"
echo "READY blender=$BLENDER"
echo "READY model=Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
