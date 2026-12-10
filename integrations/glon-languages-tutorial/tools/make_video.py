#!/usr/bin/env python3
"""Build the tutorial walkthrough from the screenshot sequence written by
capture.py (TUT_WORK/frames.json).

Usage: make_video.py TUT_WORK OUT_DIR
Writes OUT_DIR/walkthrough.mp4, walkthrough.vtt and walkthrough-poster.png.
Each caption starts exactly on its own frame, because both come from the same
list.  The video is silent; the captions carry the explanation.  Needs ffmpeg
with libx264.
"""
import json
import os
import shutil
import subprocess
import sys

work, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
frames = json.load(open(os.path.join(work, "frames.json")))


def ts(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


# Captions: each lasts until the next caption starts.
cues, t = [], 0.0
for f in frames:
    if f["text"]:
        cues.append([t, None, f["text"]])
    t += f["dur"]
for i, c in enumerate(cues):
    c[1] = cues[i + 1][0] if i + 1 < len(cues) else t
lines = ["WEBVTT", "", "NOTE Silent walkthrough of the Glon Languages classroom player; captions explain each step.", ""]
for i, (a, b, text) in enumerate(cues, 1):
    lines += [str(i), f"{ts(a)} --> {ts(b)}", text, ""]
with open(os.path.join(out, "walkthrough.vtt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))

# ffmpeg concat list: the last frame is repeated so its duration is honoured.
lst = os.path.join(work, "frames.txt")
with open(lst, "w") as fh:
    for f in frames:
        fh.write(f"file '{f['file']}'\nduration {f['dur']:.3f}\n")
    fh.write(f"file '{frames[-1]['file']}'\n")
mp4 = os.path.join(out, "walkthrough.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                "-vf", "fps=25,scale=1280:-2,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
                "-crf", "28", "-tune", "stillimage", "-movflags", "+faststart", "-an", mp4], check=True)
poster = next(f["file"] for f in frames if f["text"] and f["text"].startswith("A new expression"))
shutil.copyfile(poster, os.path.join(out, "walkthrough-poster.png"))
dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4],
                     capture_output=True, text=True, check=True).stdout.strip()
print("mp4", mp4, os.path.getsize(mp4), "bytes", dur, "s;", len(cues), "captions")
