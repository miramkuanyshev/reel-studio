#!/bin/bash
# Ставит студию: речь Qwen3-TTS, Blender 4.2.16, faster-whisper и Remotion.
# Корень — каталог репозитория, не жёсткий /workspace. STUDIO_ROOT его подменяет.
set -euo pipefail
ROOT="${STUDIO_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$ROOT"

WITH_WHISPER=1
WITH_REMOTION=1
for arg in "$@"; do
  case "$arg" in
    --with-whisper) WITH_WHISPER=1 ;;
    --without-whisper) WITH_WHISPER=0 ;;
    --with-remotion) WITH_REMOTION=1 ;;
    --without-remotion) WITH_REMOTION=0 ;;
    *) echo "неизвестный флаг: $arg" >&2; exit 1 ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 не найден" >&2
  exit 1
fi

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
grep -v -E '^(torch|torchaudio)==' "$ROOT/video-studio/experiment/requirements-tts.txt" > /tmp/tts-reqs.txt
"$PIP" install -r /tmp/tts-reqs.txt
"$PIP" install -r "$ROOT/video-studio/experiment/requirements.txt"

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

if [ "$WITH_WHISPER" = 1 ]; then
  python3 -m venv "$ROOT/whisper/.venv"
  "$ROOT/whisper/.venv/bin/pip" install -U pip
  "$ROOT/whisper/.venv/bin/pip" install -r "$ROOT/whisper/requirements.txt"
  echo "READY whisper=$ROOT/whisper/.venv/bin/python"
fi

if [ "$WITH_REMOTION" = 1 ]; then
  if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    echo "node или npm не найден, Remotion пропущен" >&2
  else
    (cd "$ROOT/remotion" && npm install)
    echo "READY remotion=$ROOT/remotion"
  fi
fi
