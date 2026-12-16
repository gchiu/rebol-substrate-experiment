#!/usr/bin/env python3
"""Synthesise the Mandarin tutorial narration with the accepted Mandarin narration
pipeline (integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py:
zh-CN-XiaoxiaoNeural, rate -5%, 24 kHz 48 kbps mono MP3) and its F0 usage accounting.
Runs where the Azure key file is configured (the VPS).
usage: narrate_zh.py REPO_ROOT FRAMES_JSON OUT_DIR
Writes OUT_DIR/tut-zh-<sha10>.mp3 per distinct caption and OUT_DIR/narration.json."""
import hashlib, importlib.util, json, os, sys, time
from pathlib import Path
repo, frames_json, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("mmn", repo / "integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
assert (m.VOICE, m.RATE) == ("zh-CN-XiaoxiaoNeural", "-5%"), (m.VOICE, m.RATE)
key = Path(os.environ.get("GLON_AZURE_KEY_FILE", str(m.DEFAULT_KEY_FILE))).expanduser().read_text(encoding="utf-8").strip()
month = time.strftime("%Y-%m", time.gmtime()); usage = m.load_usage(month)
out.mkdir(parents=True, exist_ok=True); clips = {}
for f in json.load(open(frames_json, encoding="utf-8")):
    t = f["text"]
    if not t or t in clips:
        continue
    name = "tut-zh-" + hashlib.sha256(t.encode()).hexdigest()[:10] + ".mp3"
    if not (out / name).exists():
        if usage["characters"] + len(t) > m.AZ_F0_LIMIT:
            sys.exit("AZURE F0 QUOTA would be exceeded")
        m.synthesize(t, out / name, key)
        usage["characters"] += len(t); m.save_usage(usage)
    clips[t] = name
json.dump({"voice": m.VOICE, "rate": m.RATE, "lang": "zh", "locale": m.LOCALE, "format": m.OUTPUT_FORMAT,
           "clips": clips, "usage_after": usage}, open(out / "narration.json", "w"), ensure_ascii=False, indent=1)
print(len(clips), "clips; usage", usage)
