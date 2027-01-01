#!/bin/bash
# Render one Remotion composition to an H.264 MP4.
# Usage: scripts/render_remotion.sh <Composition> <out.mp4> [extra remotion args]
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "usage: scripts/render_remotion.sh <Composition> <out.mp4> [remotion args]" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMP="$1"
OUT="$2"
shift 2
mkdir -p "$(dirname "$OUT")"
OUT="$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")"

cd "$ROOT/remotion"
if [ ! -d node_modules/remotion ]; then
  npm install
fi

BROWSER=()
for bin in "${REMOTION_BROWSER_EXECUTABLE:-}" chromium chromium-browser google-chrome google-chrome-stable; do
  [ -n "$bin" ] || continue
  if command -v "$bin" >/dev/null 2>&1; then
    BROWSER=(--browser-executable "$(command -v "$bin")")
    break
  fi
  if [ -x "$bin" ]; then
    BROWSER=(--browser-executable "$bin")
    break
  fi
done
if [ "${#BROWSER[@]}" -eq 0 ]; then
  npx remotion browser ensure
fi

npx remotion render "$COMP" "$OUT" \
  --codec h264 \
  --pixel-format yuv420p \
  "${BROWSER[@]}" \
  "$@"
echo "READY remotion=$OUT"
