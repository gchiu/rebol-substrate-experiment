#!/usr/bin/env python3
"""Whisper check of the Kokoro English narration (as in the demo-video workflow).

Transcribes every clip in narration-audio/manifest.json with faster-whisper
small.en and compares it with the written text (lower case, letters and digits
only). Writes narration-audio/whisper-check.json and lists clips below 0.8.

  check_narration.py --models ~/.cache/glon-demo-video/models [--only-new]
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_narration import say_numbers  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
NARR = HERE / "narration-audio"


def words(s: str) -> list:
    s = s.lower().replace("mrs", "missus").replace("mr.", "mister").replace("mr ", "mister ")
    s = say_numbers(s.replace("o'clock", "oclock").replace("-", " ").replace("okay", "ok").replace("all right", "alright"))
    return re.findall(r"[a-z]+", s.replace("tens", "ten s"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--only-new", action="store_true")
    ap.add_argument("--rescore", action="store_true", help="score the stored transcripts again; no Whisper")
    a = ap.parse_args()
    if a.rescore:
        out_path = NARR / "whisper-check.json"
        res = json.loads(out_path.read_text())
        for v in res.values():
            v["score"] = round(difflib.SequenceMatcher(None, words(v["text"]), words(v["heard"])).ratio(), 3)
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
        return summary(res)
    from faster_whisper import WhisperModel
    m = WhisperModel("small.en", device="cpu", compute_type="int8", download_root=str(Path(a.models).expanduser()))
    entries = json.loads((NARR / "manifest.json").read_text())["entries"]
    out_path = NARR / "whisper-check.json"
    prev = json.loads(out_path.read_text()) if out_path.exists() else {}
    res = {}
    for e in entries:
        if a.only_new and e["resourceId"] in prev and prev[e["resourceId"]]["sha256"] == e["sha256"]:
            res[e["resourceId"]] = prev[e["resourceId"]]
            continue
        segs, _ = m.transcribe(str(NARR / e["file"]), language="en", beam_size=5)
        heard = " ".join(s.text.strip() for s in segs)
        score = difflib.SequenceMatcher(None, words(e["text"]), words(heard)).ratio()
        res[e["resourceId"]] = {"text": e["text"], "heard": heard, "score": round(score, 3), "sha256": e["sha256"]}
    out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    return summary(res)


def summary(res) -> int:
    low = {k: v for k, v in res.items() if v["score"] < 0.8}
    exact = sum(1 for v in res.values() if v["score"] >= 0.999)
    print(f"{len(res)} clips: {exact} exact, mean {sum(v['score'] for v in res.values()) / max(1, len(res)):.3f}, "
          f"{len(low)} below 0.8")
    for k, v in low.items():
        print(f"  {k} {v['score']}: {v['text']!r} -> {v['heard']!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
