#!/usr/bin/env python3
"""Audit the vocabulary prototype lesson with the Jyutping validator.

Checks both prototype tracks in the isolated preview copy for:
  * source text / alignment / lexicon surface agreement;
  * character-to-syllable alignment, missing characters and missing syllables;
  * valid tone numbers and per-character reading consistency;
  * English meaning presence and exact sentence-lexicon consistency;
  * audio manifest text/file consistency and target-language narration.

The underlying reusable engine is validate_jyutping.py (also usable with
--all-lessons to audit the wider curriculum). Exit 0 prints AUDIT_OK.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import validate_jyutping as vj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", default="/var/tmp/glon-fsi-vocab-01-preview")
    ap.add_argument("--selection", default=None)
    args = ap.parse_args()
    root = os.path.dirname(HERE)
    selection_path = args.selection or os.path.join(
        root, "vocabulary", "fsi-original-25-day-01-selection.json")
    selection = vj.load_json(selection_path)
    lex = vj.load_json(os.path.join(args.preview, "lexicon.json"))
    manifest = {e["resourceId"]: e for e in
                vj.load_json(os.path.join(args.preview, "audio", "manifest.json")).get("entries", [])}
    words = {w["id"]: w for w in lex.get("words", [])}
    variant_map = {}
    for relink in selection.get("audioRelink", []):
        if relink.get("word") and relink.get("sourceText"):
            variant_map[relink["word"]] = relink["sourceText"]
    errors, warnings = [], []
    stats = {"lessons": 0, "target_cards": 0}
    for lesson_id in ("fsi-original-25-day-01", "fsi-original-25-day-01-fast"):
        vj.validate_lesson(args.preview, lex, words, manifest, lesson_id,
                           variant_map, selection, errors, warnings, stats)
        cards = vj.parse_bundle(os.path.join(args.preview, "bundles", lesson_id + ".glon"))
        print("%s: %d cards audited" % (lesson_id, len(cards)))
    for addition in selection.get("lexiconAdditions", []):
        word = words.get(addition.get("id"))
        if not word:
            errors.append(("selection", "lexicon_addition_missing", addition.get("id")))
        else:
            vj.validate_word_entry(word, errors, "selection addition " + str(addition.get("id")))
    for update in selection.get("lexiconUpdates", []):
        word = words.get(update.get("id"))
        if not word:
            errors.append(("selection", "lexicon_update_missing", update.get("id")))
        else:
            for k, v in (update.get("set") or {}).items():
                if word.get(k) != v:
                    errors.append(("selection", "lexicon_update_not_applied",
                                   "%s %s=%r expected=%r" % (update.get("id"), k, word.get(k), v)))
            vj.validate_word_entry(word, errors, "selection update " + str(update.get("id")),
                                   check_characters=False)
    for w in warnings:
        if w[1] == "documented_audio_variant":
            print("NOTE %s slide %s: audio text %s is documented variant for %s" %
                  (w[0].split(" slide ")[0], w[0].split(" slide ")[-1], w[2].split(" for ")[0],
                   w[2].split(" for ")[-1]))
    if errors:
        for e in errors:
            print("ERROR", e)
        print("AUDIT_FAILED: %d issue(s)" % len(errors))
        return 1
    print("AUDIT_OK: source text, alignment, lexicon/Jyutping and audio manifest consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
