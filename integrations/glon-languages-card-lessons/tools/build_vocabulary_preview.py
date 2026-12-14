#!/usr/bin/env python3
"""Build the GL-LANGUAGES-VOCABULARY-01 preview lesson from the baseline.

Inputs:
  --source       baseline lesson .glon (fsi-original-25-day-01)
  --old-sidecar  baseline narration sidecar
  --old-roles    baseline prompt-roles sidecar
  --selection    curated vocabulary selection JSON
  --lexicon      preview lexicon.json (updated in place through the preview arg)
  --curriculum   preview student/curriculum.json (updated in place)
  --preview      preview web root copy
  --vocab-dir    repository output directory for lesson/sidecar/alignment records

The baseline cards are preserved verbatim.  Vocabulary cards are inserted
before the first sentence; both tracks keep the same curriculum lesson id and
the same lexicon word ids.  The fast track omits the familiar-word exercise
triplets only.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import sys

PUNCT = set("，。！？、；：「」『』（）()，,.!?;: \n\t“”‘’…—-")
HAN = re.compile(r"[\u3400-\u9fff]")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def q(text):
    """Lesson source strings have no literal double quotes."""
    return str(text).replace('"', "'").replace("\\", "/")


def apply_source_corrections(text, selection):
    """Apply prototype-only source-content corrections (see selection JSON)."""
    out = str(text)
    for corr in selection.get("sourceCorrections", []):
        if corr.get("from") and corr["from"] in out:
            out = out.replace(corr["from"], corr["to"])
        if corr.get("fromAudio") and corr["fromAudio"] in out:
            out = out.replace(corr["fromAudio"], corr["toAudio"])
    for corr in selection.get("textCorrections", []):
        if corr.get("from") and corr["from"] in out:
            out = out.replace(corr["from"], corr["to"])
    return out


def apply_corrections_deep(obj, selection):
    if isinstance(obj, str):
        return apply_source_corrections(obj, selection)
    if isinstance(obj, list):
        return [apply_corrections_deep(x, selection) for x in obj]
    if isinstance(obj, dict):
        return {k: apply_corrections_deep(v, selection) for k, v in obj.items()}
    return obj


def quoted(line):
    return [m.group(1).replace('\\"', '"').replace("\\\\", "\\")
            for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', line)]


def parse_card(line):
    kind = line.split()[0]
    info = {"kind": kind, "target": "", "english": "", "audio": "", "lex": ""}
    qs = quoted(line)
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


def parse_lesson(path):
    src = open(path, encoding="utf-8").read()
    marker = "cards: reduce ["
    i = src.index(marker)
    prefix = src[:i]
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
        s = raw.strip()
        if not s:
            continue
        if s.startswith("narrate "):
            if cards:
                cards[-1]["narrate"].append(s)
        else:
            cards.append({"line": s, "narrate": [], "old_index": len(cards) + 1})
    return prefix, cards, src


def card_from_line(line, narrate=None):
    c = {"line": line, "narrate": list(narrate or [])}
    c.update(parse_card(line))
    return c


def fnv_bundle_hash(text):
    h = 2166136261
    data = text.encode("utf-16-le")
    for k in range(0, len(data), 2):
        unit = data[k] | (data[k + 1] << 8)
        h ^= unit
        h = (h * 16777619) & 0xffffffff
    return "%08x" % h


def lesson_text(prefix, cards):
    lines = prefix.rstrip("\n").splitlines()
    lines.append("cards: reduce [")
    for c in cards:
        lines.append("  " + c["line"])
        for n in c["narrate"]:
            lines.append("  " + n)
    lines.append("]")
    return "\n".join(lines) + "\n"


def build_track(old_cards, selection, familiar, lex_by_word):
    """Return (new_cards, old_to_new). familiar=True keeps all words."""
    new = []
    mapping = {}

    def add_old(idx):
        src = old_cards[idx - 1]
        line = apply_source_corrections(src["line"], selection)
        narrate = [apply_source_corrections(n, selection) for n in src["narrate"]]
        c = card_from_line(line, narrate)
        c["old_index"] = idx
        new.append(c)
        mapping[idx] = len(new)

    def add(line):
        new.append(card_from_line(line))

    add_old(1)
    add('explain "New words first: listen and repeat, then recall each word before the sentences."')
    words = list(selection["core"]) + (list(selection["familiar"]) if familiar else [])
    for w in words:
        gloss = w.get("short") or w["gloss"]
        # The preview wasm has a fixed code-cell budget; one introduce
        # (recognition: word + audio) and one recall (English cue -> Cantonese)
        # fit both tracks.  A separate listen card is omitted for that reason.
        add('introduce "%s" "%s" "%s" "%s"' % (q(w["word"]), q(gloss), q(w["lexId"]), q(w["audio"])))
        add('recall "%s" "%s" "%s" "%s"' % (q(gloss), q(w["word"]), q(gloss), q(w["audio"])))
    if selection.get("glossOnly"):
        parts = []
        for g in selection["glossOnly"]:
            word = lex_by_word.get(g["word"])
            if not word or not word.get("jyutping"):
                raise SystemExit("gloss-only word missing from lexicon: %s" % g["word"])
            if g.get("jyutping") and g["jyutping"] != word["jyutping"]:
                teacher_corrected = bool(word.get("audioApproved")) and bool(
                    (word.get("audioProvenance") or {}).get("jyutpingCorrected"))
                if not teacher_corrected:
                    raise SystemExit("gloss-only Jyutping mismatch for %s: selection %r != lexicon %r" %
                                     (g["word"], g["jyutping"], word["jyutping"]))
            parts.append("%s (%s) %s" % (g["word"], word["jyutping"], word["gloss"]))
        text = "Also in this lesson: " + "; ".join(parts) + "."
        add('explain "%s"' % q(text))
    add('build [ "雖然" "眼瞓" ] "雖然眼瞓" "although sleepy" ""')
    add('build [ "但係" "瞓唔著" ] "但係瞓唔著" "but cannot get to sleep" ""')
    for idx in range(2, len(old_cards) + 1):
        add_old(idx)
        if idx == 8:
            add('build [ "雖然" "香港" "天氣" "好熱" "但係" "我" "唔鍾意" "游水" ] "雖然香港天氣好熱，但係我唔鍾意游水。" "Although Hong Kong is very hot, I do not like swimming." "fsi25c-s-dea42b52a8"')
    return new, mapping


def map_sidecar(old, mapping, bundle_hash, content_id, fast=False):
    out = dict(old)
    out["lessonId"] = content_id
    out["bundleHash"] = bundle_hash
    cards = []
    for card in old.get("cards", []):
        old_slide = card.get("slide")
        if old_slide not in mapping:
            continue
        c = dict(card)
        c["slide"] = mapping[old_slide]
        cards.append(c)
    out["cards"] = cards
    goals = dict(old.get("goals") or {})
    conv = list(goals.get("conversational") or [])
    add = "Learn the new words before they appear in sentences."
    if add not in conv:
        conv.insert(0, add)
    goals["conversational"] = conv[:4]
    out["goals"] = goals
    return out


def map_roles(old, mapping, content_id):
    out = dict(old)
    out["lessonId"] = content_id
    cards = []
    for card in old.get("cards", []):
        s = card.get("slide")
        if s in mapping:
            c = dict(card)
            c["slide"] = mapping[s]
            cards.append(c)
    out["cards"] = cards
    return out


def build_dictionary(words):
    entries = {}
    for w in words:
        t = w.get("traditional", "")
        if not t or w.get("pos") == "sentence":
            continue
        if any(c in PUNCT for c in t) or len(t) > 8:
            continue
        if t not in entries:
            entries[t] = w
    return entries


def tokenize_target(target, entries):
    maxlen = max((len(k) for k in entries), default=0)
    out = []
    i = 0
    while i < len(target):
        ch = target[i]
        if ch in PUNCT:
            out.append({"surface": ch, "lexId": "", "role": "punctuation", "segment": 1})
            i += 1
            continue
        hit = None
        for length in range(min(maxlen, len(target) - i), 0, -1):
            sub = target[i:i + length]
            if sub in entries:
                hit = sub
                break
        if hit:
            w = entries[hit]
            out.append({"surface": hit, "lexId": w["id"], "role": "word", "segment": 1})
            i += len(hit)
        else:
            out.append({"surface": ch, "lexId": "", "role": "other", "segment": 1})
            i += 1
    return out


def apply_pronunciation_decisions(lex, decisions_path):
    """Merge teacher-reviewed contextual readings/provenance into the lexicon."""
    if not decisions_path or not os.path.exists(decisions_path):
        return {}
    data = load(decisions_path)
    entries = data.get("entries") or {}
    by_id = {w.get("id"): w for w in lex["words"]}
    for wid, rec in entries.items():
        word = by_id.get(wid)
        if not word:
            raise SystemExit("pronunciation decision entry missing from lexicon: %s" % wid)
        if rec.get("jyutping"):
            word["jyutping"] = rec["jyutping"]
        word["pronunciationReview"] = {
            "reviewId": rec.get("reviewId", "GL-LANGUAGES-PRONUNCIATION-REVIEW-01"),
            "status": rec.get("status", ""),
            "reviewedBy": rec.get("reviewedBy", ""),
            "reviewedAt": rec.get("reviewedAt", ""),
            "originalJyutping": rec.get("originalJyutping", ""),
            "decisions": rec.get("decisions", []),
        }
    return entries


def _tokenised_syllables(jyutping):
    """Return (raw tokens, parsed (prefix, syllable, suffix) per token)."""
    raw_tokens = [p for p in (jyutping or "").split() if p]
    parsed = []
    for raw in raw_tokens:
        m = re.match(r"^([^A-Za-z0-9]*)([A-Za-z0-9]+)([^A-Za-z0-9]*)$", raw)
        if m and re.search(r"[A-Za-z]", m.group(2)):
            parsed.append((m.group(1), m.group(2), m.group(3)))
        else:
            parsed.append((None, None, None))
    return raw_tokens, parsed


def _replace_syllables_preserve(jyutping, replacements):
    """Replace selected character-index syllables, preserving punctuation/spacing."""
    raw_tokens, parsed = _tokenised_syllables(jyutping)
    out = []
    ci = 0
    for raw, (prefix, syl, suffix) in zip(raw_tokens, parsed):
        if syl is not None:
            if ci in replacements:
                raw = prefix + replacements[ci] + suffix
            ci += 1
        out.append(raw)
    return " ".join(out)


def propagate_word_pronunciation_to_sentences(lex, word, provenance):
    """Apply a teacher-approved word reading to sentence lexicon entries containing it.

    Only occurrences whose current sentence reading still matches the word's
    original reading are updated. Occurrences with an existing contextual
    reading difference (for example a legitimate Cantonese tone change) are
    preserved and recorded in provenance; they are never auto-overwritten.
    """
    if not provenance.get("jyutpingCorrected"):
        return
    surface = word.get("traditional") or ""
    new_syls = [x for x in (word.get("jyutping") or "").split() if x]
    old_syls = [x for x in (provenance.get("originalJyutping") or "").split() if x]
    word_han = HAN.findall(surface)
    if not surface or not new_syls or len(word_han) != len(new_syls) or len(old_syls) != len(new_syls):
        return
    needle = "".join(word_han)
    for sent in lex["words"]:
        if sent.get("pos") != "sentence" or not sent.get("characters"):
            continue
        han = HAN.findall(sent.get("traditional", ""))
        hay = "".join(han)
        old_jy = sent.get("jyutping", "")
        raw_tokens, parsed = _tokenised_syllables(old_jy)
        current_syls = [syl for _, syl, _ in parsed if syl is not None]
        replacements = {}
        preserved = []
        start = 0
        while True:
            idx = hay.find(needle, start)
            if idx < 0:
                break
            start = idx + max(1, len(needle))
            if len(current_syls) != len(han):
                break
            current = current_syls[idx:idx + len(needle)]
            if current == new_syls:
                # Already updated by an earlier application of this approval.
                continue
            if current == old_syls:
                for k, syl in enumerate(new_syls):
                    if idx + k < len(han):
                        replacements[idx + k] = syl
            else:
                preserved.append({
                    "charIndex": idx,
                    "sentenceReading": " ".join(current),
                    "wordOriginalReading": " ".join(old_syls),
                    "wordApprovedReading": " ".join(new_syls),
                })
        if not replacements and not preserved:
            continue
        new_jy = _replace_syllables_preserve(old_jy, replacements)
        changed = new_jy != old_jy
        for pos, syl in replacements.items():
            if pos < len(sent["characters"]):
                if sent["characters"][pos].get("jyutping") != syl:
                    sent["characters"][pos]["jyutping"] = syl
                    changed = True
        update = {
            "lexId": word.get("id"), "word": surface,
            "reviewedBy": provenance.get("approvedBy", ""),
            "reviewedAt": provenance.get("approvedAt", ""),
            "resourceId": provenance.get("resourceId", ""),
            "jyutping": " ".join(new_syls),
        }
        if preserved:
            update["preservedContextualOccurrences"] = preserved
        if changed:
            sent["jyutping"] = new_jy
            sent.setdefault("contextualPronunciationUpdates", []).append(update)
        if preserved:
            existing = sent.setdefault("contextualPronunciationPreserved", [])
            if not any(x.get("resourceId") == update["resourceId"] and
                       x.get("lexId") == update["lexId"] for x in existing):
                existing.append(update)


def apply_approved_teacher_recordings(lex, preview_root):
    """Re-apply teacher-approved recordings/provenance to generated lexicon."""
    path = os.path.join(preview_root, "pronunciation-review", "recordings.json")
    if not os.path.exists(path):
        return []
    data = load(path)
    applied = []
    by_id = {w.get("id"): w for w in lex["words"]}
    for lex_id, rec in (data.get("entries") or {}).items():
        if rec.get("status") != "approved" or not rec.get("approved"):
            continue
        word = by_id.get(lex_id)
        if not word:
            continue
        syls = (rec.get("jyutping") or "").split()
        if syls:
            word["jyutping"] = " ".join(syls)
            chars = word.get("characters") or []
            if len(chars) == len(syls):
                for c, syl in zip(chars, syls):
                    c["jyutping"] = syl
        word["audio"] = rec.get("resourceId", "")
        word["audioMissing"] = False
        word["audioSource"] = "teacher"
        word["audioApproved"] = True
        word["audioApprovedAt"] = rec.get("approvedAt", "")
        word["audioApprovedBy"] = rec.get("approvedBy", "")
        word["audioStatus"] = "approved"
        word["audioProvenance"] = rec.get("provenance") or {
            "source": "teacher", "method": rec.get("method", "browser-recording-wav"),
            "resourceId": rec.get("resourceId", ""), "lexId": lex_id,
            "recordedBy": rec.get("recordedBy", ""), "recordedAt": rec.get("recordedAt", ""),
            "approvedBy": rec.get("approvedBy", ""), "approvedAt": rec.get("approvedAt", ""),
            "originalJyutping": rec.get("originalJyutping", ""),
            "recordedJyutping": rec.get("jyutping", ""),
            "jyutpingCorrected": bool(rec.get("jyutpingCorrected")),
            "revision": rec.get("revision", 1), "draft": False,
        }
        propagate_word_pronunciation_to_sentences(lex, word, word.get("audioProvenance") or {})
        applied.append(lex_id)
    return sorted(applied)


def alignment_for(cards, old_align, entries, lex, lex_by_sentence):
    phrases = {}
    for idx, card in enumerate(cards, 1):
        target = card.get("target") or ""
        if not target:
            continue
        toks = tokenize_target(target, entries)
        if "".join(t["surface"] for t in toks) != target:
            raise SystemExit("token alignment mismatch for slide %d: %r" % (idx, target))
        missing = [t["surface"] for t in toks if HAN.search(t["surface"]) and not t["lexId"]]
        if missing:
            raise SystemExit("unlexiconized Han token(s) on slide %d %r: %r" % (idx, target, missing))
        # Apply teacher-reviewed contextual readings from an exact sentence
        # lexicon entry by creating a deterministic contextual word variant
        # when the base word's reading differs at a reviewed character.
        lex_by_id = {w["id"]: w for w in lex["words"]}
        sent = lex_by_sentence.get(target)
        review_decisions = {}
        if sent:
            for dec in (sent.get("pronunciationReview") or {}).get("decisions", []):
                if dec.get("decision") in ("accepted", "corrected"):
                    result = dec.get("resultReading")
                    if dec.get("decision") == "corrected" and dec.get("correctedReading"):
                        result = dec.get("correctedReading")
                    if result:
                        review_decisions[int(dec.get("charIndex", -1))] = result
        offset = 0
        for t in toks:
            surf_han = HAN.findall(t["surface"])
            n = len(surf_han)
            if t.get("lexId") and n:
                word = lex_by_id.get(t["lexId"])
                if not word:
                    raise SystemExit("alignment token lexId missing from lexicon: %r" % t["lexId"])
                base_syls = [x for x in word.get("jyutping", "").split() if x]
                if len(base_syls) != n:
                    raise SystemExit("character-to-syllable mismatch before override: %s" % word["id"])
                changed = False
                new_syls = list(base_syls)
                for j in range(n):
                    desired = review_decisions.get(offset + j)
                    if desired and desired != new_syls[j]:
                        if not re.match(r"^[a-z]+[1-6]$", desired):
                            raise SystemExit("invalid reviewed syllable %r for %s" % (desired, word["id"]))
                        new_syls[j] = desired
                        changed = True
                if changed:
                    base_id = word["id"]
                    vid = "w:ctx-" + hashlib.sha1((base_id + "|" + " ".join(new_syls)).encode("utf-8")).hexdigest()[:10]
                    if vid not in lex_by_id:
                        variant = copy.deepcopy(word)
                        variant["id"] = vid
                        variant["jyutping"] = " ".join(new_syls)
                        variant["audio"] = ""
                        variant["note"] = "Contextual reading approved by teacher pronunciation review (%s)" % base_id
                        if variant.get("characters"):
                            for c, syl in zip(variant["characters"], new_syls):
                                c["jyutping"] = syl
                        lex["words"].append(variant)
                        lex_by_id[vid] = variant
                    t["lexId"] = vid
            offset += n
        syllables = 0
        han_chars = len(HAN.findall(target))
        for t in toks:
            if not t["lexId"]:
                continue
            word = lex_by_id.get(t["lexId"])
            if not word or t["surface"] not in (word.get("traditional"), word.get("simplified")):
                raise SystemExit("alignment token %r maps to unexpected lexicon entry on slide %d" %
                                 (t["surface"], idx))
            if not word.get("jyutping"):
                raise SystemExit("lexicon entry %s has no Jyutping on slide %d" % (word["id"], idx))
            syls = [x for x in word["jyutping"].split() if x]
            surf_han = HAN.findall(t["surface"])
            if len(syls) != len(surf_han):
                raise SystemExit("character-to-syllable mismatch for %s on slide %d: %r vs %r" %
                                 (word["id"], idx, t["surface"], word["jyutping"]))
            for syl in syls:
                if not re.search(r"[1-6]$", syl):
                    raise SystemExit("Jyutping syllable without valid tone 1-6: %s in %s" %
                                     (syl, word["id"]))
            chars = word.get("characters") or []
            if chars:
                if [c.get("char") for c in chars] != surf_han:
                    raise SystemExit("character-list mismatch for %s on slide %d: %r vs %r" %
                                     (word["id"], idx, [c.get("char") for c in chars], surf_han))
                char_syls = [re.sub(r"^[^A-Za-z]+|[^A-Za-z0-9]+$", "", c.get("jyutping") or "") for c in chars]
                if char_syls != syls:
                    raise SystemExit("per-character Jyutping mismatch for %s on slide %d: %r vs %r" %
                                     (word["id"], idx, char_syls, syls))
            syllables += len(syls)
        if syllables != han_chars:
            raise SystemExit("missing syllables on slide %d %r: %d Han chars vs %d syllables" %
                             (idx, target, han_chars, syllables))
        phrases[str(idx)] = {
            "phrase": idx,
            "target": target,
            "tokens": toks,
            "components": [{"role": "phrase", "tokens": list(range(len(toks)))}],
        }
    return {"title": old_align.get("title", ""), "phrases": phrases}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--old-sidecar", required=True)
    ap.add_argument("--old-roles", required=True)
    ap.add_argument("--selection", required=True)
    ap.add_argument("--lexicon", required=True)
    ap.add_argument("--curriculum", required=True)
    ap.add_argument("--preview", required=True)
    ap.add_argument("--vocab-dir", required=True)
    ap.add_argument("--pronunciation-decisions", default=None,
                    help="Teacher pronunciation decisions JSON (default: <preview>/pronunciation-decisions.json if present)")
    args = ap.parse_args()

    selection = load(args.selection)
    prefix, old_cards, old_src = parse_lesson(args.source)
    old_sidecar = load(args.old_sidecar)
    old_roles = load(args.old_roles)
    lex = load(args.lexicon)
    cur = load(args.curriculum)

    # Update the lexicon audio relink before building alignments.
    for relink in selection.get("audioRelink", []):
        for w in lex["words"]:
            if w["id"] == relink["lexId"]:
                w["audio"] = relink["audio"]
                w["audioMissing"] = False
    # Apply preview lexicon updates (source-data corrections).
    for update in selection.get("lexiconUpdates", []):
        matched = False
        for w in lex["words"]:
            if w.get("id") == update.get("id"):
                w.update(update.get("set") or {})
                matched = True
        if not matched:
            raise SystemExit("lexicon update target not found: %s" % update.get("id"))
    # Add preview-only lexicon entries needed for prototype corrections.
    existing_ids = {w["id"] for w in lex["words"]}
    for addition in selection.get("lexiconAdditions", []):
        if addition.get("id") and addition["id"] not in existing_ids:
            lex["words"].append(addition)
            existing_ids.add(addition["id"])
    decisions_path = args.pronunciation_decisions
    if decisions_path is None:
        candidate = os.path.join(args.preview, "pronunciation-decisions.json")
        if os.path.exists(candidate):
            decisions_path = candidate
    review_entries = apply_pronunciation_decisions(lex, decisions_path)
    approved_recordings = apply_approved_teacher_recordings(lex, args.preview)
    lex_by_word = {}
    for w in lex["words"]:
        if w.get("traditional") and w["traditional"] not in lex_by_word:
            lex_by_word[w["traditional"]] = w
    lex_by_sentence = {w.get("traditional"): w for w in lex["words"]
                       if w.get("pos") == "sentence" and w.get("traditional")}
    entries = build_dictionary(lex["words"])

    old_sidecar = apply_corrections_deep(old_sidecar, selection)
    old_roles = apply_corrections_deep(old_roles, selection)
    normal_cards, normal_map = build_track(old_cards, selection, True, lex_by_word)
    fast_cards, fast_map = build_track(old_cards, selection, False, lex_by_word)
    normal_text = lesson_text(prefix, normal_cards)
    fast_text = lesson_text(prefix, fast_cards)
    normal_hash = fnv_bundle_hash(normal_text)
    fast_hash = fnv_bundle_hash(fast_text)

    normal_id = selection["lessonId"]
    fast_id = normal_id + "-fast"
    normal_side = map_sidecar(old_sidecar, normal_map, normal_hash, normal_id)
    fast_side = map_sidecar(old_sidecar, fast_map, fast_hash, fast_id, fast=True)
    normal_roles = map_roles(old_roles, normal_map, normal_id)
    fast_roles = map_roles(old_roles, fast_map, fast_id)

    old_align = (lex.get("lessons") or {}).get(normal_id) or {"title": selection.get("title", "")}
    normal_align = alignment_for(normal_cards, old_align, entries, lex, lex_by_sentence)
    fast_align = alignment_for(fast_cards, old_align, entries, lex, lex_by_sentence)
    lex.setdefault("lessons", {})[normal_id] = normal_align
    lex["lessons"][fast_id] = fast_align

    # Add a track mapping to the curriculum entry without changing its id.
    found = False

    def walk(node):
        nonlocal found
        if isinstance(node, dict):
            if node.get("id") == normal_id:
                node["tracks"] = {"normal": normal_id, "fast": fast_id}
                found = True
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(cur)
    if not found:
        raise SystemExit("curriculum lesson not found: " + normal_id)

    # Repository records.
    vdir = args.vocab_dir
    os.makedirs(vdir, exist_ok=True)
    open(os.path.join(vdir, normal_id + ".glon"), "w", encoding="utf-8").write(normal_text)
    open(os.path.join(vdir, fast_id + ".glon"), "w", encoding="utf-8").write(fast_text)
    save(os.path.join(vdir, "narration", normal_id + ".json"), normal_side)
    save(os.path.join(vdir, "narration", fast_id + ".json"), fast_side)
    save(os.path.join(vdir, "prompt-roles", normal_id + ".json"), normal_roles)
    save(os.path.join(vdir, "prompt-roles", fast_id + ".json"), fast_roles)
    save(os.path.join(vdir, "lexicon-alignment.json"), {
        "note": "Apply these entries to the preview lexicon.json (not the canonical source lexicon).",
        "audioRelink": selection.get("audioRelink", []),
        "sourceCorrections": selection.get("sourceCorrections", []),
        "textCorrections": selection.get("textCorrections", []),
        "lexiconUpdates": selection.get("lexiconUpdates", []),
        "lexiconAdditions": selection.get("lexiconAdditions", []),
        "audioCorrections": selection.get("audioCorrections", []),
        "pronunciationDecisionsApplied": sorted(review_entries.keys()),
        "teacherRecordingsApplied": approved_recordings,
        "lessons": {normal_id: normal_align, fast_id: fast_align},
    })

    # Preview copy.
    pv = args.preview
    open(os.path.join(pv, "bundles", normal_id + ".glon"), "w", encoding="utf-8").write(normal_text)
    open(os.path.join(pv, "bundles", fast_id + ".glon"), "w", encoding="utf-8").write(fast_text)
    save(os.path.join(pv, "narration", normal_id + ".json"), normal_side)
    save(os.path.join(pv, "narration", fast_id + ".json"), fast_side)
    save(os.path.join(pv, "prompt-roles", normal_id + ".json"), normal_roles)
    save(os.path.join(pv, "prompt-roles", fast_id + ".json"), fast_roles)
    save(os.path.join(pv, "lexicon.json"), lex)
    save(os.path.join(pv, "student", "curriculum.json"), cur)

    # Mandatory structural/Jyutping validation for every generated lesson.
    import validate_jyutping as vj
    vlex = load(os.path.join(pv, "lexicon.json"))
    vmanifest = {e["resourceId"]: e for e in
                 load(os.path.join(pv, "audio", "manifest.json")).get("entries", [])}
    vwords = {w["id"]: w for w in vlex.get("words", [])}
    variant_map = {r["word"]: r["sourceText"] for r in selection.get("audioRelink", [])
                   if r.get("word") and r.get("sourceText")}
    verrors, vwarnings = [], []
    vstats = {"lessons": 0, "target_cards": 0}
    for vid in (normal_id, fast_id):
        vj.validate_lesson(pv, vlex, vwords, vmanifest, vid, variant_map,
                           selection, verrors, vwarnings, vstats)
    if verrors:
        for err in verrors:
            print("VALIDATION ERROR", err, file=sys.stderr)
        raise SystemExit("mandatory structural/Jyutping validation failed: %d error(s)" % len(verrors))

    print("normal cards %d (hash %s), fast cards %d (hash %s)" %
          (len(normal_cards), normal_hash, len(fast_cards), fast_hash))
    print("old->new normal", json.dumps(normal_map))
    print("old->new fast", json.dumps(fast_map))


if __name__ == "__main__":
    main()
