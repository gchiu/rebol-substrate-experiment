#!/usr/bin/env python3
"""Offline English narration for the Seyip lessons (GL-LANG-SEYIP-02).

Reads the `narrate [ "en:..." ]` directives in web/bundles/*.glon, synthesises
each distinct English segment with Kokoro (kokoro-onnx v1.0, voice af_heart,
speed 0.95, the voice and speed of the accepted demo-video workflow), encodes
it as 24 kHz mono 48 kbit/s MP3 and records it in narration-audio/manifest.json.

Seyip (target-language) segments are never synthesised: no Seyip voice exists,
and they must come from native-speaker recordings.

Usage:
  make_seyip_narration.py --models ~/.cache/glon-demo-video/models [--force]
Run it with the Python that has kokoro-onnx and soundfile installed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # .../seyip
BUNDLES = HERE / "web" / "bundles"
OUT = HERE / "narration-audio"
VOICE, SPEED = "af_heart", 0.95
# Spoken respellings, used for synthesis only (the manifest keeps the written
# text). Kokoro says "Taishanese" as "tationese"; this spelling transcribes
# back as "Taishanese" (Whisper small.en, GL-LANG-SEYIP-04).
SAY = {"Taishanese": "Tai-shahn-eez"}
NARRATE = re.compile(r'^\s*narrate\s+\[([^\]]*)\]\s*$')
SEG = re.compile(r'"((?:[^"\\]|\\.)*)"')


def rid(text: str) -> str:
    return "nar-en-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def segments():
    seen = {}
    for f in sorted(BUNDLES.glob("*.glon")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = NARRATE.match(line)
            if not m:
                continue
            for raw in SEG.findall(m.group(1)):
                lang, _, text = raw.partition(":")
                if lang.strip() == "en" and text.strip():
                    seen.setdefault(text.strip(), f.stem)
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    from kokoro_onnx import Kokoro
    import soundfile as sf
    models = Path(a.models).expanduser()
    k = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    OUT.mkdir(parents=True, exist_ok=True)
    man_path = OUT / "manifest.json"
    old = {}
    if man_path.exists():
        old = {e["resourceId"]: e for e in json.loads(man_path.read_text())["entries"]}
    entries = []
    for text, lesson in segments().items():
        r = rid(text)
        mp3 = OUT / (r + ".mp3")
        spoken = text
        for written, said in SAY.items():
            spoken = spoken.replace(written, said)
        th = hashlib.sha256((text + "\x00" + spoken).encode("utf-8")).hexdigest() if spoken != text \
            else hashlib.sha256(text.encode("utf-8")).hexdigest()
        prev = old.get(r)
        if prev and mp3.exists() and prev.get("textHash") == th and not a.force:
            entries.append(prev)
            continue
        samples, sr = k.create(spoken, voice=VOICE, speed=SPEED, lang="en-us")
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "n.wav"
            sf.write(str(wav), samples, sr)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "24000",
                            "-b:a", "48k", "-map_metadata", "-1", "-fflags", "+bitexact",
                            "-flags:a", "+bitexact", str(mp3)], check=True)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                    "-of", "csv=p=0", str(mp3)], capture_output=True, text=True,
                                   check=True).stdout.strip())
        entries.append({
            "resourceId": r, "file": mp3.name, "lang": "en", "text": text, "textHash": th,
            **({"spoken": spoken} if spoken != text else {}),
            "source": "tts", "provider": "kokoro-onnx v1.0 (offline)", "voice": VOICE,
            "speed": SPEED, "format": "mp3 24 kHz mono 48 kbit/s",
            "durationSeconds": round(dur, 2),
            "sha256": hashlib.sha256(mp3.read_bytes()).hexdigest(), "firstLesson": lesson,
        })
        print(r, round(dur, 2), "s |", text)
    man_path.write_text(json.dumps({"schema": "glon-seyip-narration-audio", "version": 1,
                                    "entries": entries}, ensure_ascii=False, indent=2) + "\n")
    print(len(entries), "narration segments in", man_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
