#!/usr/bin/env python3
"""Extract candidate lesson vocabulary against the prerequisite curriculum.

Usage:
  extract_vocabulary.py --lesson-id ID --bundles DIR --lexicon lexicon.json \
      --curriculum curriculum.json --output vocabulary.json

The script is deliberately deterministic and content-only: it reads the
ordered-card `.glon` lesson bundles, the shared lexicon and the curriculum
order.  A "candidate new word" is a lexicon word/phrase that occurs in the
lesson but has not occurred in an earlier curriculum lesson.  The output is
advisory: an author/teacher selects the words to teach explicitly (including
words that appear only in explanation text or that need a new audio clip).
"""
import argparse
import json
import os
import re
import sys

PUNCT = set("，。！？、；：「」『』（）()，,.!?;: \n\t“”‘’…—-")
HAN = re.compile(r"[\u3400-\u9fff]")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def curriculum_lessons(cur):
    out = []

    def walk(node):
        if isinstance(node, dict):
            if "id" in node and ("bundle" in node or "sourceSession" in node):
                out.append(node["id"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(cur)
    return out


def card_slide_strings(src):
    """Return [(slide, text)] for all quoted strings in card/explain/narrate lines."""
    try:
        i = src.index("cards: reduce [")
    except ValueError:
        return []
    # Reuse the same depth counting as the player's extractBlock.
    j = i + len("cards: reduce [")
    depth = 1
    start = j
    while j < len(src) and depth:
        c = src[j]
        if c == '"':
            j += 1
            while j < len(src):
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == '"':
                    break
                j += 1
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
        j += 1
    block = src[start:j - 1]
    out = []
    slide = 0
    for line in block.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("narrate "):
            # narration belongs to the preceding card
            pass
        else:
            slide += 1
        for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', s):
            text = m.group(1).replace('\\"', '"').replace("\\\\", "\\")
            if HAN.search(text):
                out.append((slide, text))
    return out


def build_dictionary(words):
    entries = {}
    for w in words:
        t = w.get("traditional", "")
        if not t or w.get("pos") == "sentence":
            continue
        if any(c in PUNCT for c in t):
            continue
        if len(t) > 8:
            continue
        # Keep the first lexicon entry for a surface.  Homographs such as 好
        # have two entries; the first is the common adjective/adverb reading.
        if t not in entries:
            entries[t] = w
    return entries


def tokenize(text, entries):
    maxlen = max((len(k) for k in entries), default=0)
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in PUNCT:
            i += 1
            continue
        hit = None
        for length in range(min(maxlen, len(text) - i), 0, -1):
            sub = text[i:i + length]
            if sub in entries:
                hit = sub
                break
        if hit:
            out.append((hit, entries[hit]))
            i += len(hit)
        else:
            # Preserve an unknown character so the report can flag it.
            out.append((ch, None))
            i += 1
    return out


def lesson_words(bundles_dir, lesson_id, entries):
    path = os.path.join(bundles_dir, lesson_id + ".glon")
    if not os.path.exists(path):
        return [], {}
    src = open(path, encoding="utf-8").read()
    occurrences = {}
    for slide, text in card_slide_strings(src):
        for surface, word in tokenize(text, entries):
            if word is None:
                continue
            key = word["id"]
            rec = occurrences.setdefault(key, {
                "lexId": key, "word": word.get("traditional", surface),
                "jyutping": word.get("jyutping", ""), "gloss": word.get("gloss", ""),
                "pos": word.get("pos", ""), "audio": word.get("audio", ""),
                "slides": [], "count": 0,
            })
            rec["count"] += 1
            if slide not in rec["slides"]:
                rec["slides"].append(slide)
    return list(occurrences.values()), occurrences


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lesson-id", required=True)
    ap.add_argument("--bundles", required=True)
    ap.add_argument("--lexicon", required=True)
    ap.add_argument("--curriculum", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    lex = load_json(args.lexicon)
    cur = load_json(args.curriculum)
    entries = build_dictionary(lex["words"])
    order = curriculum_lessons(cur)
    if args.lesson_id not in order:
        print("lesson not in curriculum: " + args.lesson_id, file=sys.stderr)
        return 2
    idx = order.index(args.lesson_id)
    prior = order[:idx]

    known = {}
    for lid in prior:
        words, _ = lesson_words(args.bundles, lid, entries)
        for rec in words:
            known[rec["lexId"]] = lid

    words, occ = lesson_words(args.bundles, args.lesson_id, entries)
    new = []
    familiar = []
    audio_dir = os.path.join(os.path.dirname(os.path.abspath(args.bundles)), "audio")
    manifest_path = os.path.join(audio_dir, "manifest.json")
    manifest = load_json(manifest_path) if os.path.exists(manifest_path) else {"entries": []}
    by_id = {e.get("resourceId"): e for e in manifest.get("entries", [])}

    for rec in sorted(words, key=lambda r: (min(r["slides"] or [10**9]), -r["count"], r["lexId"])):
        audio = rec.get("audio", "")
        entry = by_id.get(audio)
        rec["audioFile"] = entry.get("file") if entry else ""
        rec["audioExists"] = bool(entry and os.path.exists(os.path.join(audio_dir, entry.get("file", ""))))
        if rec["lexId"] in known:
            rec["firstKnownLesson"] = known[rec["lexId"]]
            familiar.append(rec)
        else:
            new.append(rec)

    result = {
        "lessonId": args.lesson_id,
        "curriculumIndex": idx,
        "priorLessons": len(prior),
        "dictionaryEntries": len(entries),
        "knownWordCount": len(known),
        "newCandidates": new,
        "familiar": familiar,
        "note": "Advisory extraction. The author selects the lesson vocabulary; words only in explain text and words without an existing lexicon/audio entry need curation.",
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("new candidates %d, familiar %d; wrote %s" % (len(new), len(familiar), args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
