#!/usr/bin/env python3
"""Build inline-data audio manifest and evaluation-page clip data.

Media-element requests (<audio>/new Audio) to Basic-auth protected paths do not
reliably carry the cached preview Authorization header in browsers, producing
401 prompts during lesson playback. Embedding the eighteen corrected WAV clips
as data: URLs in the experimental manifest and evaluation page keeps all media
local/inline, without changing the player or authentication architecture.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
AUDIO = HERE / "audio"
clips = json.loads((AUDIO / "clips.json").read_text())
entries = []
for c in clips:
    wav = (AUDIO / c["file"]).read_bytes()
    data_url = "data:audio/wav;base64," + base64.b64encode(wav).decode("ascii")
    # Deliberately omit generatedAt/revision on entries: host.js appends ?v=...
    # to versioned URLs, which would corrupt a data: URL.
    entries.append({
        "resourceId": c["resourceId"],
        "file": c["file"],
        "url": data_url,
        "source": "historical-dli-recording",
        "provider": "Defense Language Institute / U.S. Army Language School (1962 course)",
        "lesson": "taishanese-dli-01",
        "text": c["chinese"],
        "dliRomanisation": c["dliRomanisation"],
        "english": c["english"],
        "sourceLesson": c["lesson"],
        "sourceFile": c["sourceFile"],
        "sourceUrl": c["sourceUrl"],
        "sourceStartSeconds": c["sourceStartSeconds"],
        "sourceEndSeconds": c["sourceEndSeconds"],
        "durationSeconds": c["durationSeconds"],
        "loudnessDb": {
            "appliedGain": c["appliedGainDb"],
            "outputPeakDbfs": c["outputPeakDbfs"],
            "outputRmsDbfs": c["outputRmsDbfs"],
        },
        "sha256": c["sha256"],
        "clipKind": c.get("clipKind", "complete-expression"),
        **({"sourceContext": c["sourceContext"], "boundaryNote": c["boundaryNote"]} if c.get("sourceContext") else {}),
        "note": (
            "One complete instance of the intended expression; authentic DLI recording; constant-gain level adjustment and 10 ms edge fades only; no synthetic speech, EQ, compression or noise reduction."
            if c.get("clipKind", "complete-expression") == "complete-expression"
            else "Sentence-derived component clip cut at a natural syllable or pause boundary with 10 ms edge fades; authentic DLI recording; constant-gain level adjustment only; no synthetic speech, EQ, compression or noise reduction."
        ),
    })
manifest = {
    "schema": "glon-audio-manifest",
    "version": 1,
    "generatedAt": "2026-12-20T00:00:00Z",
    "generator": {
        "tool": "integrations/glon-languages-card-lessons/taishanese/build_audio_assets.py",
        "provider": "existing DLI cassette recordings (no synthesis)",
        "source": "Ben Cantonese Practice Journal audio archive",
        "delivery": "inline data:audio/wav;base64 URLs to avoid protected media-element requests",
    },
    "loudness": {
        "method": "constant-gain only",
        "targetRmsDbfs": -18.0,
        "targetPeakDbfs": -1.5,
        "fadeInMs": 10,
        "fadeOutMs": 10,
    },
    "attribution": "Chinese-Cantonese (Toishan) Basic Course, U.S. Army Language School / Defense Language Institute, 1962. Historical DLI Taishanese; exact speaker locality unconfirmed. No sale; no claim of authorship.",
    "entries": entries,
}
(AUDIO / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
clip_map = {e["resourceId"]: e["url"] for e in entries}
(HERE / "evaluation" / "audio-data.js").write_text(
    "window.TAISHANESE_CLIPS = " + json.dumps(clip_map, ensure_ascii=True, separators=(",", ":")) + ";\n"
)
print("built manifest with", len(entries), "inline clips; evaluation/audio-data.js")
