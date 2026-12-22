#!/usr/bin/env python3
"""Extract the eighteen authentic DLI lesson 4-6 clips for the Taishanese sample.

Source MP3s (Ben's Cantonese Practice Journal, digitised from DLI cassettes):
  toisan-v01-l04.mp3
  toisan-v01-l05.mp3
  toisan-v01-l06-and-07.mp3

Eleven clips are complete expressions from the listening-only section. Seven
additional component clips are cut from sentence occurrences in Lessons 5-6
(using the repeat-after-me model lines where their syllable boundaries and
separation are cleaner). Each component cut is placed at a natural pause or
syllable boundary established from energy and formant tracks, with no synthetic
speech and no clipping of the target syllables.

All clips are converted to 16-bit stereo 44.1 kHz WAV, given a 10 ms fade at
each edge, and raised/lowered by one constant gain to target -18.0 dBFS RMS
with a -1.5 dBFS peak ceiling. No EQ, compression or noise reduction is applied.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "audio"
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/var/tmp/dli-taishanese-research/audio")
FF = imageio_ffmpeg.get_ffmpeg_exe()

CLIPS = [
    # id, Chinese, DLI provisional, English, source file, start, end, lesson
    ("ts-dli-l04-morning", "早晨", "to-sīn", "Good morning.", "toisan-v01-l04.mp3", 9.25, 9.64, "DLI Volume I Lesson 4"),
    ("ts-dli-l04-goodbye", "再見", "toi-kièn", "Goodbye; see you again.", "toisan-v01-l04.mp3", 35.63, 36.00, "DLI Volume I Lesson 4"),
    ("ts-dli-l05-how-are-you", "好咧嗎？", "ho la-ma?", "How are you? / Are you well?", "toisan-v01-l05.mp3", 11.77, 12.36, "DLI Volume I Lesson 5"),
    ("ts-dli-l05-fine-and-you", "好好，你呢？", "ho ho, ni ne?", "I am fine; and you?", "toisan-v01-l05.mp3", 13.12, 14.15, "DLI Volume I Lesson 5"),
    ("ts-dli-l05-fine", "好好。", "ho ho", "I am fine; good.", "toisan-v01-l05.mp3", 14.49, 15.02, "DLI Volume I Lesson 5"),
    ("ts-dli-l06-how-are-you", "你好嗎？", "ni ho ma?", "How are you?", "toisan-v01-l06-and-07.mp3", 9.98, 10.65, "DLI Volume I Lesson 6"),
    ("ts-dli-l06-im-fine", "我好好。", "ngoi ho ho", "I am fine.", "toisan-v01-l06-and-07.mp3", 12.44, 13.17, "DLI Volume I Lesson 6"),
    ("ts-dli-l06-thank-you", "唔該", "m-kol", "Thank you; excuse me.", "toisan-v01-l06-and-07.mp3", 55.32, 55.61, "DLI Volume I Lesson 6"),
    ("ts-dli-l06-youre-welcome", "唔使唔該", "m-soi m-kol", "You're welcome; there is no need for thanks.", "toisan-v01-l06-and-07.mp3", 56.80, 57.78, "DLI Volume I Lesson 6"),
    ("ts-dli-l05-chalk-question", "該枝係唔係粉筆？", "kw'oï chī haaí m-haaí foon-pit?", "Is this chalk?", "toisan-v01-l05.mp3", 16.15, 17.15, "DLI Volume I Lesson 5"),
    ("ts-dli-l05-chalk-answer", "係，該枝係粉筆。", "haaí, kw'oï chī haaí foon-pit", "Yes, this is chalk.", "toisan-v01-l05.mp3", 18.03, 19.29, "DLI Volume I Lesson 5"),
    # Sentence-derived component clips (cut at natural syllable/pause boundaries)
    ("ts-dli-l05-la-ma", "咧嗎", "la-mà", "final particle (as in 好咧嗎？)", "toisan-v01-l05.mp3", 56.770, 57.230, "DLI Volume I Lesson 5 repeat-after-me line"),
    ("ts-dli-l05-you", "你", "nī (nei)", "you", "toisan-v01-l05.mp3", 13.610, 13.840, "DLI Volume I Lesson 5 sentence"),
    ("ts-dli-l05-ne", "呢", "ne", "final particle (as in 好好，你呢？)", "toisan-v01-l05.mp3", 13.830, 14.180, "DLI Volume I Lesson 5 sentence"),
    ("ts-dli-l06-m-soi", "唔使", "m-soi", "need not; it is unnecessary", "toisan-v01-l06-and-07.mp3", 56.780, 57.210, "DLI Volume I Lesson 6 sentence"),
    ("ts-dli-l05-this-piece", "該枝", "kw'oï chī", "this piece; this (with classifier chī)", "toisan-v01-l05.mp3", 110.880, 111.170, "DLI Volume I Lesson 5 repeat-after-me dialogue 7"),
    ("ts-dli-l05-is", "係", "haaí", "is; are; am (copula)", "toisan-v01-l05.mp3", 70.230, 70.680, "DLI Volume I Lesson 5 repeat-after-me dialogue 2"),
    ("ts-dli-l05-chalk", "粉筆", "foon-pit", "chalk", "toisan-v01-l05.mp3", 71.230, 71.680, "DLI Volume I Lesson 5 repeat-after-me dialogue 2"),
]

CLIP_META = {
    "ts-dli-l05-la-ma": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 5 repeat-after-me line: Ho la mà? (dialogue 1)",
        "boundaryNote": "Starts at the clear /l/ transition after ho (F1 drops ~56.77-56.78 s); ends in the phrase-final silence.",
    },
    "ts-dli-l05-you": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 5 dialogue 1: Ho ho, Nī ne? (first listening pass; low-level nī)",
        "boundaryNote": "Starts after the comma pause; ends at the nasal onset of ne (~13.84 s).",
    },
    "ts-dli-l05-ne": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 5 dialogue 1: Ho ho, Nī ne? (first listening pass)",
        "boundaryNote": "Starts at the nasal onset of ne (~13.83-13.84 s) after nī; ends in phrase silence.",
    },
    "ts-dli-l06-m-soi": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 6 dialogue 10: M-soi M-kol. (first listening pass)",
        "boundaryNote": "Starts after phrase-initial silence; ends after the complete oi offglide (~57.20 s) before the following m-kol nasal.",
    },
    "ts-dli-l05-this-piece": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 5 repeat-after-me dialogue 7 answer: M-haaí, kw'oï chī M-haaí foon-pit.",
        "boundaryNote": "Starts in the pause after sentence-initial M-haaí; kw'oï and chī are separated by a low-energy gap; ends at the chī-to-nasal boundary (~111.17 s).",
    },
    "ts-dli-l05-is": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 5 repeat-after-me dialogue 2 answer: Haaí, kw'oï chī haaí foon-pit.",
        "boundaryNote": "Complete sentence-initial Haaí bounded by silence and the comma pause.",
    },
    "ts-dli-l05-chalk": {
        "clipKind": "sentence-derived-component",
        "sourceContext": "Lesson 5 repeat-after-me dialogue 2 answer: Haaí, kw'oï chī haaí foon-pit.",
        "boundaryNote": "Starts in the clear valley after haaí (~71.23-71.25 s); wraps complete foon-pit and ends in silence.",
    },
}


def decode(path: Path, start: float, end: float) -> np.ndarray:
    raw = subprocess.check_output([
        FF, "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
        "-i", str(path), "-f", "s16le", "-ac", "2", "-ar", "44100", "-"
    ])
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    for cid, han, roman, english, src_name, start, end, lesson in CLIPS:
        src = SRC / src_name
        x = decode(src, start, end) / 32768.0
        peak = float(np.max(np.abs(x)))
        rms = float(np.sqrt(np.mean(x * x)))
        peak_db = 20 * np.log10(max(peak, 1e-9))
        rms_db = 20 * np.log10(max(rms, 1e-9))
        gain_db = min(-1.5 - peak_db, -18.0 - rms_db)
        gain = 10 ** (gain_db / 20)
        y = x * gain
        fade_n = int(0.010 * 44100)
        ramp = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)[:, None]
        y[:fade_n] *= ramp
        y[-fade_n:] *= ramp[::-1]
        pcm = np.clip(np.round(y * 32768.0), -32768, 32767).astype(np.int16)
        out_path = OUT / f"{cid}.wav"
        with wave.open(str(out_path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(pcm.tobytes())
        sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        info.append({
            "resourceId": cid,
            "file": out_path.name,
            "url": f"audio/{out_path.name}",
            "chinese": han,
            "dliRomanisation": roman,
            "english": english,
            "lesson": lesson,
            "sourceFile": src_name,
            "sourceUrl": f"https://ipracticecanto.wordpress.com/wp-content/uploads/2010/09/{src_name}",
            "sourceStartSeconds": start,
            "sourceEndSeconds": end,
            "durationSeconds": round((end - start), 3),
            "sourcePeakDbfs": round(peak_db, 2),
            "sourceRmsDbfs": round(rms_db, 2),
            "appliedGainDb": round(gain_db, 2),
            "outputPeakDbfs": round(20 * np.log10(max(float(np.max(np.abs(pcm.astype(np.float32) / 32768.0))), 1e-9)), 2),
            "outputRmsDbfs": round(20 * np.log10(max(float(np.sqrt(np.mean((pcm.astype(np.float32) / 32768.0) ** 2))), 1e-9)), 2),
            "sha256": sha,
            "processing": "constant-gain only; 10 ms fade in/out; 16-bit stereo 44.1 kHz WAV; no EQ/compression/noise reduction",
            "clipKind": CLIP_META.get(cid, {}).get("clipKind", "complete-expression"),
        })
        if cid in CLIP_META:
            info[-1]["sourceContext"] = CLIP_META[cid]["sourceContext"]
            info[-1]["boundaryNote"] = CLIP_META[cid]["boundaryNote"]
        print(cid, "duration", round(end - start, 2), "gain_db", round(gain_db, 2), "peak", round(peak_db, 1), "rms", round(rms_db, 1))
    (OUT / "clips.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
