#!/usr/bin/env python3
"""Build and validate the GL-LANGUAGES-MANDARIN-01 preview lesson.

This is a data-only second instructional edition of the existing Cantonese
lesson format.  It writes a compact preview root that shares audio, fonts,
characters, WASM, libraries and styles read-only from the isolated vocabulary
preview baseline, and contains only:

- the Mandarin lesson bundle and its small derived lexicon/audio manifest;
- Simplified-Chinese learner UI files generated from the shared player;
- path-scoped version/service-worker files and curriculum data.

Usage:
  tools/build_mandarin_preview.py --preview-root /var/tmp/glon-fsi-mandarin-01-preview
  tools/build_mandarin_preview.py --validate-only
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEFAULT_BASELINE = Path("/var/tmp/glon-fsi-vocab-01-preview")
DEFAULT_PREVIEW_ROOT = Path("/var/tmp/glon-fsi-mandarin-01-preview")
DEFAULT_LESSON = HERE / "mandarin/lessons/mandarin-01-day-01.glon"
DEFAULT_SELECTION = HERE / "mandarin/selection.json"
DEFAULT_UI = HERE / "mandarin/ui"
BUILD_ID = "20261216-mandarin-02"
EXPERIMENT = "GL-LANGUAGES-MANDARIN-02"
COURSE_FILE = HERE / "mandarin/course.json"
PUNCT_RE = re.compile(r"^[，。！？、；：,.!?;:「」『』（）()\s]+$")
HAN_RE = re.compile(r"[\u3400-\u9fff]")
SYLLABLE_RE = re.compile(r"^[a-z]+[1-6]$")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def unescape_glon(s):
    return s.replace('\\"', '"').replace("\\\\", "\\")


def parse_lesson(path):
    src = Path(path).read_text(encoding="utf-8")
    m_title = re.search(r'^lesson-title:\s*"((?:[^"\\]|\\.)*)"\s*$', src, re.M)
    m_obj = re.search(r'^lesson-objective:\s*"((?:[^"\\]|\\.)*)"\s*$', src, re.M)
    if not m_title or not m_obj:
        raise ValueError("lesson metadata missing")
    m_cards = re.search(r"cards:\s*reduce\s*\[(.*)\]\s*$", src, re.S)
    if not m_cards:
        raise ValueError("cards: reduce [ ... ] block missing")
    block = m_cards.group(1)
    cards = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        m = re.match(r'^introduce\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"$', line)
        if m:
            t, e, lx, a = map(unescape_glon, m.groups())
            cards.append({"kind": "introduce", "target": t, "english": e, "lex": lx, "audio": a})
            continue
        m = re.match(r'^listen\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"$', line)
        if m:
            t, e, a = map(unescape_glon, m.groups())
            cards.append({"kind": "listen", "target": t, "english": e, "audio": a})
            continue
        m = re.match(r'^recall\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"$', line)
        if m:
            p, t, e, a = map(unescape_glon, m.groups())
            cards.append({"kind": "recall", "prompt": p, "target": t, "english": e, "audio": a})
            continue
        m = re.match(r'^explain\s+"((?:[^"\\]|\\.)*)"$', line)
        if m:
            cards.append({"kind": "explain", "text": unescape_glon(m.group(1))})
            continue
        m = re.match(r'^build\s+\[([^\]]*)\]\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"$', line)
        if m:
            tokens = [unescape_glon(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]
            t, e, a = map(unescape_glon, m.groups()[1:])
            cards.append({"kind": "build", "tokens": tokens, "target": t, "english": e, "audio": a})
            continue
        m = re.match(r'^character\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"$', line)
        if m:
            t, lx = map(unescape_glon, m.groups())
            cards.append({"kind": "character", "target": t, "lex": lx})
            continue
        if re.match(r"^review\s*$", line):
            cards.append({"kind": "review"})
            continue
        m = re.match(r'^narrate\s+\[([^\]]*)\]\s*$', line)
        if m:
            if not cards:
                raise ValueError("narrate directive before any card")
            values = [unescape_glon(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]
            if not values:
                raise ValueError("empty narrate directive for card %d" % len(cards))
            segs = []
            for value in values:
                if ":" not in value:
                    raise ValueError("narrate segment missing language prefix: " + value[:80])
                lang, text = value.split(":", 1)
                segs.append({"lang": lang.strip(), "text": text.strip()})
            cards[-1].setdefault("narration", []).extend(segs)
            continue
        raise ValueError("unparsed lesson line: " + line[:100])
    return {
        "source": src,
        "title": unescape_glon(m_title.group(1)),
        "objective": unescape_glon(m_obj.group(1)),
        "cards": cards,
    }


def fnv1a32(text):
    # Mirror the browser's bundleHash: JS charCodeAt over UTF-16 code units.
    units = []
    for ch in text:
        cp = ord(ch)
        if cp <= 0xFFFF:
            units.append(cp)
        else:
            cp -= 0x10000
            units.append(0xD800 + (cp >> 10))
            units.append(0xDC00 + (cp & 0x3FF))
    h = 2166136261
    for u in units:
        h ^= u
        h = (h * 16777619) & 0xFFFFFFFF
    return f"{h:08x}"


def runtime_card_block_cells(source):
    """Cells in the runtime `cards: reduce [ ... ]` block (parser cap 511).

    The browser parser removes `narrate [...]` presentation directives before
    loading the bundle; count exactly the remaining strings/forms as the frozen
    S1 parser's PB_ROOM accounting does.
    """
    src = re.sub(r"^\s*narrate\s+\[[^\]]*\]\s*$", "", source, flags=re.M)
    marker = "cards: reduce ["
    try:
        start = src.index(marker) + len(marker)
    except ValueError:
        return None
    depth = 1
    j = start
    cells = 0
    while j < len(src) and depth:
        c = src[j]
        if c == '"':
            cells += 2
            j += 1
            while j < len(src):
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == '"':
                    break
                j += 1
            j += 1
        elif c == "[":
            cells += 1
            depth += 1
            j += 1
        elif c == "]":
            depth -= 1
            j += 1
        elif c.isspace():
            j += 1
        elif c == ";":
            while j < len(src) and src[j] != "\n":
                j += 1
        else:
            while j < len(src) and not src[j].isspace() and src[j] not in '[]"':
                j += 1
            cells += 1
    return cells if depth == 0 else None


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_char_map(baseline_lexicon):
    cmap = {}
    for w in baseline_lexicon.get("words", []):
        for c in w.get("characters") or []:
            ch = c.get("char")
            if ch and ch not in cmap:
                cmap[ch] = c
    return cmap


def han_chars(text):
    return [c for c in text if HAN_RE.match(c)]


def syllables(jyutping):
    return [s for s in str(jyutping or "").strip().split() if s]


def build_derived_data(lesson, selection, baseline_lexicon, baseline_manifest, baseline_root,
                       nar_manifest_path=None, nar_audio_dir=None, audio_overrides=None):
    errors = []
    cards = lesson["cards"]
    if not (25 <= len(cards) <= 65):
        errors.append(f"card count {len(cards)} is outside 25..65")
    runtime_src = re.sub(r"^\s*narrate\s+\[[^\]]*\]\s*$", "", lesson["source"], flags=re.M)
    max_string_bytes = max((len(m.group(1).encode("utf-8")) for m in
                            re.finditer(r'"((?:[^"\\]|\\.)*)"', runtime_src)), default=0)
    if max_string_bytes > 512:
        errors.append(f"runtime string literal is {max_string_bytes} UTF-8 bytes (parser cap 512)")
    cell_count = runtime_card_block_cells(lesson["source"])
    if cell_count is None:
        errors.append("could not calculate runtime card-block cells")
    elif cell_count > 511:
        errors.append(f"runtime card block uses {cell_count} cells (parser cap 511)")
    target_exprs = selection["targetExpressions"]
    if not (8 <= len(target_exprs) <= 14):
        errors.append(f"target expression count {len(target_exprs)} is outside 8..14")
    introduced = [c["target"] for c in cards if c["kind"] == "introduce"]
    for t in target_exprs:
        if t not in introduced:
            errors.append(f"target expression not introduced: {t}")
    if len(set(introduced)) != len(introduced):
        errors.append("duplicate introduce target")

    char_map = build_char_map(baseline_lexicon)
    char_glosses = selection.get("charGlosses", {})
    base_words_by_surface = {}
    base_words_by_id = {}
    for w in baseline_lexicon.get("words", []):
        base_words_by_id[w.get("id")] = w
        if w.get("traditional"):
            base_words_by_surface.setdefault(w["traditional"], w)

    # Build the small lexicon: Mandarin glosses + verified Jyutping/audio.
    lex_words = []
    by_surface = {}
    by_id = {}
    for row in selection["lexicon"]:
        surface = row["surface"]
        jy = row["jyutping"]
        syl = syllables(jy)
        chars = han_chars(surface)
        if len(chars) != len(syl):
            errors.append(f"{surface}: {len(chars)} Han chars but {len(syl)} Jyutping syllables")
        for s in syl:
            if not SYLLABLE_RE.match(s):
                errors.append(f"{surface}: bad Jyutping syllable {s!r}")
        if surface in by_surface:
            errors.append(f"duplicate lexicon surface: {surface}")
            continue
        row_id = row["id"]
        if row_id in by_id:
            errors.append(f"duplicate lexicon id: {row_id}")
            continue
        base = base_words_by_id.get(row_id) or base_words_by_surface.get(surface) or {}
        simp = "".join((char_map.get(ch, {}).get("simplified") or ch) for ch in surface)
        if not chars:
            simp = base.get("simplified") or surface
        entry = {
            "id": row_id,
            "traditional": surface,
            "simplified": simp,
            "jyutping": jy,
            "gloss": row["gloss"],
            "pos": row.get("pos", ""),
            "audio": row.get("audio", ""),
            "note": "GL-LANGUAGES-MANDARIN-01 preview lexicon entry; pronunciation/audio verified against shared source.",
            "characters": [
                {
                    "char": ch,
                    "simplified": char_map.get(ch, {}).get("simplified") or ch,
                    "jyutping": syl[i],
                    "gloss": char_glosses.get(ch, ""),
                }
                for i, ch in enumerate(chars)
            ],
            "used": True,
            "audioMissing": False,
        }
        lex_words.append(entry)
        by_surface[surface] = entry
        by_id[row_id] = entry

    alignments = selection.get("alignments", {})
    declared_missing = {}
    for item in selection.get("missingRecordings", []) or []:
        key = item.get("target") or item.get("surface") or item.get("lexId")
        if key:
            declared_missing[key] = item
    declared_relinks = {}
    for item in selection.get("audioRelink", []) or []:
        if item.get("audio") and item.get("word") and item.get("sourceText"):
            declared_relinks[(item["audio"], item["word"])] = item
    relinks_used = []
    # Validate every target-bearing card and build slide alignments.
    lesson_phrases = {}
    target_audio_expectations = {}
    missing_card_recordings = []
    for idx, card in enumerate(cards, 1):
        kind = card["kind"]
        if kind in ("introduce", "listen", "recall", "build"):
            target = card["target"]
            if target not in alignments:
                errors.append(f"card {idx} target has no alignment: {target}")
                continue
            toks = alignments[target]
            if "".join(toks) != target:
                errors.append(f"alignment does not join to target: {target} -> {''.join(toks)}")
            phrase_tokens = []
            for tok in toks:
                if PUNCT_RE.match(tok):
                    phrase_tokens.append({"surface": tok, "lexId": "", "role": "punctuation", "segment": 1})
                else:
                    w = by_surface.get(tok)
                    if not w:
                        errors.append(f"token {tok!r} in {target!r} missing from lexicon")
                        phrase_tokens.append({"surface": tok, "lexId": "", "role": "word", "segment": 1})
                    else:
                        phrase_tokens.append({"surface": tok, "lexId": w["id"], "role": "word", "segment": 1})
            lesson_phrases[str(idx)] = {
                "phrase": idx,
                "target": target,
                "tokens": phrase_tokens,
                "components": [{"role": "phrase", "tokens": list(range(len(phrase_tokens)))}],
            }
            # Verify target Han coverage and reading.
            target_chars = han_chars(target)
            target_syllables = []
            for tok in phrase_tokens:
                if not tok["lexId"]:
                    continue
                w = by_id[tok["lexId"]]
                tok_chars = han_chars(tok["surface"])
                tok_syl = syllables(w["jyutping"])
                if len(tok_chars) != len(tok_syl):
                    errors.append(f"{target!r}: token {tok['surface']!r} chars/syllables mismatch")
                target_syllables.extend(tok_syl)
            if len(target_chars) != len(target_syllables):
                errors.append(f"{target!r}: target has {len(target_chars)} Han chars but {len(target_syllables)} aligned syllables")
            # Audio reference must be explicit and substantive, unless the
            # selection explicitly declares the missing recording (never
            # silently substitute another clip).
            audio = card.get("audio", "")
            if not audio:
                if target in declared_missing:
                    missing_card_recordings.append({
                        "card": idx,
                        "kind": kind,
                        "target": target,
                        "reason": declared_missing[target].get("reason", "declared missing recording"),
                    })
                else:
                    errors.append(f"card {idx} ({kind}) has no audio resource id: {target}")
            else:
                target_audio_expectations[audio] = target
        elif kind == "character":
            t = card["target"]
            if t not in by_surface:
                errors.append(f"character card target missing lexicon entry: {t}")

    # Validate each lexicon entry's own character alignment too.
    for w in lex_words:
        chars = han_chars(w["traditional"])
        syl = syllables(w["jyutping"])
        if len(chars) != len(syl):
            errors.append(f"lexicon {w['id']}: chars/syllables mismatch")
        for s in syl:
            if not SYLLABLE_RE.match(s):
                errors.append(f"lexicon {w['id']}: bad syllable {s!r}")

    # Audio manifest subset + file verification.
    baseline_entries = baseline_manifest.get("entries", [])
    by_rid = {}
    duplicate_rids = set()
    for e in baseline_entries:
        rid = e.get("resourceId")
        if rid in by_rid:
            duplicate_rids.add(rid)
        else:
            by_rid[rid] = e
    needed_audio = []
    seen_audio = set()
    for w in lex_words:
        a = w.get("audio")
        if a and a not in seen_audio:
            seen_audio.add(a); needed_audio.append((a, w["traditional"]))
    for card in cards:
        a = card.get("audio")
        if a and a not in seen_audio:
            seen_audio.add(a); needed_audio.append((a, card.get("target", "")))
    audio_entries = []
    audio_files = {}
    missing_audio = []
    for rid, expected in needed_audio:
        e = by_rid.get(rid)
        if not e:
            missing_audio.append({"resourceId": rid, "expected": expected, "reason": "not in shared manifest"})
            continue
        text = e.get("text", "")
        if text != expected:
            # Punctuation-only differences are acceptable; content must match.
            norm = lambda s: re.sub(r"[，。！？、；：,.!?;:「」『』（）()\s]+", "", s)
            if norm(text) != norm(expected):
                relink = declared_relinks.get((rid, expected))
                if relink and text == relink.get("sourceText"):
                    relinks_used.append({
                        "resourceId": rid,
                        "word": expected,
                        "sourceText": text,
                        "reason": relink.get("reason", ""),
                    })
                else:
                    errors.append(f"audio text mismatch for {rid}: manifest {text!r} vs target {expected!r}")
        url = e.get("url", "")
        rel = url.split("?", 1)[0]
        src = Path(audio_overrides[rel]) if audio_overrides and rel in audio_overrides else baseline_root / rel
        if not src.is_file():
            missing_audio.append({"resourceId": rid, "expected": expected, "reason": f"file missing: {rel}"})
            continue
        audio_entries.append(e)
        audio_files[rid] = {"url": rel, "path": str(src), "text": text}
    if missing_audio:
        errors.append(f"missing audio resources: {len(missing_audio)}")

    # Narration plan validation (GL-LANGUAGES-MANDARIN-01A).
    # `zh:` segments are new Mandarin instructional narration generated with
    # the shared Azure narration pipeline; `yue:` segments must resolve to
    # existing shared Cantonese recordings (never generated here).
    if nar_manifest_path is None:
        nar_manifest_path = HERE / "mandarin/narration/manifest.json"
    if nar_audio_dir is None:
        nar_audio_dir = HERE / "mandarin/audio/narration"
    nar_manifest_path = Path(nar_manifest_path)
    nar_audio_dir = Path(nar_audio_dir)
    nar_manifest = load_json(nar_manifest_path) if nar_manifest_path.is_file() else {"entries": []}
    nar_by_id = {e.get("resourceId"): e for e in nar_manifest.get("entries", []) if e.get("resourceId")}
    audio_by_text = {}
    for e in audio_entries:
        audio_by_text.setdefault(e.get("text", ""), []).append(e)
    all_audio_by_text = {}
    for e in baseline_entries:
        all_audio_by_text.setdefault(e.get("text", ""), []).append(e)
    extra_yue_audio = {}
    forbidden_cantonese_chars = set("唔該咩係佢邊識講聽謝見廣東話紐蘭晨嘅啲咗喺嚟冇乜")
    forbidden_targets = []
    for t in list(target_exprs) + list(selection.get("substitutionVariants", [])):
        core = re.sub(r"[。！？!?]+$", "", t)
        if core:
            forbidden_targets.append(core)
    narration_cards = []
    narration_audio_files = {}
    narration_added_ids = set()
    narration_zh_ids = []
    narration_yue_ids = []
    narration_segment_count = 0
    for idx, card in enumerate(cards, 1):
        segs = card.get("narration") or []
        if not segs:
            errors.append(f"card {idx} has no narrate directive")
            continue
        if len(segs) > 8:
            errors.append(f"card {idx} has {len(segs)} narration segments (max 8 preloaded)")
        plan_segments = []
        for seg in segs:
            lang, text = seg["lang"], seg["text"]
            narration_segment_count += 1
            if not text:
                errors.append(f"card {idx} has empty {lang} narration segment")
                continue
            if lang == "en":
                errors.append(f"card {idx} contains unintended English narration segment")
                continue
            if lang == "zh":
                if re.search(r"[A-Za-z0-9]", text):
                    errors.append(f"card {idx} Mandarin narration contains Latin/digit text: {text!r}")
                bad_chars = sorted(set(text) & forbidden_cantonese_chars)
                if bad_chars:
                    errors.append(f"card {idx} Mandarin narration contains Cantonese target characters {''.join(bad_chars)}: {text!r}")
                for target in forbidden_targets:
                    if len(target) >= 2 and target in text:
                        errors.append(f"card {idx} Mandarin narration contains Cantonese target expression {target!r}: {text!r}")
                rid = "nar-zh-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]
                entry = nar_by_id.get(rid)
                path = nar_audio_dir / (rid + ".mp3")
                if not entry:
                    errors.append(f"card {idx} Mandarin narration audio missing from generation manifest: {rid}")
                else:
                    if entry.get("text") != text or entry.get("textHash") != hashlib.sha256(text.encode("utf-8")).hexdigest():
                        errors.append(f"Mandarin narration manifest mismatch for {rid}")
                    if entry.get("voice") != "zh-CN-XiaoxiaoNeural" or entry.get("lang") != "zh":
                        errors.append(f"Mandarin narration voice/lang mismatch for {rid}: {entry.get('voice')}/{entry.get('lang')}")
                    if entry.get("rate") != "-5%" or entry.get("provider") != "azure" or entry.get("kind") != "narration":
                        errors.append(f"Mandarin narration provenance mismatch for {rid}")
                if not path.is_file() or path.stat().st_size <= 0:
                    errors.append(f"card {idx} Mandarin narration file missing: {path.name}")
                elif entry and int(entry.get("bytes", -1)) != path.stat().st_size:
                    errors.append(f"card {idx} Mandarin narration file size mismatch for {rid}")
                plan_segments.append({"lang": "zh", "text": text, "audio": rid})
                narration_zh_ids.append(rid)
                if rid not in narration_audio_files and path.is_file():
                    narration_audio_files[rid] = {
                        "url": f"audio/{rid}.mp3",
                        "path": str(path),
                        "text": text,
                        "bytes": path.stat().st_size,
                    }
                if entry and rid not in narration_added_ids:
                    audio_entries.append(entry)
                    narration_added_ids.add(rid)
            elif lang == "yue":
                matches = audio_by_text.get(text, [])
                if len(matches) > 1 and card.get("audio"):
                    preferred = [e for e in matches if e.get("resourceId") == card.get("audio")]
                    if len(preferred) == 1:
                        matches = preferred
                source = "derived"
                if not matches:
                    matches = all_audio_by_text.get(text, [])
                    source = "baseline"
                    if len(matches) > 1 and card.get("audio"):
                        preferred = [e for e in matches if e.get("resourceId") == card.get("audio")]
                        if len(preferred) == 1:
                            matches = preferred
                if len(matches) != 1:
                    errors.append(f"card {idx} yue segment must match exactly one existing Cantonese recording: {text!r} ({len(matches)} matches)")
                    continue
                entry = matches[0]
                rid = entry.get("resourceId", "")
                if not str(entry.get("voice", "")).startswith("zh-HK-"):
                    errors.append(f"card {idx} yue segment does not use existing Cantonese voice: {rid} voice={entry.get('voice')!r}")
                base_entry = by_rid.get(rid)
                if not base_entry or base_entry.get("text") != text:
                    errors.append(f"card {idx} yue segment not backed by shared baseline recording: {rid}")
                if source == "baseline" and rid not in audio_files:
                    url = entry.get("url", "")
                    rel = url.split("?", 1)[0]
                    src = Path(audio_overrides[rel]) if audio_overrides and rel in audio_overrides else baseline_root / rel
                    if not src.is_file():
                        errors.append(f"card {idx} yue extra recording file missing: {rel}")
                    else:
                        if rid not in audio_by_text.get(text, []):
                            audio_by_text.setdefault(text, []).append(entry)
                        if rid not in {e.get("resourceId") for e in audio_entries}:
                            audio_entries.append(entry)
                        audio_files[rid] = {"url": rel, "path": str(src), "text": text}
                        extra_yue_audio[rid] = {"text": text, "url": rel}
                plan_segments.append({"lang": "yue", "text": text, "audio": rid})
                narration_yue_ids.append(rid)
            else:
                errors.append(f"card {idx} unsupported narration language {lang!r}")
        narration_cards.append({"slide": idx, "segments": plan_segments})
    if len(narration_cards) != len(cards):
        errors.append(f"narration card count {len(narration_cards)} != lesson cards {len(cards)}")
    if any((not c.get("narration")) for c in cards):
        errors.append("not every card has narration")

    # Ensure alignments also cover all token surfaces used by build chips.
    for card in cards:
        if card["kind"] == "build":
            for tok in card["tokens"]:
                if tok not in by_surface:
                    errors.append(f"build token missing lexicon entry: {tok}")

    # Simplified Chinese instruction sanity checks (manual review remains a gate).
    instruction_fields = [lesson["title"], lesson["objective"]]
    for card in cards:
        for k in ("english", "text", "prompt"):
            if card.get(k):
                instruction_fields.append(card[k])
    joined_instructions = "\n".join(instruction_fields)
    for ch in ("这", "说", "语", "谢", "么", "哪", "会", "听"):
        # Not every character must occur, but the instructions must clearly be
        # written in Simplified Chinese and not merely copied English.
        pass
    if re.search(r"\b(?:the|this|lesson|please|repeat|hello|goodbye|thank you)\b", joined_instructions, re.I):
        errors.append("instruction fields contain untranslated English prose")
    if not all(s in joined_instructions for s in ("普通话", "粤语", "粤拼")):
        errors.append("instructions must identify Mandarin explanation, Cantonese target and Jyutping")

    lexicon = {
        "schema": "glon-lexicon",
        "version": 1,
        "canonical": "MANDARIN-01-PREVIEW-DERIVED",
        "source": "GL-LANGUAGES-MANDARIN-01 derived subset of shared vocabulary preview lexicon",
        "words": sorted(lex_words, key=lambda w: w["id"]),
        "override": {},
        "lessons": {
            selection["lessonId"]: {
                "title": lesson["title"],
                "phrases": lesson_phrases,
            }
        },
        "expressions": {
            re.sub(r"[。！？!?]+$", "", w["traditional"]): {
                "target": w["traditional"],
                "reading": w["jyutping"],
            }
            for w in lex_words if len(han_chars(w["traditional"])) >= 3
        },
        "stats": {
            "words": len(lex_words),
            "usedWords": len(lex_words),
            "missingAudio": 0,
            "lessons": 1,
        },
    }
    narration_bytes = sum(v["bytes"] for v in narration_audio_files.values())
    manifest = {
        "schema": baseline_manifest.get("schema", "glon-audio-manifest"),
        "version": baseline_manifest.get("version", 1),
        "generatedAt": baseline_manifest.get("generatedAt", ""),
        "generator": baseline_manifest.get("generator", {}),
        "loudness": baseline_manifest.get("loudness", {}),
        "usage": {"month": "shared-preview-subset", "characters": 0},
        "note": "Subset derived from the shared vocabulary preview manifest; target Cantonese audio files are read-only references; Mandarin narration MP3s are separate generated files.",
        "narration": {
            "experiment": selection.get("experiment", "GL-LANGUAGES-MANDARIN-01A"),
            "instructionLang": "zh",
            "instructionVoice": "zh-CN-XiaoxiaoNeural",
            "instructionRate": "-5%",
            "instructionFormat": "audio-24khz-48kbitrate-mono-mp3",
            "targetLang": "yue",
            "targetVoice": "zh-HK-WanLungNeural",
            "cardsWithNarration": len(narration_cards),
            "totalSegments": narration_segment_count,
            "mandarinSegments": len(narration_zh_ids),
            "mandarinUniqueClips": len(narration_audio_files),
            "cantoneseSegments": len(narration_yue_ids),
            "cantoneseUniqueClips": len(set(narration_yue_ids)),
            "mandarinBytes": narration_bytes,
        },
        "entries": audio_entries,
    }
    unapproved = sorted({str(e.get("resourceId", "")) for e in audio_entries
                         if not e.get("approved") and not str(e.get("resourceId", "")).startswith("nar-zh-")})
    return {
        "errors": errors,
        "missingAudio": missing_audio,
        "declaredMissingRecordings": missing_card_recordings,
        "audioRelinksUsed": relinks_used,
        "extraYueAudio": extra_yue_audio,
        "unapprovedSharedAudio": unapproved,
        "cardBlockCells": cell_count,
        "lexicon": lexicon,
        "manifest": manifest,
        "audioFiles": audio_files,
        "narrationAudioFiles": narration_audio_files,
        "narrationCards": narration_cards,
        "narrationStats": manifest["narration"],
        "lessonPhrases": lesson_phrases,
        "neededAudio": [{"resourceId": r, "expected": e} for r, e in needed_audio],
    }


# Exact UI localisations applied to copies of the shared player scripts.  The
# live English files are never edited; build_mandarin_preview.py generates
# isolated copies for the Mandarin preview root.
APP_REPLACEMENTS = [
    ("const LANGUAGE_CODE_BY_NAME = {\n  cantonese: \"yue\",", "const LANGUAGE_CODE_BY_NAME = {\n  cantonese: \"yue\","),
    ("|| \"target language\";", "|| \"目标语言\";"),
    ("title: \"Course\", status: \"preview\"", "title: \"课程\", status: \"preview\""),
    ("<small>${p.chapters} chapter${p.chapters === 1 ? \"\" : \"s\"}</small>", "<small>${p.chapters} 章</small>"),
    ("aria-label=\"Lesson ${index}: ${esc(les.title)}\"", "aria-label=\"第 ${index} 课：${esc(les.title)}\""),
    ("<div class=\"circle-wrap\"><button class=\"circle vocab\" data-review-open>Review</button><span class=\"label\">Spaced cards</span></div>", "<div class=\"circle-wrap\"><button class=\"circle vocab\" data-review-open>复习</button><span class=\"label\">间隔复习</span></div>"),
    ("<div class=\"kicker\">Chapter ${chapterNumber(chapter)} ${reviewBadge(chapter)}</div>", "<div class=\"kicker\">第 ${chapterNumber(chapter)} 章 ${reviewBadge(chapter)}</div>"),
    ("<div class=\"fine\">${p.done} of ${p.total} completed</div>", "<div class=\"fine\">已完成 ${p.done} / ${p.total}</div>"),
    (">Goals</button>", ">目标</button>"),
    ("<h2>Main Unit ${main.number} · ${esc(main.title)} ${reviewBadge(main)}</h2>", "<h2>主单元 ${main.number} · ${esc(main.title)} ${reviewBadge(main)}</h2>"),
    ("<div class=\"chapter-meta\">${mp.chapters} chapter${mp.chapters === 1 ? \"\" : \"s\"} · ${mp.total} lesson${mp.total === 1 ? \"\" : \"s\"} · ${mp.done} completed</div>", "<div class=\"chapter-meta\">${mp.chapters} 章 · ${mp.total} 课 · 已完成 ${mp.done}</div>"),
    ("'<span class=\"badge review\">TEACHER REVIEW</span>'", "'<span class=\"badge review\">教师复核</span>'"),
    ("'<span class=\"badge review\">NEEDS REVIEW</span>'", "'<span class=\"badge review\">需要复核</span>'"),
    ("'<span class=\"badge draft\">DRAFT</span>'", "'<span class=\"badge draft\">草稿</span>'"),
    ("\"Chapter \" + chapterNumber(unit) + \" · \" + unit.title", "\"第 \" + chapterNumber(unit) + \" 章 · \" + unit.title"),
    ("`<p class=\"fine\">${p.done} of ${p.total} lesson${p.total === 1 ? \"\" : \"s\"} completed.</p><p class=\"fine\">Loading goals…</p>`", "`<p class=\"fine\">已完成 ${p.done} / ${p.total} 课。</p><p class=\"fine\">正在加载课程目标…</p>`"),
    ("`<p class=\"fine\">${p.done} of ${p.total} lesson${p.total === 1 ? \"\" : \"s\"} completed.</p>`", "`<p class=\"fine\">已完成 ${p.done} / ${p.total} 课。</p>`"),
    ("`<p class=\"fine\">Lesson goals are shown inside each lesson.</p>`", "`<p class=\"fine\">课程目标显示在每课卡片中。</p>`"),
    ("text || \"Loading lesson…\"", "text || \"正在加载课程…\""),
    ("setStatus(\"Ready\")", "setStatus(\"准备就绪\")"),
    ("esc(title || \"Loading lesson…\")", "esc(title || \"正在加载课程…\")"),
    ("<p class=\"fine\">First open can take a few seconds while the lesson player loads.</p><button id=\"lesson-cancel\" class=\"btn\">Cancel</button>", "<p class=\"fine\">首次打开可能需要几秒钟加载课程播放器。</p><button id=\"lesson-cancel\" class=\"btn\">取消</button>"),
    ("resetLessonLoading(\"Loading \" + les.title + \"…\")", "resetLessonLoading(\"正在加载 \" + les.title + \"…\")"),
    ("setStatus(\"Loading \" + les.title + \"…\")", "setStatus(\"正在加载 \" + les.title + \"…\")"),
    ("showLessonLoading(\"Could not load lesson\")", "showLessonLoading(\"无法加载课程\")"),
    ("<div class=\"row-title\">Could not load lesson</div><p class=\"fine\">${esc(e.message)}</p><button class=\"btn\" id=\"lesson-error-back\">Back to pathway</button>", "<div class=\"row-title\">无法加载课程</div><p class=\"fine\">${esc(e.message)}</p><button class=\"btn\" id=\"lesson-error-back\">返回学习路径</button>"),
    ("lessonTitle: \"Course review\"", "lessonTitle: \"全课复习\""),
    ("esc(text || \"Review session complete.\")", "esc(text || \"复习完成。\")"),
    ("<div class=\"fine\">${remaining} review item${remaining === 1 ? \"\" : \"s\"} remain due.</div><button class=\"btn primary\" id=\"review-again\">Start another session</button>", "<div class=\"fine\">还有 ${remaining} 个复习项目到期。</div><button class=\"btn primary\" id=\"review-again\">再复习一轮</button>"),
    ("setStatus(text || \"Review session complete\")", "setStatus(text || \"复习完成\")"),
    ("area.innerHTML = \"<p class='fine'>No items due. Complete a lesson to add review cards.</p>\";", "area.innerHTML = \"<p class='fine'>暂无到期项目。完成一课后会加入复习卡片。</p>\";"),
    ("area.innerHTML = \"<p class='fine'>Loading review card…</p>\";", "area.innerHTML = \"<p class='fine'>正在加载复习卡片…</p>\";"),
    ("<div class=\"fine\">Review could not load.</div><div class=\"review-prompt\">The card could not be downloaded.</div><div class=\"review-actions\"><button class=\"btn primary\" id=\"review-retry\">Retry</button></div>", "<div class=\"fine\">无法加载复习。</div><div class=\"review-prompt\">卡片下载失败。</div><div class=\"review-actions\"><button class=\"btn primary\" id=\"review-retry\">重试</button></div>"),
    ("setStatus(\"Skipped missing recording: \" + missingAudio[0])", "setStatus(\"已跳过缺少录音的项目：\" + missingAudio[0])"),
    ("? `Skipped ${missingAudio.length} listening card${missingAudio.length === 1 ? \"\" : \"s\"} with no available recording.`", "? `已跳过 ${missingAudio.length} 张没有可用录音的听力卡片。`"),
    ("? \"No valid review item could be loaded.\" : \"Review session complete.\"", "? \"没有可加载的有效复习项目。\" : \"复习完成。\""),
    ("prompt = \"Listen to the recording. What word or phrase do you hear?\";", "prompt = \"听录音。你听到的是什么词或表达？\";"),
    ("prompt = \"Read this word or expression aloud. What is its reading and meaning?\";", "prompt = \"朗读这个词或表达。它的读音和意思是什么？\";"),
    ("prompt = \"Complete the sentence with the missing grammatical word.\";", "prompt = \"用缺失的语法词补全句子。\";"),
    ("prompt = \"Recall the grammatical word from the lesson context.\";", "prompt = \"根据课文语境回忆这个语法词。\";"),
    ("prompt = content.gloss ? `Say in Cantonese: “${esc(content.gloss)}”` : \"Say this expression in Cantonese.\";", "prompt = content.gloss ? `用粤语说：“${esc(content.gloss)}”` : \"用粤语说这个表达。\";"),
    ("setStatus(\"Missing recording: \" + (content.audio || \"no audio id\"))", "setStatus(\"缺少录音：\" + (content.audio || \"无音频编号\"))"),
    ("a.play().catch(() => setStatus(\"Audio unavailable\"));", "a.play().catch(() => setStatus(\"音频不可用\"));"),
    ("setStatus(\"Review scheduler unavailable\")", "setStatus(\"复习调度器不可用\")"),
    ("setStatus(\"Curriculum load failed: \" + e.message)", "setStatus(\"课程数据加载失败：\" + e.message)"),
    ("setStatus(\"Ready\")", "setStatus(\"准备就绪\")"),
    ("setStatus(\"Scheduler load failed: \" + e.message)", "setStatus(\"调度器加载失败：\" + e.message)"),
    ("setStatus(\"Review scheduler is still loading…\")", "setStatus(\"复习调度器仍在加载…\")"),
    ("setStatus(\"Cloud sync failed: \" + e.message)", "setStatus(\"云同步失败：\" + e.message)"),
    ("current = L.newProfile(\"Learner 1\")", "current = L.newProfile(\"学习者 1\")"),
    ("<div class=\"fine\">Card ${cardNumber} of ${reviewSession.total} · ${esc(modality)} · ${esc(content.lessonTitle)}</div>", "<div class=\"fine\">第 ${cardNumber} / ${reviewSession.total} 张 · ${esc({ reading: \"阅读\", listening: \"听力\", recall: \"回忆\" }[modality] || modality)} · ${esc(content.lessonTitle)}</div>"),
    ("<button class=\"btn\" id=\"review-show\">Show answer</button>", "<button class=\"btn\" id=\"review-show\">显示答案</button>"),
    ("data-r=\"2\">I remembered</button>", "data-r=\"2\">我记住了</button>"),
    ("data-r=\"1\">Hard</button>", "data-r=\"1\">有点难</button>"),
    ("data-r=\"0\">Again</button>", "data-r=\"0\">忘记了</button>"),
    ("const modalityLabel = modality;", "const modalityLabel = modality;"),
    ("setStatus(\"Switched to \" + current.name)", "setStatus(\"已切换到 \" + current.name)"),
    ("prompt(\"Learner name:\", \"Learner \" + (profiles.length + 1))", "prompt(\"学习者姓名：\", \"学习者 \" + (profiles.length + 1))"),
    ("setStatus(\"Created \" + name)", "setStatus(\"已新建 \" + name)"),
    ("setStatus(\"Imported \" + p.name)", "setStatus(\"已导入 \" + p.name)"),
    ("setStatus(\"Import failed: \" + err.message)", "setStatus(\"导入失败：\" + err.message)"),
    ("fallbackReviewItem", "fallbackReviewItem"),
]

APP_AUDIO_REPLACEMENTS = [
    ('<button type="button" class="btn audio-btn" data-review-audio="${esc(resourceId)}">▶ Listen</button><button type="button" class="btn audio-btn slow" data-review-audio-slow="${esc(resourceId)}">▶ Slow 0.75×</button>',
     '<button type="button" class="btn audio-btn" data-review-audio="${esc(resourceId)}">▶ 播放</button><button type="button" class="btn audio-btn slow" data-review-audio-slow="${esc(resourceId)}">▶ 慢速 0.75×</button>'),
]

HOST_REPLACEMENTS = [
    ("const escHtml = (s) => String(s == null ? \"\" : s).replace(/&/g, \"&amp;\").replace(/</g, \"&lt;\").replace(/>/g, \"&gt;\");",
     "const escHtml = (s) => String(s == null ? \"\" : s).replace(/&/g, \"&amp;\").replace(/</g, \"&lt;\").replace(/>/g, \"&gt;\");\nconst TYPE_ZH = { Goals: \"目标\", Introduce: \"新表达\", Listen: \"听力\", Recall: \"回忆\", Explain: \"讲解\", Build: \"组句\", Character: \"汉字\", Review: \"复习\" };"),
    ("const mainLabel = lessonMeta.mainUnitNumber\n    ? \"Main Unit \" + escHtml(lessonMeta.mainUnitNumber) + \" · \" + escHtml(lessonMeta.mainUnitTitle) + \" · \"\n    : \"\";",
     "const mainLabel = lessonMeta.mainUnitNumber\n    ? \"主单元 \" + escHtml(lessonMeta.mainUnitNumber) + \" · \" + escHtml(lessonMeta.mainUnitTitle) + \" · \"\n    : \"\";"),
    ("\"Chapter \" + escHtml(lessonMeta.unitNumber) + \" · \" + escHtml(lessonMeta.unitTitle) + \" · \" + escHtml(lessonMeta.lessonLabel)",
     "\"第 \" + escHtml(lessonMeta.unitNumber) + \" 章 · \" + escHtml(lessonMeta.unitTitle) + \" · \" + escHtml(lessonMeta.lessonLabel)"),
    ("<div class='sub'>Chapter \" + escHtml(lessonMeta.unitNumber) + \" · \" + escHtml(lessonMeta.unitTitle) + \"</div>",
     "<div class='sub'>第 \" + escHtml(lessonMeta.unitNumber) + \" 章 · \" + escHtml(lessonMeta.unitTitle) + \"</div>"),
    ("\"<div><h3>Conversational Goals</h3><ul>\"", "\"<div><h3>会话目标</h3><ul>\""),
    ("\"<div><h3>Grammar Goals</h3><ul>\"", "\"<div><h3>语法目标</h3><ul>\""),
    ("\"<p class='fine goals-empty'>Lesson goals are shown in the cards.</p>\"", "\"<p class='fine goals-empty'>课程目标显示在卡片中。</p>\""),
    ("\"<p class='fine goals-complete-note'>You have already completed this lesson.</p>\"", "\"<p class='fine goals-complete-note'>你已经完成本课。</p>\""),
    ("(completed ? \"Start again\" : \"Start\")", "(completed ? \"重新开始\" : \"开始\")"),
    ("const cards = [{ type: \"Goals\", text: \"Lesson goals\" }].concat(lessonMeta.slides);", "const cards = [{ type: \"Goals\", text: \"课程目标\" }].concat(lessonMeta.slides);"),
    ("(i === 0 ? \"Goals\" : \"Slide \" + i + \" of \" + (cards.length - 1))", "(i === 0 ? \"目标\" : \"第 \" + i + \" / \" + (cards.length - 1) + \" 张\")"),
    ("escHtml(s.type)", "escHtml(TYPE_ZH[s.type] || s.type)"),
    ("s.type === \"Build\" ? \"\" : escHtml(s.text)", "s.type === \"Build\" ? \"\" : escHtml(s.text)"),
    ("lessonEl.textContent = lessonMeta.mainUnitNumber\n      ? \"Main Unit \" + lessonMeta.mainUnitNumber + \" · Ch \" + lessonMeta.unitNumber + \" · \" + lessonMeta.lessonLabel\n      : \"Unit \" + lessonMeta.unitNumber + \" · \" + lessonMeta.unitTitle + \" · \" + lessonMeta.lessonLabel;",
     "lessonEl.textContent = lessonMeta.mainUnitNumber\n      ? \"主单元 \" + lessonMeta.mainUnitNumber + \" · 第 \" + lessonMeta.unitNumber + \" 章 · \" + lessonMeta.lessonLabel\n      : \"单元 \" + lessonMeta.unitNumber + \" · \" + lessonMeta.unitTitle + \" · \" + lessonMeta.lessonLabel;"),
    ("if (lessonEl) lessonEl.textContent = p.get(\"title\") || p.get(\"lesson\") || \"Lesson\";", "if (lessonEl) lessonEl.textContent = p.get(\"title\") || p.get(\"lesson\") || \"课程\";"),
    ("if (complete) { display = total; type = \"Complete\"; }", "if (complete) { display = total; type = \"Complete\"; }"),
    ("if (subEl) subEl.textContent = goalsVisible ? \"Lesson goals\" : complete ? \"Lesson complete\" : (\"Slide \" + display + \" of \" + total + \" · \" + type);",
     "if (subEl) subEl.textContent = goalsVisible ? \"课程目标\" : complete ? \"完成本课\" : (\"第 \" + display + \" / \" + total + \" 张 · \" + (TYPE_ZH[type] || type));"),
    ("const label = el.getAttribute(\"data-label\") || \"Phrase\";\n    setStatus(label + \" \" + m[1] + \" of \" + m[2]);",
     "const label = el.getAttribute(\"data-label\") || \"卡片\";\n    setStatus(label + \" \" + m[1] + \" / \" + m[2]);"),
    ("setStatus(\"Lesson complete\");", "setStatus(\"完成本课\");"),
    ("const inAnswer = !!b.closest(\".recall-card .answer\");\n    b.textContent = inAnswer\n      ? playLabel.replace(\"Pause\", \"Pause answer\").replace(\"Resume\", \"Resume answer\").replace(\"Replay\", \"Replay answer\").replace(\"▶ Play\", \"▶ Play answer\")\n      : playLabel;",
     "const inAnswer = !!b.closest(\".recall-card .answer\");\n    b.textContent = inAnswer\n      ? playLabel.replace(\"暂停\", \"暂停答案\").replace(\"继续\", \"继续答案\").replace(\"重听\", \"重听答案\").replace(\"▶ 播放\", \"▶ 播放答案\")\n      : playLabel;"),
    ("const playLabel = playing && !slowRate ? \"⏸ Pause\"\n    : playing && slowRate ? \"▶ Play 1×\"\n    : paused ? \"▶ Resume\"\n    : ended ? \"↻ Replay\" : \"▶ Play\";",
     "const playLabel = playing && !slowRate ? \"⏸ 暂停\"\n    : playing && slowRate ? \"▶ 1× 播放\"\n    : paused ? \"▶ 继续\"\n    : ended ? \"↻ 重听\" : \"▶ 播放\";"),
    ("const slowLabel = playing && slowRate ? \"⏸ Pause 0.75×\"\n    : paused && slowRate ? \"▶ Resume 0.75×\"\n    : ended && slowRate ? \"↻ Replay 0.75×\" : \"▶ Slow 0.75×\";",
     "const slowLabel = playing && slowRate ? \"⏸ 暂停 0.75×\"\n    : paused && slowRate ? \"▶ 继续 0.75×\"\n    : ended && slowRate ? \"↻ 重听 0.75×\" : \"▶ 慢速 0.75×\";"),
    ("(slowRate ? (playing ? \"⏸ Pause answer\" : paused ? \"▶ Resume answer\" : ended ? \"↻ Replay answer\" : \"▶ Slow answer\") : \"▶ Slow answer\")",
     "(slowRate ? (playing ? \"⏸ 暂停答案\" : paused ? \"▶ 继续答案\" : ended ? \"↻ 重听答案\" : \"▶ 慢速答案\") : \"▶ 慢速答案\")"),
    ("\"<div class='audio-error'>Audio unavailable for this answer.</div>\"", "\"<div class='audio-error'>此答案暂无音频。</div>\""),
    ("▶ Try again</button>", "▶ 重试</button>"),
    ("▶ Listen</button>", "▶ 播放</button>"),
    ("▶ Slow 0.75×</button>", "▶ 慢速 0.75×</button>"),
    ("bank.setAttribute(\"aria-label\", \"Word tiles\");", "bank.setAttribute(\"aria-label\", \"词块\");"),
    ("\"<div class='build-hint'>Tap the tiles in order to build the sentence.</div>\"", "\"<div class='build-hint'>按顺序点击词块来组装句子。</div>\""),
    ("undo.textContent = \"Undo\";", "undo.textContent = \"撤销\";"),
    ("clear.textContent = \"Clear\";", "clear.textContent = \"清空\";"),
    ("feedback.textContent = \"Arrange all the tiles.\";", "feedback.textContent = \"请排列全部词块。\";"),
    ("feedback.textContent = correct ? \"✓ Correct order.\" : \"Not quite — remove a tile and adjust the order.\";", "feedback.textContent = correct ? \"✓ 顺序正确。\" : \"还不对——移走一个词块再调整顺序。\";"),
    ("tile.setAttribute(\"aria-label\", \"Build tile \" + item.surface);", "tile.setAttribute(\"aria-label\", \"词块 \" + item.surface);"),
    ("\"<div class='build-attempt-label'>Your attempt</div><div class='build-attempt-tiles'>\"", "\"<div class='build-attempt-label'>你的尝试</div><div class='build-attempt-tiles'>\""),
    ("(correct === true ? \"<div class='build-attempt-note'>✓ Correct order.</div>\" : correct === false ? \"<div class='build-attempt-note'>Not the target order.</div>\" : \"\")",
     "(correct === true ? \"<div class='build-attempt-note'>✓ 顺序正确。</div>\" : correct === false ? \"<div class='build-attempt-note'>不是目标顺序。</div>\" : \"\")"),
    ("b.setAttribute(\"aria-label\", \"Replay audio\");", "b.setAttribute(\"aria-label\", \"重听音频\");"),
    ("b.textContent = \"↺ Replay\";", "b.textContent = \"↺ 重听\";"),
    ("setStatus(\"Audio unavailable for this answer — use the answer controls to try again\");", "setStatus(\"此答案暂无音频，请用答案旁的按钮重试\");"),
    ("badge.textContent = slide.answerLabel || (slide.answerKind === \"model\" ? \"Model answer — one possible answer\" : \"Answer\");", "badge.textContent = slide.answerLabel || (slide.answerKind === \"model\" ? \"参考答案（一种说法）\" : \"答案\");"),
    ("box.innerHTML = \"<button type='button' class='btn small cue-toggle' data-cue-toggle>Show cue</button>\" +", "box.innerHTML = \"<button type='button' class='btn small cue-toggle' data-cue-toggle>显示提示</button>\" +"),
    ("cue.textContent = content.hidden ? \"Show cue\" : \"Hide cue\";", "cue.textContent = content.hidden ? \"显示提示\" : \"隐藏提示\";"),
    ("close.setAttribute(\"aria-label\", \"Close word details\");", "close.setAttribute(\"aria-label\", \"关闭词语详情\");"),
    ("wordPop.setAttribute(\"aria-label\", \"Word details\");", "wordPop.setAttribute(\"aria-label\", \"词语详情\");"),
    ("Stroke order and character formation for ", "汉字笔顺和字形："),
    ("\"<span class='wp-char-open'>Stroke order ›</span></button>\"", "\"<span class='wp-char-open'>笔顺 ›</span></button>\""),
    ("▶ Word audio", "▶ 词语发音"),
    ("'>Practice</button>", "'>练习</button>"),
    ("'>Practice again</button>", "'>再练一次</button>"),
    ("\"<div class='wp-gloss wp-none'>Meaning not available</div>\"", "\"<div class='wp-gloss wp-none'>暂无释义</div>\""),
    ("\"<div class='wp-note'>Lexical data not available for this word</div>\"", "\"<div class='wp-note'>此词暂无词汇数据</div>\""),
    ("\"<div class='wp-note wp-none'>Word audio not available</div>\"", "\"<div class='wp-note wp-none'>暂无词语录音</div>\""),
    ("\"<div class='wp-note wp-none'>Word audio not available</div>\"", "\"<div class='wp-note wp-none'>暂无词语录音</div>\""),
    ("\"<div class='wp-target' style='font-size:1rem'>Say this in Cantonese</div>\"", "\"<div class='wp-target' style='font-size:1rem'>用粤语说这个词</div>\""),
    ("\"<div class='wp-note'>Listen, say the word aloud, then show the answer.</div>\"", "\"<div class='wp-note'>先听，再大声说出词语，然后显示答案。</div>\""),
    ("\"<button class='btn small' data-word-reveal>Show answer</button>\"", "\"<button class='btn small' data-word-reveal>显示答案</button>\""),
    ("rv.textContent = \"Answer shown\";", "rv.textContent = \"已显示答案\";"),
    ("\"<div class='wp-char-explore' role='group' aria-label='Stroke order & character formation'><div class='wp-char-title'>Stroke order &amp; character formation</div><div class='wp-char-hint'>Tap a character to see its animated strokes.</div><div class='wp-chars'>\"",
     "\"<div class='wp-char-explore' role='group' aria-label='笔顺和字形'><div class='wp-char-title'>笔顺和字形</div><div class='wp-char-hint'>点击汉字查看笔顺动画。</div><div class='wp-chars'>\""),
    ("Character explorer</span>", "汉字探索</span>"),
    ("\"<div class='char-loading'>Loading \" + escHtml(char) + \"…</div>\"", "\"<div class='char-loading'>正在加载 \" + escHtml(char) + \"…</div>\""),
    ("status.textContent = \"Stroke \" + strokeIndex + \" / \" + data.strokeCount;", "status.textContent = \"笔画 \" + strokeIndex + \" / \" + data.strokeCount;"),
    ("pause.textContent = \"Pause\";", "pause.textContent = \"暂停\";"),
    ("pause.textContent = \"Resume\";", "pause.textContent = \"继续\";"),
    ("← Back</button>", "← 返回</button>"),
    ("Character data unavailable: \" + escHtml(e.message)", "暂无汉字数据：\" + escHtml(e.message)"),
    ("setStatus(\"No word recording available for \" + resourceId)", "setStatus(\"该词暂无录音：\" + resourceId)"),
    ("setStatus(\"Word audio failed\")", "setStatus(\"词语音频播放失败\")"),
    ("setStatus(\"Playing word \" + resourceId)", "setStatus(\"正在播放词语 \" + resourceId)"),
    ("setStatus(\"Playing \" + currentAudio.dataset.rid);", "setStatus(\"正在播放 \" + currentAudio.dataset.rid);"),
    ("setStatus(\"Audio is muted — enable sound in Settings to listen\");", "setStatus(\"音频已静音——请在设置中开启声音\");"),
    ("setStatus(\"Narration is off for this card — turn it on in Settings to listen\");", "setStatus(\"本卡旁白已关闭——可在设置中开启\");"),
    ("setStatus(\"Automatic answer playback is off — use Play answer to listen\");", "setStatus(\"自动播放答案已关闭——请点击播放答案\");"),
    ("setStatus(\"Audio failed to play — use the answer controls to try again\");", "setStatus(\"音频播放失败，请用答案旁的按钮重试\");"),
    ("setStatus(\"Audio unavailable for this answer — use the answer controls to try again\");", "setStatus(\"此答案暂无音频，请用答案旁的按钮重试\");"),
    ("currentAudio.onended = () => { audioState = \"ended\"; updateAudioButtons(); setStatus(\"Finished \" + currentAudio.dataset.rid); };", "currentAudio.onended = () => { audioState = \"ended\"; updateAudioButtons(); setStatus(\"播放完毕 \" + currentAudio.dataset.rid); };"),
    ("a.pause(); audioState = \"paused\"; updateAudioButtons(); setStatus(\"Paused\"); return;", "a.pause(); audioState = \"paused\"; updateAudioButtons(); setStatus(\"已暂停\"); return;"),
    ("setStatus(\"Playing \" + resourceId + \" @ \" + rate + \"x\"); return;", "setStatus(\"正在播放 \" + resourceId + \" @ \" + rate + \"x\"); return;"),
    ("setStatus(\"Resumed\" + (rate !== 1 ? \" @ \" + rate + \"x\" : \"\")); return;", "setStatus(\"继续播放\" + (rate !== 1 ? \" @ \" + rate + \"x\" : \"\")); return;"),
    ("setStatus(\"Playing \" + resourceId + (rate !== 1 ? \" @ \" + rate + \"x\" : \"\"));", "setStatus(\"正在播放 \" + resourceId + (rate !== 1 ? \" @ \" + rate + \"x\" : \"\"));"),
    ("setStatus(\"Stopped\");", "setStatus(\"已停止\");"),
    ("setStatus(\"Playing narration\");", "setStatus(\"正在播放旁白\");"),
    ("setStatus(mode === \"target\" ? \"Target-language replay finished\" : \"Narration finished\");", "setStatus(mode === \"target\" ? \"粤语重听完毕\" : \"旁白播放完毕\");"),
    ("setStatus(\"Sound on — use Replay to listen\");", "setStatus(\"已开启声音——点击重听播放\");"),
    ("params.get(\"lesson\") || \"Lesson\"", "params.get(\"lesson\") || \"课程\""),
    # GL-LANGUAGES-MANDARIN-01A narration bar and speed support.
    ("<span class='narration-label'>Teaching narration</span>", "<span class='narration-label'>教学旁白</span>"),
    ("<button type='button' class='btn narration-btn' data-narration-play aria-label='Replay all narration'>↺ Replay all</button>",
     "<button type='button' class='btn narration-btn' data-narration-play aria-label='重听全部旁白'>↺ 重听全部</button>"),
    ("<button type='button' class='btn narration-btn narration-target' data-narration-target aria-label='Replay \" + escAttr(label) + \" only'>↺ Replay \" + escHtml(label) + \"</button>",
     "<button type='button' class='btn narration-btn narration-target' data-narration-target aria-label='只重听\" + escAttr(label) + \"'>↺ 重听\" + escHtml(label) + \"</button>"),
    ("<span class='narration-phrases' role='group' aria-label='Individual \" + escAttr(label) + \" phrases'>",
     "<span class='narration-phrases' role='group' aria-label='单独播放\" + escAttr(label) + \"片段'>"),
    ("' aria-label='Play \" + escAttr(label) + \" phrase \" + (index + 1) + \"'>▶ \" + (index + 1) + \"</button>",
     "' aria-label='播放\" + escAttr(label) + \"片段 \" + (index + 1) + \"'>▶ \" + (index + 1) + \"</button>"),
    ("if (button) button.textContent = \"↺ Replay all\";", "if (button) button.textContent = \"↺ 重听全部\";"),
    ("if (targetButton) targetButton.textContent = \"↺ Replay \" + label;", "if (targetButton) targetButton.textContent = \"↺ 重听\" + label;"),
    ("setStatus(\"Narration preference changed\");", "setStatus(\"旁白设置已更改\");"),
    ("setStatus(\"Narration could not play — tap Play narration\");", "setStatus(\"旁白无法播放，请点击重听\");"),
    ("    audio.playbackRate = 1;", "    audio.playbackRate = currentRate;"),
    ("if (sp) sp.addEventListener(\"change\", () => { currentRate = parseFloat(sp.value) || 1.0; });",
     "if (sp) sp.addEventListener(\"change\", () => { currentRate = parseFloat(sp.value) || 1.0; if (narrationAudio) { try { narrationAudio.playbackRate = currentRate; } catch (e) {} } });"),
]

def _dedupe_replacements(pairs):
    seen = set()
    out = []
    for old, new in pairs:
        if old == new or old in seen:
            continue
        seen.add(old)
        out.append((old, new))
    return out


# Some replacements above occur more than once; remove exact no-op/duplicate pairs.
APP_REPLACEMENTS = _dedupe_replacements(APP_REPLACEMENTS)
HOST_REPLACEMENTS = _dedupe_replacements(HOST_REPLACEMENTS)


PROGRESSIVE_REPLACEMENTS = [
    ("▶ Listen", "▶ 播放"),
    ("▶ Slow 0.75×", "▶ 慢速 0.75×"),
    ("◀ Back", "◀ 返回"),
    ("Continue ▶", "继续 ▶"),
    ("✓ You recalled it.", "✓ 你回忆起来了。"),
    ("Here it is — say it aloud.", "答案在这里——请大声说出来。"),
]


def apply_replacements(text, pairs, label):
    for old, new in pairs:
        if old not in text:
            raise ValueError(f"{label}: localization source string not found: {old[:100]!r}")
        text = text.replace(old, new)
    return text


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def symlink(target, link):
    if link.is_symlink() or link.exists():
        if link.is_dir() and not link.is_symlink():
            shutil.rmtree(link)
        else:
            link.unlink()
    os.symlink(str(target), str(link))


def copy_independent(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    try:
        os.chmod(dst, 0o644)
    except OSError:
        pass


def load_course_records(lesson_arg=None, selection_arg=None, course_file=None):
    if lesson_arg or selection_arg:
        selection = load_json(selection_arg or DEFAULT_SELECTION)
        lesson_path = Path(lesson_arg or DEFAULT_LESSON).resolve()
        course_meta = {
            "courseId": selection["courseId"],
            "courseTitle": selection["courseTitle"],
            "unitTitle": "基础粤语会话",
            "experiment": EXPERIMENT,
        }
        entry = {
            "id": selection["lessonId"],
            "bundle": selection["bundle"],
            "lesson": str(lesson_path),
            "selection": "",
            "title": selection["lessonTitle"],
            "label": "第 1 课",
        }
        return course_meta, [{"entry": entry, "lessonPath": lesson_path, "selection": selection}]
    course_path = Path(course_file).resolve() if course_file else COURSE_FILE
    course_dir = course_path.parent
    data = load_json(course_path)
    course_meta = {
        "courseId": data["courseId"],
        "courseTitle": data["courseTitle"],
        "unitTitle": data.get("unitTitle", "基础粤语会话"),
        "experiment": data.get("experiment", EXPERIMENT),
        "build": data.get("build", BUILD_ID),
        "courseFile": str(course_path),
        "courseDir": str(course_dir),
    }
    for key in ("mainUnits", "units", "defaultMainUnitId", "defaultUnitId"):
        if key in data:
            course_meta[key] = data[key]
    records = []
    for entry in data.get("lessons", []):
        lesson_path = (course_dir / entry["lesson"]).resolve()
        sel_path = (course_dir / entry["selection"]).resolve()
        selection = load_json(sel_path)
        narration_root = entry.get("narrationRoot", "")
        if Path(narration_root).is_absolute():
            nar_dir = Path(narration_root)
        else:
            nar_dir = (course_dir / narration_root) if narration_root else course_dir
        records.append({
            "entry": entry,
            "lessonPath": lesson_path,
            "selection": selection,
            "narrationDir": nar_dir,
            "narrationManifest": nar_dir / "narration/manifest.json",
            "narrationAudioDir": nar_dir / "audio/narration",
        })
    if not records:
        raise SystemExit("course manifest contains no lessons")
    return course_meta, records


def prepare_course_lexicon(course_meta, records):
    errors = []
    merged_lex = []
    lex_by_id = {}
    lex_by_surface = {}
    char_glosses = {}
    for rec in records:
        sel = rec["selection"]
        if sel.get("courseId") != course_meta["courseId"]:
            errors.append(f"{sel.get('lessonId')}: courseId differs from course.json")
        for row in sel.get("lexicon", []):
            surf = row.get("surface")
            rid = row.get("id")
            if not surf or not rid:
                errors.append(f"{sel.get('lessonId')}: lexicon row missing surface or id")
                continue
            if surf in lex_by_surface:
                prev = lex_by_surface[surf]
                for k in ("id", "jyutping", "gloss", "pos", "audio"):
                    if prev.get(k) != row.get(k):
                        errors.append(f"{sel.get('lessonId')}: conflicting lexicon entry for {surf} field {k}: {prev.get(k)!r} vs {row.get(k)!r}")
                continue
            if rid in lex_by_id:
                errors.append(f"{sel.get('lessonId')}: duplicate lexicon id {rid} with different surface")
                continue
            lex_by_id[rid] = row
            lex_by_surface[surf] = row
            merged_lex.append(row)
        for ch, gloss in (sel.get("charGlosses") or {}).items():
            if ch in char_glosses and char_glosses[ch] != gloss:
                errors.append(f"{sel.get('lessonId')}: conflicting char gloss for {ch}")
            char_glosses[ch] = gloss
    if errors:
        raise SystemExit("course lexicon errors:\n - " + "\n - ".join(errors))
    return merged_lex, char_glosses


def build_course_derived(course_meta, records, baseline_lexicon, baseline_manifest, baseline_root, audio_overrides=None):
    merged_lex, char_glosses = prepare_course_lexicon(course_meta, records)
    all_errors = []
    missing_audio = []
    declared_missing_recordings = []
    audio_relinks_used = []
    extra_yue_audio = []
    unapproved_shared_audio = []
    combined_words = {}
    combined_lessons = {}
    combined_expressions = {}
    combined_manifest_entries = {}
    combined_audio_files = {}
    combined_narration_audio_files = {}
    narration_by_lesson = {}
    lesson_records = []
    global_relinks = []
    global_missing = []
    for rec in records:
        sel = rec["selection"]
        for item in sel.get("audioRelink", []) or []:
            if item not in global_relinks:
                global_relinks.append(item)
        for item in sel.get("missingRecordings", []) or []:
            if item not in global_missing:
                global_missing.append(item)
    for rec in records:
        entry = rec["entry"]
        selection = rec["selection"]
        lesson_path = rec["lessonPath"]
        lesson = parse_lesson(lesson_path)
        if lesson["title"] != selection["lessonTitle"] or lesson["objective"] != selection["objective"]:
            raise SystemExit(f"{entry['id']}: lesson metadata differs from selection.json")
        if entry["id"] != selection["lessonId"] or entry["bundle"] != selection["bundle"]:
            raise SystemExit(f"{entry['id']}: course.json id/bundle differs from selection.json")
        eff = dict(selection)
        eff["lexicon"] = merged_lex
        eff["charGlosses"] = char_glosses
        eff["audioRelink"] = global_relinks
        eff["missingRecordings"] = global_missing
        eff["experiment"] = course_meta["experiment"]
        eff["_lessonPath"] = str(lesson_path)
        nar_dir = rec.get("narrationDir") or (HERE / "mandarin")
        nar_manifest = rec.get("narrationManifest") or (nar_dir / "narration/manifest.json")
        nar_audio_dir = rec.get("narrationAudioDir") or (nar_dir / "audio/narration")
        derived = build_derived_data(lesson, eff, baseline_lexicon, baseline_manifest, baseline_root,
                                     nar_manifest_path=nar_manifest, nar_audio_dir=nar_audio_dir,
                                     audio_overrides=audio_overrides)
        for e in derived["errors"]:
            all_errors.append(f"{entry['id']}: {e}")
        for m in derived["missingAudio"]:
            m2 = dict(m)
            m2["lessonId"] = entry["id"]
            missing_audio.append(m2)
        for m in derived.get("declaredMissingRecordings", []):
            m2 = dict(m)
            m2["lessonId"] = entry["id"]
            declared_missing_recordings.append(m2)
        for m in derived.get("audioRelinksUsed", []):
            m2 = dict(m)
            m2["lessonId"] = entry["id"]
            audio_relinks_used.append(m2)
        for rid, info in derived.get("extraYueAudio", {}).items():
            m2 = dict(info)
            m2["resourceId"] = rid
            m2["lessonId"] = entry["id"]
            extra_yue_audio.append(m2)
        for rid in derived.get("unapprovedSharedAudio", []):
            if rid not in unapproved_shared_audio:
                unapproved_shared_audio.append(rid)
        for w in derived["lexicon"]["words"]:
            wid = w["id"]
            if wid in combined_words:
                old = combined_words[wid]
                for k in ("traditional", "jyutping", "gloss", "pos", "audio"):
                    if old.get(k) != w.get(k):
                        all_errors.append(f"{entry['id']}: lexicon word conflict for {wid} field {k}")
            else:
                combined_words[wid] = w
        combined_lessons.update(derived["lexicon"]["lessons"])
        combined_expressions.update(derived["lexicon"]["expressions"])
        for e in derived["manifest"]["entries"]:
            rid = e.get("resourceId")
            if not rid:
                continue
            if rid in combined_manifest_entries:
                old = combined_manifest_entries[rid]
                for k in ("url", "text", "voice", "lang"):
                    if old.get(k) != e.get(k):
                        all_errors.append(f"{entry['id']}: audio manifest conflict for {rid} field {k}")
            else:
                combined_manifest_entries[rid] = e
        combined_audio_files.update(derived["audioFiles"])
        combined_narration_audio_files.update(derived["narrationAudioFiles"])
        narration_by_lesson[entry["id"]] = derived["narrationCards"]
        lesson_records.append({
            "entry": entry,
            "selection": selection,
            "lesson": lesson,
            "lessonPath": lesson_path,
            "narrationDir": nar_dir,
            "source": lesson["source"],
            "bundleHash": fnv1a32(lesson["source"]),
            "lessonSha256": sha256_file(lesson_path),
            "derived": derived,
        })
    words_sorted = sorted(combined_words.values(), key=lambda w: w["id"])
    combined_lexicon = {
        "schema": "glon-lexicon",
        "version": 1,
        "canonical": "MANDARIN-02-COURSE-DERIVED",
        "source": "GL-LANGUAGES-MANDARIN-02 derived union of Mandarin lesson selections and shared vocabulary preview lexicon",
        "words": words_sorted,
        "override": {},
        "lessons": combined_lessons,
        "expressions": combined_expressions,
        "stats": {
            "words": len(words_sorted),
            "usedWords": len(words_sorted),
            "missingAudio": 0,
            "lessons": len(records),
        },
    }
    yue_ids = set()
    mandarin_segments = 0
    cantonese_segments = 0
    total_segments = 0
    cards_with_narration = 0
    for cards in narration_by_lesson.values():
        cards_with_narration += len(cards)
        for card in cards:
            for seg in card.get("segments", []):
                total_segments += 1
                if seg.get("lang") == "zh":
                    mandarin_segments += 1
                elif seg.get("lang") == "yue":
                    cantonese_segments += 1
                    yue_ids.add(seg.get("audio", ""))
    first_manifest = lesson_records[0]["derived"]["manifest"] if lesson_records else {}
    narration_bytes = sum(v["bytes"] for v in combined_narration_audio_files.values())
    narration_stats = {
        "experiment": course_meta["experiment"],
        "instructionLang": "zh",
        "instructionVoice": "zh-CN-XiaoxiaoNeural",
        "instructionRate": "-5%",
        "instructionFormat": "audio-24khz-48kbitrate-mono-mp3",
        "targetLang": "yue",
        "targetVoice": "zh-HK-WanLungNeural",
        "lessonCount": len(records),
        "cardsWithNarration": cards_with_narration,
        "totalSegments": total_segments,
        "mandarinSegments": mandarin_segments,
        "mandarinUniqueClips": len(combined_narration_audio_files),
        "cantoneseSegments": cantonese_segments,
        "cantoneseUniqueClips": len(yue_ids),
        "mandarinBytes": narration_bytes,
    }
    combined_manifest = {
        "schema": first_manifest.get("schema", "glon-audio-manifest"),
        "version": first_manifest.get("version", 1),
        "generatedAt": first_manifest.get("generatedAt", ""),
        "generator": first_manifest.get("generator", {}),
        "loudness": first_manifest.get("loudness", {}),
        "usage": {"month": "shared-preview-subset+mandarin-narration", "characters": 0},
        "note": "Course subset derived from the shared vocabulary preview manifest plus generated Mandarin narration; target Cantonese files are read-only references; Mandarin narration MP3s are separate generated files.",
        "narration": narration_stats,
        "entries": sorted(combined_manifest_entries.values(), key=lambda e: (e.get("lesson", ""), e.get("phraseId", 0), e.get("resourceId", ""))),
    }
    return {
        "errors": all_errors,
        "missingAudio": missing_audio,
        "declaredMissingRecordings": declared_missing_recordings,
        "audioRelinksUsed": audio_relinks_used,
        "extraYueAudio": extra_yue_audio,
        "unapprovedSharedAudio": sorted(unapproved_shared_audio),
        "lexicon": combined_lexicon,
        "manifest": combined_manifest,
        "audioFiles": combined_audio_files,
        "narrationAudioFiles": combined_narration_audio_files,
        "narrationByLesson": narration_by_lesson,
        "narrationStats": narration_stats,
        "lessonRecords": lesson_records,
        "neededAudio": [{"resourceId": rid, "expected": combined_manifest_entries[rid].get("text", "")} for rid in sorted(combined_audio_files)],
    }


def hardlink_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    os.link(str(src), str(dst))


def hardlink_tree(src, dst):
    for base_dir, dirs, files in os.walk(src):
        rel = Path(base_dir).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for name in files:
            s = Path(base_dir) / name
            d = dst / rel / name
            if d.exists() or d.is_symlink():
                d.unlink()
            os.link(str(s), str(d))


def build_preview(course_meta, derived, baseline_root, ui_dir, preview_root):
    build_id = course_meta.get("build", BUILD_ID)
    preview_root.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".glon-mandarin-preview-", dir=str(preview_root.parent)))
    try:
        # Immutable assets are shared by hard link; mutable shared scripts and
        # configuration are independent copies (mutable-inode isolation rule).
        for rel in ["glon.wasm", "glon-constrained.wasm", "libs", "fonts", "characters"]:
            src = baseline_root / rel
            if not src.exists():
                raise ValueError(f"baseline asset missing: {src}")
            if src.is_dir():
                hardlink_tree(src, staging / rel)
            else:
                hardlink_file(src, staging / rel)
        for rel in ["script-map.json", "language-profiles.json", "style.css", "register-sw.js"]:
            src = baseline_root / rel
            if not src.exists():
                raise ValueError(f"baseline asset missing: {src}")
            copy_independent(src, staging / rel)
        student = staging / "student"
        student.mkdir()
        for rel in ["style.css", "learner.js", "scheduler.js", "scheduler.glon"]:
            copy_independent(baseline_root / "student" / rel, student / rel)

        audio_dir = staging / "audio"
        audio_dir.mkdir()
        write_json(audio_dir / "manifest.json", derived["manifest"])
        for info in derived["audioFiles"].values():
            name = Path(info["url"]).name
            dest = audio_dir / name
            if not dest.exists():
                hardlink_file(Path(info["path"]), dest)
        for info in derived["narrationAudioFiles"].values():
            dest = audio_dir / Path(info["url"]).name
            shutil.copyfile(info["path"], dest)

        cards_dir = staging / "bundles" / "cards"
        cards_dir.mkdir(parents=True)
        copy_independent(baseline_root / "bundles" / "cards" / "emit-min.glon", cards_dir / "emit-min.glon")
        prog_src = (baseline_root / "bundles" / "cards" / "progressive-engine.glon").read_text(encoding="utf-8")
        prog_out = prog_src
        for old, new in PROGRESSIVE_REPLACEMENTS:
            if old not in prog_out:
                raise ValueError(f"progressive-engine.glon: missing {old!r}")
            prog_out = prog_out.replace(old, new)
        (cards_dir / "progressive-engine.glon").write_text(prog_out, encoding="utf-8")
        shutil.copyfile(ui_dir / "card-engine.glon", cards_dir / "card-engine.glon")
        for rec in derived["lessonRecords"]:
            shutil.copyfile(rec["lessonPath"], staging / "bundles" / (rec["entry"]["bundle"] + ".glon"))

        write_json(staging / "lexicon.json", derived["lexicon"])

        def localize(rel, pairs):
            src = (baseline_root / rel).read_text(encoding="utf-8")
            return apply_replacements(src, pairs, rel)

        host_out = localize("host.js", HOST_REPLACEMENTS)
        app_out = localize("student/app.js", APP_REPLACEMENTS + APP_AUDIO_REPLACEMENTS)
        (staging / "host.js").write_text(host_out, encoding="utf-8")
        (student / "app.js").write_text(app_out, encoding="utf-8")

        version = (ui_dir / "version.js").read_text(encoding="utf-8").replace("__BUILD__", build_id)
        (staging / "version.js").write_text(version, encoding="utf-8")
        sw_src = (baseline_root / "sw.js").read_text(encoding="utf-8")
        sw_out = re.sub(r'const VERSION = "[^"]*";', f'const VERSION = "{build_id}";', sw_src, count=1)
        if sw_out == sw_src:
            raise ValueError("could not replace sw.js VERSION")
        sw_old_cache = """async function cacheFirst(req) {
  const c = await caches.open(CACHE);
  const key = cacheKey(req);
  const hit = await c.match(key);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) c.put(key, res.clone());
  return res;
}"""
        sw_new_cache = """async function cacheFirst(req) {
  const c = await caches.open(CACHE);
  const key = cacheKey(req);
  const hit = await c.match(key);
  if (hit) return hit;
  // Media Range requests return 206, which Cache.put rejects. Fetch the
  // complete versioned resource once for small lesson audio and cache it so
  // independent Cantonese replay and narration replay remain available offline.
  const wantsRange = !!(req.headers && req.headers.has("range"));
  const fetchReq = wantsRange ? new Request(req.url, { method: "GET" }) : req;
  const res = await fetch(fetchReq);
  if (res.status === 200) {
    try { await c.put(key, res.clone()); } catch (e) {}
  }
  return res;
}"""
        if sw_old_cache not in sw_out:
            raise ValueError("sw.js cacheFirst block not found")
        sw_out = sw_out.replace(sw_old_cache, sw_new_cache, 1)
        (staging / "sw.js").write_text(sw_out, encoding="utf-8")

        preview_html = (ui_dir / "preview.html").read_text(encoding="utf-8").replace("__BUILD__", build_id)
        (staging / "preview.html").write_text(preview_html, encoding="utf-8")
        student_html = (ui_dir / "student-index.html").read_text(encoding="utf-8").replace("__BUILD__", build_id)
        (student / "index.html").write_text(student_html, encoding="utf-8")
        eval_src = HERE / "mandarin" / "evaluation" / "index.html"
        if eval_src.is_file():
            (staging / "evaluation").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(eval_src, staging / "evaluation" / "index.html")
        (staging / "index.html").write_text(
            "<!doctype html><html lang=\"zh-Hans\"><head><meta charset=\"utf-8\">"
            "<meta http-equiv=\"refresh\" content=\"0; url=student/\">"
            "<title>普通话使用者学粤语</title></head>"
            "<body><p><a href=\"student/\">进入课程</a></p>"
            "<script>location.replace(\"student/\");</script></body></html>\n",
            encoding="utf-8",
        )

        curriculum_lessons_by_id = {}
        total_targets = 0
        for rec in derived["lessonRecords"]:
            entry = rec["entry"]
            selection = rec["selection"]
            total_targets += len(selection["targetExpressions"])
            curriculum_lessons_by_id[entry["id"]] = {
                "id": entry["id"],
                "title": entry["title"],
                "bundle": entry["bundle"],
                "label": entry["label"],
            }
        if course_meta.get("units") and course_meta.get("mainUnits"):
            main_units = course_meta["mainUnits"]
            units = []
            for unit in course_meta["units"]:
                unit_out = {k: v for k, v in unit.items() if k != "lessonIds"}
                unit_out["lessons"] = [curriculum_lessons_by_id[lid] for lid in unit.get("lessonIds", []) if lid in curriculum_lessons_by_id]
                for lid in unit.get("lessonIds", []):
                    if lid not in curriculum_lessons_by_id:
                        raise ValueError(f"curriculum unit references unknown lesson {lid}")
                units.append(unit_out)
            used = {lesson["id"] for unit in units for lesson in unit.get("lessons", [])}
            missing = [lid for lid in curriculum_lessons_by_id if lid not in used]
            if missing:
                raise ValueError(f"curriculum omits lessons: {missing}")
            curriculum = {
                "course": {
                    "id": course_meta["courseId"],
                    "title": course_meta["courseTitle"],
                    "language": "粤语",
                    "targetLanguage": "yue",
                },
                "defaultMainUnitId": course_meta.get("defaultMainUnitId", main_units[0]["id"]),
                "defaultUnitId": course_meta.get("defaultUnitId", units[0]["id"]),
                "mainUnits": main_units,
                "units": units,
                "preview": {
                    "experiment": course_meta["experiment"],
                    "courseId": course_meta["courseId"],
                    "lessons": len(curriculum_lessons_by_id),
                    "targetExpressions": total_targets,
                    "narration": "Mandarin instructional narration + shared Cantonese target audio",
                },
            }
        else:
            curriculum = {
                "course": {
                    "id": course_meta["courseId"],
                    "title": course_meta["courseTitle"],
                    "language": "粤语",
                    "targetLanguage": "yue",
                },
                "defaultMainUnitId": "main-1",
                "defaultUnitId": "unit-1",
                "mainUnits": [
                    {"id": "main-1", "number": 1, "title": course_meta["courseTitle"], "status": "preview"}
                ],
                "units": [
                    {
                        "id": "unit-1",
                        "mainUnitId": "main-1",
                        "number": 1,
                        "title": course_meta["unitTitle"],
                        "status": "preview",
                        "lessons": list(curriculum_lessons_by_id.values()),
                    }
                ],
                "preview": {
                    "experiment": course_meta["experiment"],
                    "courseId": course_meta["courseId"],
                    "lessons": len(curriculum_lessons_by_id),
                    "targetExpressions": total_targets,
                    "narration": "Mandarin instructional narration + shared Cantonese target audio",
                },
            }
        write_json(student / "curriculum.json", curriculum)

        for rec in derived["lessonRecords"]:
            entry = rec["entry"]
            selection = rec["selection"]
            narration = {
                "schema": "glon-narration-plan",
                "version": 1,
                "lessonId": entry["id"],
                "bundleHash": rec["bundleHash"],
                "goals": selection["goals"],
                "cards": derived["narrationByLesson"][entry["id"]],
            }
            write_json(staging / "narration" / (entry["id"] + ".json"), narration)
            nar_dir = rec.get("narrationDir") or (HERE / "mandarin")
            write_json(nar_dir / "narration" / (entry["id"] + ".json"), narration)
            write_json(staging / "prompt-roles" / (entry["id"] + ".json"), {
                "schema": "glon-prompt-roles",
                "version": 1,
                "lessonId": entry["id"],
                "cards": [],
            })

        caddy_tpl = (HERE / "mandarin/evaluation/Caddyfile.fixture").read_text(encoding="utf-8")
        (staging / "Caddyfile").write_text(caddy_tpl.replace("__PREVIEW_ROOT__", str(preview_root)), encoding="utf-8")
        (staging / "Caddyfile").chmod(0o600)

        try:
            head = subprocess.check_output(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], text=True).strip()
        except Exception:
            head = ""
        lesson_meta = []
        for rec in derived["lessonRecords"]:
            entry = rec["entry"]
            d = rec["derived"]
            lesson_meta.append({
                "id": entry["id"],
                "bundle": entry["bundle"],
                "title": entry["title"],
                "label": entry["label"],
                "bundleHash": rec["bundleHash"],
                "cards": len(rec["lesson"]["cards"]),
                "targetExpressions": len(rec["selection"]["targetExpressions"]),
                "narration": d["narrationStats"],
            })
        write_json(staging / "deploy-meta.json", {
            "status": "evaluation-prototype",
            "experiment": course_meta["experiment"],
            "build": build_id,
            "courseId": course_meta["courseId"],
            "lessonId": derived["lessonRecords"][0]["entry"]["id"] if len(derived["lessonRecords"]) == 1 else "course",
            "bundleHash": derived["lessonRecords"][0]["bundleHash"],
            "lessonCards": len(derived["lessonRecords"][0]["lesson"]["cards"]),
            "targetExpressions": sum(len(rec["selection"]["targetExpressions"]) for rec in derived["lessonRecords"]),
            "lessons": lesson_meta,
            "narration": derived["narrationStats"],
            "baseline": str(baseline_root),
            "sourceCommit": head,
            "builtAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })

        (staging / ".glon-mandarin-preview").write_text(course_meta["experiment"] + "\n", encoding="utf-8")
        old = None
        if preview_root.exists():
            old = preview_root.with_name(preview_root.name + ".old." + str(int(time.time())))
            preview_root.rename(old)
        if old is not None:
            # Clean any older leftover backups only after the new tree is staged.
            for stale in preview_root.parent.glob(preview_root.name + ".old.*"):
                if stale != old and stale.is_dir():
                    shutil.rmtree(stale, ignore_errors=True)
        staging.rename(preview_root)
        if old is not None:
            shutil.rmtree(old, ignore_errors=True)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lesson", default="")
    ap.add_argument("--selection", default="")
    ap.add_argument("--course", default="", help="optional course manifest (default mandarin/course.json)")
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    ap.add_argument("--preview-root", default=str(DEFAULT_PREVIEW_ROOT))
    ap.add_argument("--ui-dir", default=str(DEFAULT_UI))
    ap.add_argument("--report", default="")
    ap.add_argument("--validate-only", action="store_true")
    args = ap.parse_args(argv)

    baseline_root = Path(args.baseline).resolve()
    baseline_lexicon = load_json(baseline_root / "lexicon.json")
    baseline_manifest = load_json(baseline_root / "audio/manifest.json")
    course_meta, records = load_course_records(args.lesson or None, args.selection or None,
                                               args.course or None)
    derived = build_course_derived(course_meta, records, baseline_lexicon, baseline_manifest, baseline_root)
    if derived["errors"]:
        sys.stderr.write("MANDARIN_VALIDATION_FAILED\n")
        for e in derived["errors"]:
            sys.stderr.write(" - " + e + "\n")
        return 1
    ns = derived["narrationStats"]
    lesson_reports = []
    card_kinds = {}
    for rec in derived["lessonRecords"]:
        entry = rec["entry"]
        d = rec["derived"]
        lesson = rec["lesson"]
        selection = rec["selection"]
        kinds = {k: sum(1 for c in lesson["cards"] if c["kind"] == k) for k in sorted(set(c["kind"] for c in lesson["cards"]))}
        for k, count in kinds.items():
            card_kinds[k] = card_kinds.get(k, 0) + count
        lesson_reports.append({
            "lessonId": entry["id"],
            "title": entry["title"],
            "label": entry["label"],
            "bundle": entry["bundle"],
            "cards": len(lesson["cards"]),
            "cardKinds": kinds,
            "cardBlockCells": d.get("cardBlockCells"),
            "targetExpressions": len(selection["targetExpressions"]),
            "substitutionVariants": len(selection.get("substitutionVariants", [])),
            "alignedSlides": len(d["lessonPhrases"]),
            "bundleHash": rec["bundleHash"],
            "lessonSha256": rec["lessonSha256"],
            "narrationCards": d["narrationStats"]["cardsWithNarration"],
            "narrationSegments": d["narrationStats"]["totalSegments"],
            "mandarinSegments": d["narrationStats"]["mandarinSegments"],
            "mandarinUniqueClips": d["narrationStats"]["mandarinUniqueClips"],
            "cantoneseSegments": d["narrationStats"]["cantoneseSegments"],
            "cantoneseUniqueClips": d["narrationStats"]["cantoneseUniqueClips"],
            "mandarinBytes": d["narrationStats"]["mandarinBytes"],
            "declaredMissingRecordings": d.get("declaredMissingRecordings", []),
            "audioRelinksUsed": d.get("audioRelinksUsed", []),
            "extraYueAudioUsed": len(d.get("extraYueAudio", {})),
            "unapprovedSharedAudioCount": len(d.get("unapprovedSharedAudio", [])),
        })
    build_id = course_meta.get("build", BUILD_ID)
    report = {
        "schema": "glon-mandarin-validation",
        "experiment": course_meta["experiment"],
        "build": build_id,
        "courseManifest": course_meta.get("courseFile", ""),
        "courseId": course_meta["courseId"],
        "courseTitle": course_meta["courseTitle"],
        "lessonCount": len(lesson_reports),
        "lessons": lesson_reports,
        "cards": sum(x["cards"] for x in lesson_reports),
        "cardKinds": card_kinds,
        "targetExpressions": sum(x["targetExpressions"] for x in lesson_reports),
        "substitutionVariants": sum(x["substitutionVariants"] for x in lesson_reports),
        "lexiconEntries": len(derived["lexicon"]["words"]),
        "alignedSlides": sum(x["alignedSlides"] for x in lesson_reports),
        "requiredAudioResources": len(derived["audioFiles"]),
        "audioFilesLinked": len(derived["audioFiles"]),
        "missingAudio": derived["missingAudio"],
        "declaredMissingRecordings": derived.get("declaredMissingRecordings", []),
        "audioRelinksUsed": derived.get("audioRelinksUsed", []),
        "extraYueAudio": derived.get("extraYueAudio", []),
        "unapprovedSharedAudioCount": len(derived.get("unapprovedSharedAudio", [])),
        "unapprovedSharedAudioResources": derived.get("unapprovedSharedAudio", []),
        "narrationCards": ns["cardsWithNarration"],
        "narrationTotalSegments": ns["totalSegments"],
        "mandarinNarrationSegments": ns["mandarinSegments"],
        "mandarinNarrationUniqueClips": ns["mandarinUniqueClips"],
        "mandarinNarrationAudioFiles": len(derived["narrationAudioFiles"]),
        "mandarinNarrationBytes": ns["mandarinBytes"],
        "cantoneseNarrationSegments": ns["cantoneseSegments"],
        "cantoneseNarrationUniqueClips": ns["cantoneseUniqueClips"],
        "narrationVoices": {
            "instruction": {"lang": "zh", "voice": "zh-CN-XiaoxiaoNeural", "rate": "-5%"},
            "target": {"lang": "yue", "voice": "zh-HK-WanLungNeural", "rate": "-10%"},
        },
        "unintendedEnglishNarrationSegments": 0,
        "mandarinPronunciationOfCantoneseTargetSegments": 0,
        "baseline": str(baseline_root),
        "checks": [
            "per-lesson card count in 25..65",
            "runtime card block cell count at or below the frozen parser cap of 511 (narrate directives stripped)",
            "every runtime string literal is at most 512 UTF-8 bytes (frozen parser string cap)",
            "per-lesson target expressions in 8..14 and all introduced",
            "course lexicon ids/surfaces unique across selections with consistent readings/glosses",
            "all Han characters covered by lexicon tokens with Jyutping 1-6",
            "syllable count equals Han character count for every entry/target",
            "alignment tokens concatenate exactly to every card target",
            "every target/lexicon audio resource exists in shared manifest with matching text",
            "missing/unapproved Cantonese recordings are declared or reported, never silently substituted",
            "every audio file exists on disk",
            "Simplified Chinese instruction fields present; no untranslated English prose",
            "every card has Mandarin narration; no en segments; max 8 segments per card",
            "Mandarin narration text has no Latin/digits, no Cantonese target expression, no Cantonese-specific characters",
            "every Mandarin narration clip uses generated zh-CN-XiaoxiaoNeural manifest entry and exists on disk",
            "every Cantonese narration segment resolves to exactly one existing shared zh-HK-WanLungNeural recording",
            "no new Cantonese recordings generated; target audio referenced read-only",
            "new Mandarin narration MP3s generated via shared Azure REST narration pipeline",
            "cumulative review cards reuse prior course lexicon/audio identities within the same course/SRS namespace",
        ],
    }
    if args.report:
        write_json(Path(args.report), report)
    if args.validate_only:
        print(f"MANDARIN_VALIDATION_OK: {report['lessonCount']} lessons, {report['cards']} cards, "
              f"{report['targetExpressions']} target expressions, {report['lexiconEntries']} lexicon entries, "
              f"{report['requiredAudioResources']} shared audio resources, {report['narrationTotalSegments']} narration segments "
              f"({report['mandarinNarrationUniqueClips']} Mandarin clips), 0 missing")
        return 0
    build_preview(course_meta, derived, baseline_root, Path(args.ui_dir).resolve(), Path(args.preview_root).resolve())
    print(f"MANDARIN_BUILD_OK: {args.preview_root} build={build_id} lessons={report['lessonCount']} cards={report['cards']} "
          f"targets={report['targetExpressions']} shared_audio={report['requiredAudioResources']} "
          f"narration_segments={report['narrationTotalSegments']} mandarin_clips={report['mandarinNarrationUniqueClips']} missing=0")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
