#!/usr/bin/env python3
"""Offline English narration for the vocabulary-first FSI lessons.

Synthesises every segment in overlay/narration-text.json with Kokoro
(kokoro-onnx v1.0, voice af_heart, speed 0.95, as the accepted demo-video and
Seyip narration), encodes 24 kHz mono 48 kbit/s MP3 and records each in
narration-audio/manifest.json. Existing clips whose text is unchanged are kept.
Cantonese is never synthesised.

  make_narration.py --models ~/.cache/glon-demo-video/models [--force]
Run with the Python that has kokoro-onnx and soundfile.
"""
from __future__ import annotations

import argparse
import re
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TEXT = HERE / "overlay" / "narration-text.json"
OUT = HERE / "narration-audio"
VOICE, SPEED = "af_heart", 0.95
# Spoken respellings for synthesis only (the manifest keeps the written text).
SAY = {"Cantonese": "Cantonese", "Mrs Cheung": "Missus Cheung", "Mrs Wong": "Missus Wong",
       "Mrs Ho": "Missus Ho", "Mr Ho": "Mister Ho"}

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def spell(n: int) -> str:
    """0-9999 in words; 1220 -> twelve twenty, as a time or a year is said."""
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 10000 and n % 100 and 9 < n // 100 < 100:
        return spell(n // 100) + " " + spell(n % 100)
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + spell(n % 100))
    return str(n)


def say_numbers(s: str) -> str:
    """Money, times and numbers in words, so synthesis cannot misread them ($1 -> one dollar)."""
    dollars = lambda n: spell(n) + (" dollar" if n == 1 else " dollars")
    s = re.sub(r"\$(\d+)\.(\d\d)", lambda m: dollars(int(m.group(1))) + " " + spell(int(m.group(2))), s)
    s = re.sub(r"\$(\d+)", lambda m: dollars(int(m.group(1))), s)
    s = re.sub(r"\b(\d{1,2})[:.](\d\d)\b", lambda m: spell(int(m.group(1))) + " " + spell(int(m.group(2))), s)
    s = re.sub(r"\b(\d+)s\b", lambda m: spell(int(m.group(1))) + "s", s)
    return re.sub(r"\d+", lambda m: spell(int(m.group(0))), s)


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
    entries, made = [], 0
    for seg in json.loads(TEXT.read_text(encoding="utf-8"))["segments"]:
        r, text = seg["resourceId"], seg["text"]
        mp3 = OUT / (r + ".mp3")
        spoken = text
        for written, said in SAY.items():
            spoken = spoken.replace(written, said)
        spoken = say_numbers(spoken)
        th = hashlib.sha256((text + "\x00" + spoken).encode("utf-8")).hexdigest()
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
            "resourceId": r, "file": mp3.name, "lang": "en", "kind": "narration", "text": text, "textHash": th,
            **({"spoken": spoken} if spoken != text else {}),
            "source": "tts", "provider": "kokoro-onnx v1.0 (offline)", "voice": VOICE, "speed": SPEED,
            "format": "mp3 24 kHz mono 48 kbit/s", "durationSec": round(dur, 2),
            "sha256": hashlib.sha256(mp3.read_bytes()).hexdigest(), "firstLesson": seg["firstLesson"],
        })
        made += 1
        if made % 25 == 0:
            print("made", made, flush=True)
    man_path.write_text(json.dumps({"schema": "glon-fsi-vocab-narration-audio", "version": 1,
                                    "entries": sorted(entries, key=lambda e: e["resourceId"])},
                                   ensure_ascii=False, indent=1) + "\n")
    print(f"{len(entries)} narration segments ({made} new) in {man_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
