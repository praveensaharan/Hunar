#!/usr/bin/env bash
# The 65 s social cut, in both shapes: audio first (its lengths set the timeline), then one mix and two pictures.
#   video/social/build.sh             everything (cached voices, SFX and music are reused)
#   SKIP_AUDIO=1 video/social/build.sh   pictures + mix only
#   ONLY=land|port video/social/build.sh one shape
# Out: out/hunar_social_16x9.mp4 (1920x1080, the X timeline) and out/hunar_social_9x16.mp4 (1080x1920).
set -euo pipefail
cd "$(dirname "$0")"
export FILM_DIR="$PWD"
V=..
PY=../../.venv/bin/python
if [ -z "${SKIP_AUDIO:-}" ]; then
  $PY $V/audio/tools/tts.py
  $PY $V/make_timeline.py
  $PY $V/audio/tools/sfx.py
  [ -f audio/raw/music_4120.mp3 ] || $PY $V/audio/tools/music.py --seed 4120
fi
$PY $V/make_timeline.py
$PY audio/make_chop.py
$PY audio/edit_music.py
for shape in land port; do
  [ -n "${ONLY:-}" ] && [ "$ONLY" != "$shape" ] && continue
  if [ $shape = land ]; then size=1920x1080; name=16x9; else size=1080x1920; name=9x16; fi
  FILM_SIZE=$size $PY $V/render/render.py --manifest --manifest-out out/manifest.json
  FILM_SIZE=$size $PY $V/render/render.py --preset medium --out out/video_$name.mp4
  [ -f out/mix.wav ] && [ out/mix.wav -nt audio/plan.json ] && [ out/mix.wav -nt out/manifest.json ] || $PY $V/render/mix.py
  $V/render/mux.sh out/video_$name.mp4 out/mix.wav out/hunar_social_$name.mp4
done
