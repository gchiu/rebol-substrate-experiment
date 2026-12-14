#!/usr/bin/env python3
"""Build the original 78-card (three-cards-per-word) experiment bundles.

This is an investigation artifact for GL-LANGUAGES-VOCABULARY-01A, not the
teacher-evaluation lesson. It reconstructs the 15-word (10 core + 5 familiar,
including 攰) x introduce/listen/recall design that failed to load as a single
78-card bundle, and splits it into two independently loadable sections.

Usage:
  build_sectional_experiment.py [--out DIR]
"""
import argparse
import importlib.util
import json
import os


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load_builder():
    spec = importlib.util.spec_from_file_location(
        "build_vocabulary_preview", os.path.join(HERE, "build_vocabulary_preview.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/vocab-01a-sections")
    args = ap.parse_args()
    bv = load_builder()
    selection = json.load(open(os.path.join(
        ROOT, "vocabulary", "fsi-original-25-day-01-selection.json"), encoding="utf-8"))
    selection = json.loads(json.dumps(selection))
    selection["familiar"].append({
        "lexId": "w:攰", "word": "攰", "jyutping": "gui6", "gloss": "tired",
        "pos": "adjective", "audio": "word-gui6", "role": "familiar",
        "note": "everyday; skipped in fast track", "short": "tired",
    })
    source = os.path.join(
        ROOT, "lessons", "fsi-original-25", "fsi-original-25-day-01.glon")
    prefix, old_cards, _ = bv.parse_lesson(source)
    new = []
    mapping = {}

    def add_old(idx):
        src = old_cards[idx - 1]
        card = bv.card_from_line(src["line"], src["narrate"])
        card["old_index"] = idx
        new.append(card)
        mapping[idx] = len(new)

    def add(line):
        new.append(bv.card_from_line(line))

    add_old(1)
    add('explain "New words first: listen and repeat, then recall each word before the sentences."')
    words = list(selection["core"]) + list(selection["familiar"])
    for w in words:
        gloss = w.get("short") or w["gloss"]
        add('introduce "%s" "%s" "%s" "%s"' % (
            bv.q(w["word"]), bv.q(gloss), bv.q(w["lexId"]), bv.q(w["audio"])))
        add('listen "%s" "%s" "%s"' % (
            bv.q(w["word"]), bv.q(gloss), bv.q(w["audio"])))
        add('recall "%s" "%s" "%s" "%s"' % (
            bv.q(gloss), bv.q(w["word"]), bv.q(gloss), bv.q(w["audio"])))
    parts = ["%s (%s) %s" % (g["word"], g["jyutping"], g["gloss"])
             for g in selection.get("glossOnly", [])]
    if parts:
        add('explain "Also in this lesson: %s."' % bv.q("; ".join(parts)))
    add('build [ "雖然" "眼瞓" ] "雖然眼瞓" "although sleepy" ""')
    add('build [ "但係" "瞓唔著" ] "但係瞓唔著" "but cannot get to sleep" ""')
    for idx in range(2, len(old_cards) + 1):
        add_old(idx)
        if idx == 8:
            add('build [ "雖然" "香港" "天氣" "好熱" "但係" "我" "唔鍾意" "游水" ] '
                '"雖然香港天氣好熱，但係我唔鍾意游水。" '
                '"Although Hong Kong is very hot, I do not like swimming." '
                '"fsi25c-s-dea42b52a8"')

    split_idx = next(i for i, c in enumerate(new) if c.get("old_index") == 2)
    os.makedirs(args.out, exist_ok=True)
    outputs = {
        "full78.glon": new,
        "section1.glon": new[:split_idx],
        "section2.glon": new[split_idx:],
    }
    for name, cards in outputs.items():
        path = os.path.join(args.out, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(bv.lesson_text(prefix, cards))
        print("%s: %d cards, %d bytes" % (
            path, len(cards), os.path.getsize(path)))
    print("section split at card %d; total %d" % (split_idx, len(new)))


if __name__ == "__main__":
    main()
