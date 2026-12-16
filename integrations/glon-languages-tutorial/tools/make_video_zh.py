#!/usr/bin/env python3
"""Build the narrated Mandarin tutorial walkthrough.
usage: make_video_zh.py FRAMES_JSON NARRATION_DIR OUT_DIR
Each screenshot is held for its spoken Mandarin line (zh-CN-XiaoxiaoNeural, -5%) plus a
short pause; the WebVTT captions are the same lines with the same start times. Needs ffmpeg."""
import json, os, subprocess, sys, tempfile
frames = json.load(open(sys.argv[1], encoding="utf-8")); nar = sys.argv[2]; out = sys.argv[3]
clips = json.load(open(os.path.join(nar, "narration.json"), encoding="utf-8"))["clips"]
os.makedirs(out, exist_ok=True); tmp = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(sys.argv[1])))  # beside FRAMES_JSON (work folder), never in the package


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True, check=True).stdout.strip())


segs, cues, t = [], [], 0.0
VF = "scale=1280:900:force_original_aspect_ratio=decrease,pad=1280:900:(ow-iw)/2:(oh-ih)/2:color=white,fps=25,format=yuv420p"
for i, f in enumerate(frames):
    a = os.path.join(nar, clips[f["text"]]); d = max(dur(a) + 0.9, 3.0)
    s = os.path.join(tmp, "s%02d.mp4" % i)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "%.3f" % d, "-i", f["file"], "-i", a,
                    "-vf", VF, "-af", "adelay=300|300,apad", "-t", "%.3f" % d, "-c:v", "libx264", "-preset", "slow", "-crf", "28",
                    "-tune", "stillimage", "-c:a", "aac", "-b:a", "64k", "-ar", "24000", "-ac", "1", s], check=True)
    segs.append(s); cues.append((t, t + d, f["text"])); t += d
lst = os.path.join(tmp, "list.txt")
open(lst, "w").write("".join("file '%s'\n" % s for s in segs))
mp4 = os.path.join(out, "walkthrough.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", mp4], check=True)


def ts(x):
    h, r = divmod(x, 3600); m, s = divmod(r, 60)
    return "%02d:%02d:%06.3f" % (h, m, s)


lines = ["WEBVTT", "", "NOTE 普通话讲解（zh-CN-XiaoxiaoNeural，语速 -5%）；字幕与讲解同步。", ""]
for i, (a, b, x) in enumerate(cues, 1):
    lines += [str(i), "%s --> %s" % (ts(a), ts(b)), x, ""]
open(os.path.join(out, "walkthrough.vtt"), "w", encoding="utf-8").write("\n".join(lines))
poster = next(f["file"] for f in frames if "z06-" in f["file"])
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", poster, "-vf", "scale=1280:900:force_original_aspect_ratio=decrease,pad=1280:900:(ow-iw)/2:(oh-ih)/2:color=white",
                os.path.join(out, "walkthrough-poster.png")], check=True)
print("mp4", mp4, os.path.getsize(mp4), "bytes", "%.1f s" % dur(mp4), len(cues), "captions")
