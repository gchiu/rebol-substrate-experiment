#!/usr/bin/env python3
"""Validate GL-LANGUAGES-MANDARIN-01 lesson source, readings and audio alignment."""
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
    selection = mod.load_json(ROOT / "mandarin/selection.json")
    lesson = mod.parse_lesson(ROOT / "mandarin/lessons/mandarin-01-day-01.glon")
    baseline = Path("/var/tmp/glon-fsi-vocab-01-preview")
    derived = mod.build_derived_data(
        lesson,
        selection,
        mod.load_json(baseline / "lexicon.json"),
        mod.load_json(baseline / "audio/manifest.json"),
        baseline,
    )
    if derived["errors"]:
        print("MANDARIN_VALIDATION_FAILED")
        for e in derived["errors"]:
            print(" -", e)
        return 1
    ns = derived["narrationStats"]
    report = {
        "cards": len(lesson["cards"]),
        "targetExpressions": len(selection["targetExpressions"]),
        "lexiconEntries": len(derived["lexicon"]["words"]),
        "alignedSlides": len(derived["lessonPhrases"]),
        "requiredAudioResources": len(derived["neededAudio"]),
        "audioFilesLinked": len(derived["audioFiles"]),
        "missingAudio": derived["missingAudio"],
        "narrationCards": ns["cardsWithNarration"],
        "narrationSegments": ns["totalSegments"],
        "mandarinSegments": ns["mandarinSegments"],
        "mandarinUniqueClips": ns["mandarinUniqueClips"],
        "cantoneseSegments": ns["cantoneseSegments"],
        "cantoneseUniqueClips": ns["cantoneseUniqueClips"],
        "bundleHash": mod.fnv1a32(lesson["source"]),
    }
    print(json.dumps(report, ensure_ascii=False))
    print("MANDARIN_VALIDATION_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
