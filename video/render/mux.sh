#!/usr/bin/env bash
# Mux video/out/video.mp4 + video/out/mix.wav -> video/out/hunar_promo.mp4, then verify (from takumi-no-koe).
#   film/render/mux.sh [VIDEO] [AUDIO] [OUT] [EXPECT_FRAMES]
# EXPECT_FRAMES defaults to round(duration*60) from film/out/manifest.json (MANIFEST=... to override);
# the -t guard and the duration check use EXPECT_FRAMES/60.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUTD="$(cd "${FILM_DIR:-$HERE/..}/out" && pwd)"
V="${1:-$OUTD/video.mp4}"
A="${2:-$OUTD/mix.wav}"
O="${3:-$OUTD/hunar_promo.mp4}"
MANIFEST="${MANIFEST:-$OUTD/manifest.json}"
if [ -n "${4:-}" ]; then N="$4"; else
  [ -f "$MANIFEST" ] || { echo "ERROR: no $MANIFEST and no EXPECT_FRAMES given" >&2; exit 1; }
  N=$(python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print(round(float(m['duration'])*int(m.get('fps',60))))" "$MANIFEST")
fi
DUR=$(echo "$N / 60" | bc -l)
echo "expect $N frames = $(printf %.3f "$DUR") s  ($V + $A -> $O)"
vframes=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$V")
[ "$vframes" == "$N" ] || { echo "ERROR: $V has $vframes frames, manifest expects $N (stale video or manifest?)" >&2; exit 1; }
adur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$A")
awk -v a="$adur" -v d="$DUR" 'BEGIN{exit !(a > d - 0.01)}' || { echo "ERROR: $A is ${adur}s, shorter than ${DUR}s" >&2; exit 1; }
for f in "$V" "$A"; do [ -f "$f" ] || { echo "ERROR: missing $f" >&2; exit 1; }; done

# video: stream copy if it is already H.264 High yuv420p 60/1 (render.py output), else re-encode
vinfo=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,pix_fmt,r_frame_rate -of csv=p=0 "$V")
if [[ "$vinfo" == "h264,High,yuv420p,60/1" ]]; then VC=(-c:v copy); else
  echo "video is '$vinfo' -> re-encoding"; VC=(-c:v libx264 -profile:v high -crf 14 -preset medium -pix_fmt yuv420p -r 60 -fps_mode cfr); fi

ffmpeg -nostdin -hide_banner -loglevel error -y -i "$V" -i "$A" -map 0:v:0 -map 1:a:0 "${VC[@]}" \
  -c:a aac -b:a 320k -ar 48000 -ac 2 -t "$DUR" -shortest -movflags +faststart "$O"

# ---- verify
fail=0
rfr=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$O")
nbf=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$O")
meta_nbf=$(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$O")
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$O")
vdur=$(ffprobe -v error -select_streams v:0 -show_entries stream=duration -of csv=p=0 "$O")
adur=$(ffprobe -v error -select_streams a:0 -show_entries stream=duration -of csv=p=0 "$O")
ainfo=$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,bit_rate -of csv=p=0 "$O")
vfull=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,width,height,pix_fmt -of csv=p=0 "$O")
echo "video  $vfull  r_frame_rate=$rfr  nb_frames=$meta_nbf (decoded $nbf)  dur=$vdur"
echo "audio  ${ainfo:-NONE}  dur=$adur"
echo "format duration=$dur  size=$(du -h "$O" | cut -f1)"
[ "$rfr" == "60/1" ] || { echo "FAIL r_frame_rate $rfr != 60/1"; fail=1; }
[ "$nbf" == "$N" ] || { echo "FAIL frames $nbf != $N"; fail=1; }
awk -v d="$dur" -v m="$DUR" 'BEGIN{exit !(d <= m + 0.1 && d >= m - 0.05)}' || { echo "FAIL duration $dur not within ${DUR}-0.05..+0.1"; fail=1; }
[ -n "$ainfo" ] || { echo "FAIL no audio stream"; fail=1; }
order=$( (ffprobe -v trace "$O" 2>&1 || true) | grep -o "type:'\(moov\|mdat\)'" | head -2 | tr '\n' ' ' ) || true
echo "atoms: $order"; [[ "$order" == "type:'moov'"* ]] || { echo "FAIL moov not before mdat (no faststart)"; fail=1; }
[ $fail -eq 0 ] && echo "VERIFY OK -> $O" || { echo "VERIFY FAILED"; exit 1; }
