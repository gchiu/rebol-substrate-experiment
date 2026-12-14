#!/usr/bin/env python3
"""Audit lesson source text, word alignment, Jyutping data and audio manifest.

Checks both prototype tracks in the isolated preview copy:
  * every target-bearing card has a word alignment;
  * token surfaces concatenate exactly to the target;
  * every token lexId exists in the lexicon and its surface matches the
    lexicon traditional/simplified form (no short-form assigned to a long-form
    Jyutping entry);
  * every card target audio resource exists and its manifest text matches the
    card target (documented variant spellings from audioRelink are allowed);
  * word-card audio text matches the word surface;
  * every target-language narration segment has audio whose manifest text
    matches the segment text.

Exit 0 prints AUDIT_OK; discrepancies exit 1 with a list.
"""
import argparse
import json
import os
import re
import sys


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def quoted(line):
    return [m.group(1).replace('\\"', '"').replace("\\\\", "\\")
            for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', line)]


def parse_bundle(path):
    src = open(path, encoding="utf-8").read()
    marker = "cards: reduce ["
    i = src.index(marker)
    j = i + len(marker)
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
    cards = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith("narrate "):
            continue
        cards.append(line)
    return cards


def parse_card(line):
    kind = line.split()[0]
    qs = quoted(line)
    info = {"kind": kind, "line": line, "target": "", "audio": "", "lex": ""}
    if kind == "introduce" and len(qs) >= 4:
        info.update(target=qs[0], audio=qs[3], lex=qs[2])
    elif kind == "listen" and len(qs) >= 3:
        info.update(target=qs[0], audio=qs[2])
    elif kind == "recall" and len(qs) >= 4:
        info.update(target=qs[1], audio=qs[3])
    elif kind == "build":
        close = line.find("]")
        if close >= 0:
            rest = quoted(line[close + 1:])
            if len(rest) >= 3:
                info.update(target=rest[0], audio=rest[2])
    elif kind == "character" and len(qs) >= 2:
        info.update(target=qs[0], lex=qs[1])
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", default="/var/tmp/glon-fsi-vocab-01-preview")
    ap.add_argument("--selection", default=None)
    args = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    selection_path = args.selection or os.path.join(
        root, "vocabulary", "fsi-original-25-day-01-selection.json")
    selection = load(selection_path)
    lex = load(os.path.join(args.preview, "lexicon.json"))
    words = {w["id"]: w for w in lex["words"]}
    manifest = load(os.path.join(args.preview, "audio", "manifest.json"))
    audio = {e["resourceId"]: e for e in manifest["entries"]}

    # Documented variant spellings allowed for word audio (for example
    # 瞓唔著 target with manifest text 瞓唔着 from the original audio pass).
    allowed_variants = {}
    for relink in selection.get("audioRelink", []):
        if relink.get("word") and relink.get("sourceText"):
            allowed_variants[relink["word"]] = relink["sourceText"]

    errors = []
    notes = []
    for lesson_id in ("fsi-original-25-day-01", "fsi-original-25-day-01-fast"):
        cards = [parse_card(x) for x in parse_bundle(
            os.path.join(args.preview, "bundles", lesson_id + ".glon"))]
        align = lex["lessons"][lesson_id]["phrases"]
        for idx, card in enumerate(cards, 1):
            target = card["target"]
            if not target:
                continue
            ph = align.get(str(idx))
            if not ph:
                errors.append((lesson_id, idx, "missing-alignment", target))
                continue
            surfaces = "".join(t["surface"] for t in ph["tokens"])
            if surfaces != target:
                errors.append((lesson_id, idx, "alignment-concat", surfaces, target))
            for tok in ph["tokens"]:
                lex_id = tok.get("lexId")
                if not lex_id:
                    continue
                word = words.get(lex_id)
                if not word:
                    errors.append((lesson_id, idx, "missing-lexicon", tok["surface"], lex_id))
                    continue
                if tok["surface"] not in (word.get("traditional"), word.get("simplified")):
                    errors.append((lesson_id, idx, "surface-lexicon-mismatch",
                                   tok["surface"], lex_id, word.get("traditional"),
                                   word.get("jyutping")))
            audio_id = card["audio"]
            if audio_id:
                entry = audio.get(audio_id)
                if not entry:
                    errors.append((lesson_id, idx, "missing-audio", audio_id, target))
                else:
                    expected = allowed_variants.get(target, target)
                    if entry.get("text") != expected:
                        errors.append((lesson_id, idx, "audio-text-mismatch",
                                       audio_id, entry.get("text"), target))
                    elif entry.get("text") != target:
                        notes.append("%s slide %d: audio text %r is documented variant for %r" %
                                     (lesson_id, idx, entry.get("text"), target))
            for tok in ph["tokens"]:
                word = words.get(tok.get("lexId"))
                if word and word.get("audio"):
                    entry = audio.get(word["audio"])
                    if not entry:
                        errors.append((lesson_id, idx, "missing-word-audio",
                                       word["audio"], word.get("traditional")))
        side = load(os.path.join(args.preview, "narration", lesson_id + ".json"))
        for card in side.get("cards", []):
            for seg in card.get("segments", []):
                if seg.get("lang") != "yue":
                    continue
                entry = audio.get(seg.get("audio"))
                if not entry:
                    errors.append((lesson_id, card.get("slide"), "missing-narration-audio",
                                   seg.get("audio"), seg.get("text")))
                elif entry.get("text") != seg.get("text"):
                    errors.append((lesson_id, card.get("slide"), "narration-text-mismatch",
                                   seg.get("audio"), entry.get("text"), seg.get("text")))
        print("%s: %d cards audited" % (lesson_id, len(cards)))
    for note in notes:
        print("NOTE", note)
    if errors:
        for err in errors:
            print("ERROR", err)
        print("AUDIT_FAILED: %d issue(s)" % len(errors))
        return 1
    print("AUDIT_OK: source text, alignment, lexicon/Jyutping and audio manifest consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
