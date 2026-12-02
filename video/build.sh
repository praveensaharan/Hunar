#!/usr/bin/env bash
# The whole Hunar promo, audio first (its lengths set the timeline), then picture, mix and mux.
#   video/build.sh            everything (cached voices/sfx/music are reused)
#   SKIP_AUDIO=1 video/build.sh   picture + mix only
set -euo pipefail
cd "$(dirname "$0")"
PY=../.venv/bin/python
if [ -z "${SKIP_AUDIO:-}" ]; then
  [ -f audio/voices.json ] || $PY audio/tools/voices.py
  $PY audio/tools/tts.py
  $PY make_timeline.py
  $PY audio/tools/sfx.py
  [ -f audio/music.wav ] || $PY audio/tools/music.py
fi
$PY make_timeline.py
$PY render/render.py --manifest
$PY render/render.py --preset medium
$PY render/mix.py
render/mux.sh out/video.mp4 out/mix.wav out/hunar_promo.mp4
