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
                raise SystemExit("gloss-only Jyutping mismatch for %s: selection %r != lexicon %r" %
                                 (g["word"], g["jyutping"], word["jyutping"]))
            parts.append("%s (%s) %s" % (g["word"], word["jyutping"], g["gloss"]))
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


def alignment_for(cards, old_align, entries):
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
        syllables = 0
        han_chars = len(HAN.findall(target))
        for t in toks:
            if not t["lexId"]:
                continue
            word = entries.get(t["surface"])
            if not word or word["id"] != t["lexId"]:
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
    lex_by_word = {}
    for w in lex["words"]:
        if w.get("traditional") and w["traditional"] not in lex_by_word:
            lex_by_word[w["traditional"]] = w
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
    normal_align = alignment_for(normal_cards, old_align, entries)
    fast_align = alignment_for(fast_cards, old_align, entries)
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

    print("normal cards %d (hash %s), fast cards %d (hash %s)" %
          (len(normal_cards), normal_hash, len(fast_cards), fast_hash))
    print("old->new normal", json.dumps(normal_map))
    print("old->new fast", json.dumps(fast_map))


if __name__ == "__main__":
    main()
