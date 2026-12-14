#!/usr/bin/env bash
# Run from the repository root with FFmpeg (libx264). Use a new output
# directory for each release so previously cached segments stay consistent.
set -euo pipefail
out=${1:-media/abr-v1}
mkdir "$out"
encode() {
  local name=$1 input=$2 fps=$3 peak=$4
  mkdir "$out/$name"
  ffmpeg -nostdin -loglevel error -xerror -i "$input" \
    -map 0:v:0 -map 0:a:0 -map 0:v:0 -map 0:a:0 \
    -c:v libx264 -preset veryfast -threads:v 2 -pix_fmt yuv420p -sc_threshold 0 \
    -filter:v:0 'fps=30,scale=640:360' -g:v:0 60 -crf:v:0 23 -maxrate:v:0 380k -bufsize:v:0 380k \
    -filter:v:1 "fps=$fps" -g:v:1 "$((fps*2))" -crf:v:1 19 -maxrate:v:1 "${peak}k" -bufsize:v:1 "$((peak*2))k" \
    -c:a aac -b:a 64k -ar 48000 -ac 2 \
    -f hls -hls_time 2 -hls_playlist_type vod -hls_flags independent_segments \
    -var_stream_map 'v:0,a:0,name:360 v:1,a:1,name:720' -master_pl_name index.m3u8 \
    -hls_segment_filename "$out/$name/%v-%03d.ts" "$out/$name/%v.m3u8"
  echo "$name encoded"
}
encode highlight RingCraft-highlight.mp4 60 3600
encode windborne media/windborne-720p/flight.m3u8 30 2100
encode hex HexKingdom.mp4 30 1200
encode full RingCraft.mp4 60 1800
