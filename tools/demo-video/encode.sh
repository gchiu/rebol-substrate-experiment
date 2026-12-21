#!/usr/bin/env bash
# Final assembly: run in the build dir produced by compose.py (frames.txt, mix.wav, demo.en.srt, timeline.json).
# Encodes sequentially (peak ~2.4 GB RSS each); do not run two encodes or a browser at the same time on WSL.
set -euo pipefail
NAME=${1:?output base name, e.g. taishanese-demo-narrated}
TITLE=${2:-"Glon Languages demonstration (narrated)"}
T=$(python3 -c "import json;print(round(json.load(open('timeline.json'))['duration'],3))")
# App frame scaled to 90% (1728x972) at the top; a 108 px band below holds captions so they never cover app buttons.
VF="fps=30,tpad=stop_mode=clone:stop_duration=3,scale=1728:972:flags=lanczos,pad=1920:1080:96:0:color=0xE9ECF0"
ST="FontName=DejaVu Sans,Fontsize=13,PrimaryColour=&H00FFFFFF,BackColour=&H60202020,BorderStyle=4,Outline=0,Shadow=0,MarginV=4"
# Use an explicit -t, never -shortest: -shortest truncated the AAC track by ~5 s in the first build.
COMMON=(-c:v libx264 -preset medium -tune stillimage -crf 20 -c:a aac -b:a 160k -metadata:s:a:0 language=eng -movflags +faststart -t "$T")
ffmpeg -v error -y -f concat -safe 0 -i frames.txt -i mix.wav -i demo.en.srt -map 0:v -map 1:a -map 2:s \
  -vf "$VF,format=yuv420p" "${COMMON[@]}" -c:s mov_text -metadata:s:s:0 language=eng -metadata:s:s:0 title=English \
  -metadata title="$TITLE" "$NAME.mp4"
ffmpeg -v error -y -f concat -safe 0 -i frames.txt -i mix.wav -map 0:v -map 1:a \
  -vf "$VF,subtitles=demo.en.srt:force_style='$ST',format=yuv420p" "${COMMON[@]}" \
  -metadata title="$TITLE (English subtitles)" "$NAME-subtitled.mp4"
for f in "$NAME.mp4" "$NAME-subtitled.mp4"; do
  ffprobe -v error -show_entries format=duration:stream=codec_type,duration -of compact "$f"
  ffmpeg -v error -xerror -i "$f" -f null - && echo "full decode OK: $f"
  mkdir -p verify
  ffmpeg -hide_banner -i "$f" -map 0:a -af silencedetect=noise=-42dB:d=0.25 -f null - 2>&1 \
    | grep -oE "silence_(start|end): [0-9.]+" > verify/sil.txt
done
