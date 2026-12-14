#!/usr/bin/env python3
"""Automated validation of Jyutping, character alignment, meanings and audio.

Checks every target-bearing lesson card (or all curriculum lessons with
--all-lessons):

* alignment exists and token surfaces concatenate exactly to the target;
* every Han character in the target is covered by a token with a lexicon entry;
* token surface matches the lexicon Traditional/Simplified form;
* character count equals syllable count per token (no missing/extra syllables);
* every Jyutping syllable ends with a valid Cantonese tone number 1-6;
* word entries' per-character readings agree with the word's Jyutping;
* exact sentence lexicon entries agree with the word-level aligned Jyutping;
* card English meaning is present and agrees with an exact sentence lexicon
  gloss when one exists;
* target/word audio exists in the manifest, its recording text matches the
  target (documented spelling variants excepted), and the file exists;
* target-language narration segments exist and their manifest text matches.

It also reports wider-curriculum warnings where sentence-level lexicon entries
differ from their stored per-character base readings (these may be legitimate
contextual tone changes such as 餓餓哋 ngo6 ngo2 dei2, so they are review
warnings unless the entry is used as a card target and fails a hard check).

Usage:
  validate_jyutping.py --preview /var/tmp/glon-fsi-vocab-01-preview \
      [--lesson fsi-original-25-day-01 --lesson fsi-original-25-day-01-fast] \
      [--all-lessons] [--selection PATH] [--json OUT]
"""
import argparse
import json
import os
import re
import sys

HAN = re.compile(r"[\u3400-\u9fff]")
PUNCT = ",.;:!?，。！？；：、—–-()[]「」『』…“”‘’\"'"
TONE = re.compile(r"[1-6]$")


def load_json(path):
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
    info = {"kind": kind, "line": line, "target": "", "english": "",
            "audio": "", "lex": ""}
    if kind == "introduce" and len(qs) >= 4:
        info.update(target=qs[0], english=qs[1], lex=qs[2], audio=qs[3])
    elif kind == "listen" and len(qs) >= 3:
        info.update(target=qs[0], english=qs[1], audio=qs[2])
    elif kind == "recall" and len(qs) >= 4:
        info.update(target=qs[1], english=qs[2], audio=qs[3])
    elif kind == "build":
        close = line.find("]")
        if close >= 0:
            rest = quoted(line[close + 1:])
            if len(rest) >= 3:
                info.update(target=rest[0], english=rest[1], audio=rest[2])
    elif kind == "character" and len(qs) >= 2:
        info.update(target=qs[0], lex=qs[1])
    return info


def clip(s):
    return (s or "").strip(PUNCT)


def syllables(jyutping):
    out = []
    for tok in re.split(r"\s+", (jyutping or "").strip()):
        tok = clip(tok)
        if tok and re.search(r"[A-Za-z]", tok):
            out.append(tok)
    return out


def norm_english(s):
    return re.sub(r"[\s.!?。！？]+$", "", (s or "").strip()).lower()


def norm_audio_text(s):
    return re.sub(r"[\s,.;:!?，。！？；：、—–\-()\[\]「」『』…\"\']+", "", s or "")


def validate_word_entry(word, errors, location, check_characters=True):
    """Validate one lexicon word entry; append errors as (location, code, detail)."""
    if not word:
        errors.append((location, "lexicon_word_missing", ""))
        return False
    traditional = word.get("traditional", "")
    jyutping = word.get("jyutping", "")
    chars = [c for c in HAN.findall(traditional)]
    syls = syllables(jyutping)
    ok = True
    if not jyutping:
        errors.append((location, "jyutping_missing", word.get("id", "")))
        ok = False
    if len(syls) != len(chars):
        errors.append((location, "character_syllable_count_mismatch",
                       "%s surface=%d syllables=%d jyutping=%r" %
                       (word.get("id"), len(chars), len(syls), jyutping)))
        ok = False
    for syl in syls:
        if not TONE.search(syl) or not re.match(r"^[a-z]+[1-6]$", syl):
            errors.append((location, "invalid_tone_number",
                           "%s syllable=%r" % (word.get("id"), syl)))
            ok = False
    if check_characters and word.get("characters"):
        c_entries = word["characters"]
        c_chars = [c.get("char") for c in c_entries]
        if c_chars != chars:
            errors.append((location, "character_sequence_mismatch",
                           "%s characters=%r surface=%r" % (word.get("id"), c_chars, chars)))
            ok = False
        c_jyuts = [clip(c.get("jyutping")) for c in c_entries]
        for i, c in enumerate(c_entries):
            if not c.get("jyutping"):
                errors.append((location, "character_reading_missing",
                               "%s character=%r" % (word.get("id"), c.get("char"))))
                ok = False
            elif len(c_jyuts) == len(syls) and c_jyuts != syls:
                if c_jyuts[i] != syls[i]:
                    errors.append((location, "character_tone_mismatch",
                                   "%s character=%r char=%r word=%r" %
                                   (word.get("id"), c.get("char"), c_jyuts[i], syls[i])))
                    ok = False
    return ok


def validate_lesson(preview, lex, words, manifest, lesson_id, variant_map,
                    selection, errors, warnings, stats):
    bundle = os.path.join(preview, "bundles", lesson_id + ".glon")
    if not os.path.exists(bundle):
        return
    cards = [parse_card(x) for x in parse_bundle(bundle)]
    align = (lex.get("lessons", {}).get(lesson_id) or {}).get("phrases", {})
    sentence_entries = {w.get("traditional"): w for w in lex.get("words", [])
                        if w.get("pos") == "sentence" and w.get("traditional")}
    words_by_surface = {}
    for w in lex.get("words", []):
        for key in ("traditional", "simplified"):
            if w.get(key) and w[key] not in words_by_surface:
                words_by_surface[w[key]] = w
    stats["lessons"] += 1
    if not align:
        warnings.append((lesson_id, "lesson_has_no_word_alignment", ""))
    for slide, card in enumerate(cards, 1):
        target = card["target"]
        if not target:
            continue
        stats["target_cards"] += 1
        location = "%s slide %d" % (lesson_id, slide)
        ph = align.get(str(slide))
        if ph:
            tokens = ph.get("tokens") or []
        else:
            # Single-word or sentence targets resolve directly through the
            # surface lexicon when no explicit alignment is recorded.
            direct = words_by_surface.get(target)
            if direct:
                tokens = [{"surface": target, "lexId": direct["id"]}]
            else:
                if align:
                    errors.append((location, "alignment_missing", target))
                continue
        tokens = tokens
        surfaces = "".join(t.get("surface", "") for t in tokens)
        if surfaces != target:
            errors.append((location, "alignment_surface_mismatch",
                           "%r != %r" % (surfaces, target)))
        rendered = []
        covered = []
        for tok in tokens:
            surface = tok.get("surface", "")
            lex_id = tok.get("lexId", "")
            surface_han = HAN.findall(surface)
            if not surface_han:
                continue
            if not lex_id:
                errors.append((location, "missing_character_reading",
                               "surface=%r target=%r" % (surface, target)))
                continue
            covered.extend(surface_han)
            word = words.get(lex_id)
            if not word:
                errors.append((location, "missing_lexicon_entry",
                               "surface=%r lexId=%r" % (surface, lex_id)))
                continue
            if surface not in (word.get("traditional"), word.get("simplified")):
                errors.append((location, "surface_lexicon_mismatch",
                               "surface=%r lexId=%r lexicon=%r" %
                               (surface, lex_id, word.get("traditional"))))
            word_errors = []
            is_sentence_word = word.get("pos") == "sentence"
            validate_word_entry(word, word_errors, location, check_characters=not is_sentence_word)
            for loc, code, detail in word_errors:
                errors.append((loc, code + ":" + surface, detail))
            syls = syllables(word.get("jyutping", ""))
            rendered.extend(syls)
        target_han = HAN.findall(target)
        if len(rendered) != len(target_han):
            errors.append((location, "missing_or_extra_syllables",
                           "target=%r han=%d syllables=%d rendered=%r" %
                           (target, len(target_han), len(rendered), " ".join(rendered))))
        if len(covered) != len(target_han):
            missing = list(target_han)
            for ch in covered:
                if ch in missing:
                    missing.remove(ch)
            if missing:
                errors.append((location, "missing_characters",
                               "target=%r uncovered=%r" % (target, "".join(missing))))
        # Compare exact sentence lexicon entry (if present) with the word-level
        # aligned reading; this catches sentence-entry tone errors such as bat6.
        sent = sentence_entries.get(target)
        if sent:
            validate_word_entry(sent, errors, location, check_characters=False)
            ss = syllables(sent.get("jyutping", ""))
            if rendered and ss and ss != rendered:
                errors.append((location, "sentence_entry_reading_mismatch",
                               "target=%r sentence=%r aligned=%r" %
                               (target, " ".join(ss), " ".join(rendered))))
            if card.get("english") and sent.get("gloss"):
                if norm_english(card["english"]) != norm_english(sent["gloss"]):
                    warnings.append((location, "english_paraphrase_difference",
                                     "card=%r lexicon=%r" % (card["english"], sent["gloss"])))
        if card["kind"] in ("introduce", "listen", "recall", "build") and not card.get("english"):
            errors.append((location, "english_meaning_missing", target))
        # Audio target consistency + file existence.
        audio_id = card.get("audio") or (target if card["kind"] in ("introduce", "listen") else "")
        audio_resolved = audio_id
        if audio_id and audio_id not in manifest:
            w_audio = words_by_surface.get(audio_id)
            if w_audio and w_audio.get("audio") in manifest:
                audio_resolved = w_audio["audio"]
        if audio_resolved:
            entry = manifest.get(audio_resolved)
            if not entry:
                errors.append((location, "audio_missing_from_manifest",
                               "%s target=%r" % (audio_id, target)))
            else:
                expected = variant_map.get(target, target)
                if norm_audio_text(entry.get("text")) != norm_audio_text(expected):
                    errors.append((location, "audio_text_mismatch",
                                   "%s manifest=%r target=%r" %
                                   (audio_resolved, entry.get("text"), target)))
                elif norm_audio_text(entry.get("text")) != norm_audio_text(target):
                    warnings.append((location, "documented_audio_variant",
                                     "%r for %r" % (entry.get("text"), target)))
                f = os.path.join(preview, "audio", entry.get("file", ""))
                if not os.path.exists(f):
                    errors.append((location, "audio_file_missing", f))
        for tok in tokens:
            word = words.get(tok.get("lexId"))
            if word and word.get("audio"):
                e = manifest.get(word["audio"])
                if not e:
                    errors.append((location, "word_audio_missing",
                                   "%s %s" % (word["audio"], word.get("traditional"))))
                elif (norm_audio_text(e.get("text")) != norm_audio_text(word.get("traditional")) and
                      norm_audio_text(e.get("text")) != norm_audio_text(variant_map.get(word.get("traditional")))):
                    errors.append((location, "word_audio_text_mismatch",
                                   "%s manifest=%r word=%r" %
                                   (word["audio"], e.get("text"), word.get("traditional"))))
    # Narration sidecar checks.
    side_path = os.path.join(preview, "narration", lesson_id + ".json")
    if os.path.exists(side_path):
        side = load_json(side_path)
        for card in side.get("cards", []):
            for seg in card.get("segments", []):
                if seg.get("lang") != "yue":
                    continue
                entry = manifest.get(seg.get("audio"))
                if not entry:
                    errors.append(("%s narration slide %s" % (lesson_id, card.get("slide")),
                                   "narration_audio_missing", seg.get("audio")))
                elif entry.get("text") != seg.get("text"):
                    errors.append(("%s narration slide %s" % (lesson_id, card.get("slide")),
                                   "narration_text_mismatch",
                                   "%r != %r" % (entry.get("text"), seg.get("text"))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", default="/var/tmp/glon-fsi-vocab-01-preview")
    ap.add_argument("--lesson", action="append", default=[])
    ap.add_argument("--all-lessons", action="store_true")
    ap.add_argument("--selection", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    selection_path = args.selection or os.path.join(
        root, "vocabulary", "fsi-original-25-day-01-selection.json")
    selection = load_json(selection_path) if os.path.exists(selection_path) else {}
    lex = load_json(os.path.join(args.preview, "lexicon.json"))
    words = {w["id"]: w for w in lex.get("words", [])}
    manifest = {e["resourceId"]: e for e in
                load_json(os.path.join(args.preview, "audio", "manifest.json")).get("entries", [])}
    variant_map = {}
    for relink in selection.get("audioRelink", []):
        if relink.get("word") and relink.get("sourceText"):
            variant_map[relink["word"]] = relink["sourceText"]
    levels = []
    if args.lesson:
        levels = args.lesson
    elif args.all_lessons:
        cur = load_json(os.path.join(args.preview, "student", "curriculum.json"))
        def walk(x):
            if isinstance(x, dict):
                if x.get("id") and ("bundle" in x or "sourceSession" in x):
                    levels.append(x["id"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(cur)
    else:
        levels = ["fsi-original-25-day-01", "fsi-original-25-day-01-fast"]
    errors, warnings = [], []
    stats = {"lessons": 0, "target_cards": 0}
    for lid in levels:
        validate_lesson(args.preview, lex, words, manifest, lid, variant_map,
                        selection, errors, warnings, stats)

    # Validate explicit preview lexicon updates/additions from selection.
    for addition in selection.get("lexiconAdditions", []):
        word = words.get(addition.get("id"))
        if not word:
            errors.append(("selection", "lexicon_addition_missing", addition.get("id")))
        else:
            validate_word_entry(word, errors, "selection addition " + str(addition.get("id")))
    for update in selection.get("lexiconUpdates", []):
        word = words.get(update.get("id"))
        if not word:
            errors.append(("selection", "lexicon_update_missing", update.get("id")))
        else:
            for k, v in (update.get("set") or {}).items():
                if word.get(k) != v:
                    errors.append(("selection", "lexicon_update_not_applied",
                                   "%s %s=%r expected=%r" % (update.get("id"), k, word.get(k), v)))
            validate_word_entry(word, errors, "selection update " + str(update.get("id")),
                                check_characters=False)
    # Reliable required_readings from authoring correction records.
    data_dir = os.path.join(root, "data")
    if os.path.isdir(data_dir):
        for fn in sorted(os.listdir(data_dir)):
            if not fn.endswith(".json"):
                continue
            try:
                d = load_json(os.path.join(data_dir, fn))
            except Exception:
                continue
            for term, reading in (d.get("required_readings") or {}).items():
                for w in lex.get("words", []):
                    if w.get("traditional") == term and w.get("pos") != "sentence":
                        if syllables(w.get("jyutping", "")) != syllables(reading):
                            errors.append(("required_readings " + fn,
                                           "required_reading_mismatch",
                                           "%s lexicon=%r required=%r" %
                                           (term, w.get("jyutping"), reading)))

    # Validate teacher pronunciation-review provenance and count remaining
    # unresolved sentence-level discrepancies. Accepted/corrected decisions
    # are honoured; deferred ones remain visibly pending.
    for w in lex.get("words", []):
        pr = w.get("pronunciationReview")
        if not pr:
            continue
        cj = [clip(c.get("jyutping")) for c in (w.get("characters") or [])]
        sj = syllables(w.get("jyutping", ""))
        for dec in pr.get("decisions", []):
            idx = dec.get("charIndex")
            if not isinstance(idx, int) or idx < 0 or idx >= len(cj):
                errors.append((w.get("id"), "pronunciation_provenance_bad_index", str(dec)))
                continue
            if dec.get("char") and w["characters"][idx].get("char") != dec.get("char"):
                errors.append((w.get("id"), "pronunciation_provenance_char_mismatch", str(dec)))
            if dec.get("decision") not in ("accepted", "corrected", "deferred"):
                errors.append((w.get("id"), "pronunciation_provenance_bad_decision", str(dec)))
            expected_result = dec.get("resultReading")
            if expected_result and idx < len(sj) and sj[idx] != expected_result:
                errors.append((w.get("id"), "pronunciation_provenance_reading_mismatch",
                               "charIndex=%s stored=%r decision=%r" % (idx, sj[idx], expected_result)))

    # Wider-curriculum warnings: sentence entries whose stored Jyutping differs
    # from their per-character base readings; many are legitimate tone changes.
    sentence_unresolved = 0
    sentence_deferred = 0
    sentence_reviewed = 0
    examples = []
    for w in lex.get("words", []):
        if w.get("pos") != "sentence" or not w.get("characters"):
            continue
        cj = [clip(c.get("jyutping")) for c in w["characters"]]
        sj = syllables(w.get("jyutping", ""))
        if cj == sj:
            continue
        dec_by_idx = {}
        for d in (w.get("pronunciationReview") or {}).get("decisions", []):
            if isinstance(d.get("charIndex"), int):
                dec_by_idx[d["charIndex"]] = d
        unresolved = []
        entry_deferred = False
        entry_reviewed = False
        for i in range(min(len(cj), len(sj))):
            if cj[i] == sj[i]:
                continue
            dec = dec_by_idx.get(i)
            if dec and dec.get("decision") in ("accepted", "corrected") and dec.get("resultReading") == sj[i]:
                entry_reviewed = True
            elif dec and dec.get("decision") == "deferred":
                entry_deferred = True
            else:
                unresolved.append((w["characters"][i].get("char"), cj[i], sj[i]))
        if entry_reviewed and not unresolved and not entry_deferred:
            sentence_reviewed += 1
        elif entry_deferred:
            sentence_deferred += 1
            if len(examples) < 12:
                examples.append((w.get("id"), "deferred", unresolved or [(w["characters"][i].get("char"), cj[i], sj[i]) for i in range(min(len(cj), len(sj))) if cj[i] != sj[i]]))
        else:
            sentence_unresolved += 1
            if len(examples) < 12:
                examples.append((w.get("id"), "unresolved", unresolved))

    for w in warnings:
        print("WARN", w[0], w[1], w[2])
    from collections import Counter
    if errors:
        for code, count in sorted(Counter(e[1].split(":")[0] for e in errors).items()):
            print("ERROR-COUNT %s: %d" % (code, count))
    for e in errors:
        if len(errors) <= 40:
            print("ERROR", e[0], e[1], e[2])
    print("Validated %d lesson(s), %d target cards." % (stats["lessons"], stats["target_cards"]))
    print("Sentence lexicon pronunciation review: %d accepted/corrected entries, %d deferred, %d unresolved (of %d differing entries; many differences are legitimate tone changes)" %
          (sentence_reviewed, sentence_deferred, sentence_unresolved,
           sentence_reviewed + sentence_deferred + sentence_unresolved))
    for ex in examples:
        print("  REVIEW", ex)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"stats": stats, "errors": errors, "warnings": warnings,
                       "sentence_review_candidates": sentence_unresolved,
                       "sentence_review_deferred": sentence_deferred,
                       "sentence_review_reviewed": sentence_reviewed,
                       "examples": examples}, f, ensure_ascii=False, indent=2)
            f.write("\n")
    if errors:
        print("JYUTPING_VALIDATION_FAILED: %d error(s)" % len(errors))
        return 1
    print("JYUTPING_VALIDATION_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
