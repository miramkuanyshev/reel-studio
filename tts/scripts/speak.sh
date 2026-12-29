#!/bin/sh
# Run local TTS with the bundled audio libraries on the library path.
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
export LD_LIBRARY_PATH="$ROOT/vendor/libs/root/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export HF_HOME="$ROOT/models"
export HF_HUB_CACHE="$ROOT/models"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
export PYTHONPATH="$ROOT/scripts${PYTHONPATH:+:$PYTHONPATH}"
exec "$ROOT/.venv/bin/python" "$@"
