#!/usr/bin/env python3
"""Validate all GL-LANGUAGES-MANDARIN-02 lessons, readings, narration and audio."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools/build_mandarin_preview.py"
spec = importlib.util.spec_from_file_location("build_mandarin_preview", TOOL)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def main():
    baseline = Path("/var/tmp/glon-fsi-vocab-01-preview")
    course_meta, records = mod.load_course_records()
    derived = mod.build_course_derived(
        course_meta,
        records,
        mod.load_json(baseline / "lexicon.json"),
        mod.load_json(baseline / "audio/manifest.json"),
        baseline,
    )
    if derived["errors"]:
        print("MANDARIN_VALIDATION_FAILED")
        for e in derived["errors"]:
            print(" -", e)
        return 1
    lessons = []
    for rec in derived["lessonRecords"]:
        entry = rec["entry"]
        d = rec["derived"]
        sel = rec["selection"]
        lessons.append({
            "lessonId": entry["id"],
            "cards": len(rec["lesson"]["cards"]),
            "targetExpressions": len(sel["targetExpressions"]),
            "narrationCards": d["narrationStats"]["cardsWithNarration"],
            "narrationSegments": d["narrationStats"]["totalSegments"],
            "mandarinSegments": d["narrationStats"]["mandarinSegments"],
            "mandarinUniqueClips": d["narrationStats"]["mandarinUniqueClips"],
            "cantoneseSegments": d["narrationStats"]["cantoneseSegments"],
            "cantoneseUniqueClips": d["narrationStats"]["cantoneseUniqueClips"],
            "bundleHash": rec["bundleHash"],
        })
    ns = derived["narrationStats"]
    report = {
        "lessons": lessons,
        "cards": sum(x["cards"] for x in lessons),
        "targetExpressions": sum(x["targetExpressions"] for x in lessons),
        "lexiconEntries": len(derived["lexicon"]["words"]),
        "requiredAudioResources": len(derived["audioFiles"]),
        "audioFilesLinked": len(derived["audioFiles"]),
        "missingAudio": derived["missingAudio"],
        "narrationCards": ns["cardsWithNarration"],
        "narrationSegments": ns["totalSegments"],
        "mandarinSegments": ns["mandarinSegments"],
        "mandarinUniqueClips": ns["mandarinUniqueClips"],
        "cantoneseSegments": ns["cantoneseSegments"],
        "cantoneseUniqueClips": ns["cantoneseUniqueClips"],
        "mandarinNarrationBytes": ns["mandarinBytes"],
    }
    print(json.dumps(report, ensure_ascii=False))
    print("MANDARIN_VALIDATION_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
