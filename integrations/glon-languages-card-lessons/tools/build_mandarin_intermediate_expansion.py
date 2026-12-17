#!/usr/bin/env python3
"""Generate the complete Mandarin intermediate course from English source lessons
plus translator JSON files.

The single FSI 25 Session 1 prototype lesson is preserved unchanged.  Every
other FSI 25-30 session is converted to a Mandarin-instruction lesson with:

- a vocabulary-first block (8 introduced vocabulary items with independent
  Cantonese word recordings, each introduce -> recall);
- the source lesson's Cantonese targets, build tokens and shared Cantonese
  recordings preserved;
- natural Simplified-Chinese instructional text and Mandarin narration;
- a selection JSON compatible with build_mandarin_preview.py and
  build_mandarin_edition.py.

Usage:
  python3 tools/build_mandarin_intermediate_expansion.py --write
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TOOLS = HERE / "tools"
MANDARIN = HERE / "mandarin"
INTERMEDIATE = MANDARIN / "intermediate"
LESSONS_DIR = INTERMEDIATE / "lessons"
SELECTIONS_DIR = INTERMEDIATE / "selections"
TRANSLATIONS_DIR = INTERMEDIATE / "translations"
BASELINE = Path("/var/tmp/glon-fsi-vocab-01-preview")
ENGLISH_LESSONS = HERE / "lessons"

COURSE_ID = "yue-for-mandarin-01"
COURSE_TITLE = "普通话使用者学粤语"
EXPERIMENT = "GL-LANGUAGES-MANDARIN-INTERMEDIATE-02"
BUILD = "20261217-mandarin-intermediate-02"
NARRATION_REVISION = "mandarin-intermediate-02-narration-01"

FORBIDDEN_CANTONESE = set("唔該咩係佢邊識講聽謝見廣東話紐蘭晨嘅啲咗喺嚟冇乜哋嘢睇呢嗰乜咦喎")
ENGLISH_WORD_RE = re.compile(r"\b(?:the|this|lesson|please|repeat|hello|goodbye|thank you)\b", re.I)
LATIN_DIGIT_RE = re.compile(r"[A-Za-z0-9]")

UNIT_TITLES = {
    25: "FSI 第25课：复杂的会话句式",
    26: "FSI 第26课：雇佣厨师",
    27: "FSI 第27课：比较语言",
    28: "FSI 第28课：挂号信",
    29: "FSI 第29课：被车撞",
    30: "FSI 第30课：台风",
}

POS_ZH = {
    "pronoun": "代词", "verb": "动词", "adverb": "副词", "adjective": "形容词",
    "noun": "名词", "particle": "助词", "classifier": "量词", "measure word": "量词",
    "conjunction": "连词", "preposition": "介词", "phrase": "短语", "sentence": "句子",
    "numeral": "数词", "interjection": "叹词", "expression": "表达", "word": "词语",
}


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def q(s: str) -> str:
    return json.dumps(str(s), ensure_ascii=False)


def normalize_text(s: str) -> str:
    return re.sub(r"[，。！？、；：,.!?;:「」『』（）()\s]+", "", str(s or ""))


def clean_jyutping(jp: str) -> str:
    """Strip punctuation attached to Jyutping syllables in shared sentence rows."""
    toks = []
    for x in str(jp or "").split():
        x = re.sub(r"[^a-z0-9]", "", x.lower())
        if x:
            toks.append(x)
    return " ".join(toks)


def load_base_builder():
    spec = importlib.util.spec_from_file_location("build_mandarin_preview", TOOLS / "build_mandarin_preview.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def source_lesson_list():
    files = sorted(
        list((ENGLISH_LESSONS / "fsi-original-25").glob("fsi-original-25-day-*.glon"))
        + list((ENGLISH_LESSONS / "fsi-original-26").glob("fsi-original-26-day-*.glon"))
        + list((ENGLISH_LESSONS / "fsi-original-27").glob("fsi-original-27-day-*.glon"))
        + list((ENGLISH_LESSONS / "fsi-original-28").glob("fsi-original-28-day-*.glon"))
        + list((ENGLISH_LESSONS / "fsi-original-29").glob("fsi-original-29-day-*.glon"))
        + list((ENGLISH_LESSONS / "fsi-original-30").glob("fsi-original-30-day-*.glon"))
    )
    if len(files) != 44:
        raise SystemExit(f"expected 44 source English intermediate lessons, found {len(files)}")
    return files


def target_lesson_id(source_id: str) -> str:
    # fsi-original-25-day-02 -> mandarin-intermediate-25-day-02
    m = re.match(r"^fsi-original-(\d+)-day-(\d+)$", source_id)
    if not m:
        raise ValueError("bad source lesson id: " + source_id)
    return f"mandarin-intermediate-{m.group(1)}-day-{m.group(2)}"


def unit_id_for(source_id: str) -> str:
    m = re.match(r"^fsi-original-(\d+)-", source_id)
    return f"unit-fsi-original-{m.group(1)}"


def existing_selection_rows():
    """Rows already accepted in beginner/prototype selections (must stay consistent)."""
    by_surface = {}
    by_id = {}
    for p in [MANDARIN / "selection.json", MANDARIN / "selection-02.json",
              MANDARIN / "selection-03.json", MANDARIN / "selection-04.json",
              INTERMEDIATE / "selection.json"]:
        if not p.is_file():
            continue
        d = load_json(p)
        for row in d.get("lexicon", []):
            by_surface.setdefault(row["surface"], row)
            by_id.setdefault(row["id"], row)
    return by_surface, by_id


class ResourceIndex:
    def __init__(self, baseline_lex, baseline_manifest):
        self.words_by_id = {}
        self.words_by_surface = {}
        for w in baseline_lex.get("words", []):
            self.words_by_id[w.get("id")] = w
            if w.get("traditional"):
                # Prefer entries with audio, then non-sentence entries.
                cur = self.words_by_surface.get(w["traditional"])
                if cur is None:
                    self.words_by_surface[w["traditional"]] = w
                else:
                    def score(x):
                        return (1 if x.get("pos") != "sentence" else 0, 1 if x.get("audio") else 0)
                    if score(w) > score(cur):
                        self.words_by_surface[w["traditional"]] = w
        self.entries_by_id = {}
        self.entries_by_text = {}
        for e in baseline_manifest.get("entries", []):
            rid = e.get("resourceId")
            if rid:
                self.entries_by_id[rid] = e
            self.entries_by_text.setdefault(e.get("text", ""), []).append(e)
        # phrase target -> tokens from source lexicon lesson records
        self.lesson_tokens = {}
        for lid, lrec in (baseline_lex.get("lessons") or {}).items():
            for phrase in (lrec.get("phrases") or {}).values():
                target = phrase.get("target")
                toks = [t.get("surface") for t in phrase.get("tokens", []) if t.get("surface")]
                if target and toks:
                    self.lesson_tokens[(lid, target)] = toks

    def resolve_card_audio(self, target: str, source_audio: str):
        # Existing source id wins when present and its text matches target.
        if source_audio and source_audio in self.entries_by_id:
            e = self.entries_by_id[source_audio]
            if normalize_text(e.get("text")) == normalize_text(target):
                return source_audio
        cands = [e for e in self.entries_by_text.get(target, [])
                 if str(e.get("voice", "")).startswith("zh-HK-")]
        if not cands:
            nt = normalize_text(target)
            for text, es in self.entries_by_text.items():
                if normalize_text(text) == nt:
                    cands.extend([e for e in es if str(e.get("voice", "")).startswith("zh-HK-")])
        if not cands:
            return ""
        if source_audio:
            pref = [e for e in cands if e.get("resourceId") == source_audio]
            if len(pref) == 1:
                return pref[0]["resourceId"]
        # Deterministic choice among duplicate recordings.
        cands.sort(key=lambda e: (0 if e.get("kind") == "sentence" else 1, e.get("resourceId", "")))
        return cands[0]["resourceId"]

    def resolve_word_audio(self, word_surface: str, expected_id: str = ""):
        w = self.words_by_surface.get(word_surface)
        if expected_id and expected_id in self.words_by_id:
            w = self.words_by_id[expected_id] or w
        if not w:
            return None
        audio = w.get("audio") or ""
        if not audio:
            return None
        e = self.entries_by_id.get(audio)
        if not e or normalize_text(e.get("text")) != normalize_text(word_surface):
            # Try any exact recording for this surface that is a word.
            cands = [x for x in self.entries_by_text.get(word_surface, [])
                     if str(x.get("voice", "")).startswith("zh-HK-")]
            cands = [x for x in cands if x.get("kind") == "word"] or cands
            if not cands:
                return None
            cands.sort(key=lambda x: x.get("resourceId", ""))
            audio = cands[0]["resourceId"]
        if audio not in self.entries_by_id:
            return None
        return w, audio


def parse_translation_card_map(tr):
    out = {}
    for c in tr.get("cards", []):
        out[int(c["slide"])] = c
    return out


def safe_zh(text: str, forbidden_targets, fallback: str) -> str:
    s = str(text or "").strip()
    s = s.replace("\n", " ").replace("\r", " ")
    s = LATIN_DIGIT_RE.sub("", s)
    # Replace any Cantonese target expression before removing individual
    # Cantonese-specific characters.
    for t in sorted({x for x in forbidden_targets if x and len(x) >= 2}, key=len, reverse=True):
        if t in s:
            s = s.replace(t, "这个粤语说法")
    s = "".join("" if ch in FORBIDDEN_CANTONESE else ch for ch in s)
    s = re.sub(r"[“”\"（）()\[\]{}<>《》]", "", s)
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[，,。.；;：:！!？?、]{2,}", lambda m: m.group(0)[0], s)
    if len(re.findall(r"[\u3400-\u9fff]", s)) < 4:
        return fallback
    return s


def split_narration_segments(segs, fallback: str):
    vals = []
    for s in (segs or []):
        s = str(s).strip()
        if s:
            vals.append(s)
    if not vals:
        vals = [fallback]
    if len(vals) > 2:
        vals = ["".join(vals[:-1]), vals[-1]]
    return vals


def yue_segments_from_source(card, idx=None, card_audio=""):
    """Reuse source Cantonese narration only when the shared manifest resolves
    it uniquely (or the card's target audio selects the matching duplicate)."""
    out = []
    for seg in card.get("narration") or []:
        if seg.get("lang") != "yue" or not seg.get("text"):
            continue
        text = seg["text"]
        if idx is not None:
            matches = idx.entries_by_text.get(text, [])
            if len(matches) != 1:
                preferred = [e for e in matches if card_audio and e.get("resourceId") == card_audio]
                if len(preferred) != 1:
                    continue
        if text not in out:
            out.append(text)
    return out


def build_lesson(source_path: Path, source_lesson: dict, tr: dict, idx: ResourceIndex,
                 existing_surface: dict, existing_id: dict, errors: list):
    source_id = source_path.stem
    lid = target_lesson_id(source_id)
    tr_cards = parse_translation_card_map(tr)
    src_cards = source_lesson["cards"]

    if tr.get("sourceLessonId") != source_id:
        errors.append(f"{source_id}: translation sourceLessonId mismatch")
    if tr.get("lessonId") != lid:
        errors.append(f"{source_id}: translation lessonId mismatch")
    if len(tr_cards) != len(src_cards):
        errors.append(f"{source_id}: translation has {len(tr_cards)} cards, source has {len(src_cards)}")

    title = str(tr.get("title") or "").strip()
    objective = str(tr.get("objective") or "").strip()
    if not title or not objective:
        errors.append(f"{source_id}: missing title/objective")
    # Every lesson must self-identify Mandarin explanation, Cantonese and Jyutping.
    for token in ("普通话", "粤语", "粤拼"):
        if token not in objective:
            objective = objective.rstrip("。 ") + f"。本课用普通话讲解，用繁体中文和粤拼学习粤语。"
            break

    # Translation maps from source cards provide Mandarin gloss for target surfaces.
    target_gloss = {}
    missing_recordings = []
    for slide, sc in enumerate(src_cards, 1):
        tc = tr_cards.get(slide)
        if not tc:
            continue
        if tc.get("kind") != sc["kind"]:
            errors.append(f"{source_id} slide {slide}: kind {tc.get('kind')} != source {sc['kind']}")
            continue
        if sc["kind"] in ("recall", "build"):
            target_gloss.setdefault(sc["target"], str(tc.get("gloss", "")).strip())

    vocab = tr.get("vocab") or []
    if len(vocab) < 8:
        errors.append(f"{source_id}: vocab has {len(vocab)} items, need 8")
    vocab = vocab[:8]
    vocab_rows = []
    for v in vocab:
        surface = str(v.get("target", "")).strip()
        gloss = str(v.get("gloss", "")).strip()
        expl = str(v.get("explanation", "")).strip()
        if not surface or not gloss:
            errors.append(f"{source_id}: invalid vocab entry {v!r}")
            continue
        resolved = idx.resolve_word_audio(surface)
        if not resolved or not resolved[1]:
            errors.append(f"{source_id}: vocab {surface!r} has no verified independent shared word audio")
            continue
        w, audio = resolved
        existing_row = existing_surface.get(surface)
        if existing_row:
            if not existing_row.get("audio"):
                errors.append(f"{source_id}: vocab {surface!r} already exists without isolated audio in accepted selections")
            row = dict(existing_row)
            audio = row.get("audio") or audio
        else:
            wid = w.get("id") or ("w:" + surface)
            if wid in existing_id and existing_id[wid].get("surface") != surface:
                errors.append(f"{source_id}: vocab {surface!r} id conflict with {wid}")
            row = {
                "surface": surface,
                "id": wid,
                "jyutping": clean_jyutping(w.get("jyutping", "")),
                "gloss": gloss,
                "pos": POS_ZH.get(str(w.get("pos", "")).lower(), w.get("pos", "") or "词语"),
                "audio": audio,
            }
        vocab_rows.append((surface, gloss, expl, row))

    # Collect all surfaces needed for lexicon rows.
    lex_rows = {}
    lex_by_surface = {}

    def add_row(row, source_desc):
        s = row["surface"]
        if s in lex_by_surface:
            prev = lex_by_surface[s]
            for k in ("id", "jyutping", "gloss", "pos", "audio"):
                if prev.get(k) != row.get(k):
                    errors.append(f"{source_id}: conflicting row for {s!r} field {k}: {prev.get(k)!r} vs {row.get(k)!r}")
            return
        rid = row["id"]
        if rid in existing_id and existing_id[rid].get("surface") != s:
            errors.append(f"{source_id}: id {rid} already used for {existing_id[rid].get('surface')!r}, not {s!r}")
        lex_by_surface[s] = row
        lex_rows[s] = row

    for surface, gloss, expl, row in vocab_rows:
        add_row(row, "vocab")

    chip = tr.get("chipGlosses") or {}
    alignments = {}
    card_lines = []  # list of (fields, narration_segments)

    # Vocabulary-first opening orientation card.
    orientation_text = (
        "本课面向普通话母语者，用普通话讲解，用繁体中文和粤拼学习粤语。"
        "先学习本课新词：先听并跟读，再根据普通话意思回忆；然后学习本课的句子和练习。"
        "点击“播放”重听，“慢速”放慢，“重听粤语”只播放粤语示范。"
    )
    if len(orientation_text.encode("utf-8")) > 500:
        orientation_text = (
            "本课用普通话讲解，用繁体中文和粤拼学习粤语。先学习新词，先听并跟读，"
            "再根据普通话意思回忆，然后学习本课的句子和练习。"
        )
    card_lines.append((
        {"kind": "explain", "text": orientation_text},
        [
            {"lang": "zh", "text": "本课面向普通话母语者，用普通话讲解，用繁体中文和粤拼学习粤语。"},
            {"lang": "zh", "text": "先学习本课新词，再学习本课的句子和练习。请先听并跟读，再根据普通话意思回忆。"},
        ],
    ))

    forbidden_targets = {surface for surface, _, _, _ in vocab_rows}
    forbidden_targets.update(target_gloss.keys())

    for surface, gloss, expl, row in vocab_rows:
        intro_text = gloss + ("。" + expl if expl else "。")
        if len(intro_text.encode("utf-8")) > 500:
            intro_text = intro_text.encode("utf-8")[:480].decode("utf-8", "ignore") + "。"
        intro_zh = safe_zh(
            f"请听这个词的粤语读音。它的意思是{gloss}。请跟读一遍，注意声调。",
            forbidden_targets,
            "请听这个词的粤语读音。请跟读一遍，注意声调。",
        )
        if "这个粤语说法" in intro_zh:
            # The Mandarin gloss happened to repeat the Cantonese target
            # surface or a Cantonese-specific character; use a clean generic
            # narration line instead of the awkward placeholder.
            intro_zh = safe_zh(
                "请听这个词的粤语读音。请跟读一遍，注意它的声调和用法。",
                forbidden_targets,
                "请听这个词的粤语读音。请跟读一遍。",
            )
            if "这个粤语说法" in intro_zh:
                intro_zh = "请听这个词的粤语读音。请跟读一遍。"
        card_lines.append((
            {
                "kind": "introduce", "target": surface, "english": intro_text,
                "lex": row["id"], "audio": row["audio"],
            },
            [
                {"lang": "zh", "text": "请听这个词的粤语读音。"},
                {"lang": "yue", "text": surface},
                {"lang": "zh", "text": intro_zh},
            ],
        ))
        alignments[surface] = [surface]
        recall_prompt = f"普通话意思是“{gloss}”，请用粤语说出这个词。想好后，请点击显示答案。"
        if len(recall_prompt.encode("utf-8")) > 500:
            recall_prompt = "请根据普通话意思用粤语说出这个词。想好后，请点击显示答案。"
        card_lines.append((
            {
                "kind": "recall", "prompt": recall_prompt, "target": surface,
                "english": gloss, "audio": row["audio"],
            },
            [
                {"lang": "zh", "text": "请根据卡片上的普通话意思，用粤语说出这个词语。想好后，请点击显示答案。"},
            ],
        ))

    # Original source cards in order.
    for slide, sc in enumerate(src_cards, 1):
        tc = tr_cards.get(slide)
        if not tc:
            continue
        kind = sc["kind"]
        if kind == "explain":
            text = str(tc.get("text", "")).strip()
            if not text:
                errors.append(f"{source_id} slide {slide}: empty explain text")
            if len(text.encode("utf-8")) > 500:
                errors.append(f"{source_id} slide {slide}: explain text {len(text.encode('utf-8'))} bytes > 500")
            if ENGLISH_WORD_RE.search(text):
                errors.append(f"{source_id} slide {slide}: English prose in explain: {ENGLISH_WORD_RE.search(text).group(0)}")
            zh_segs = split_narration_segments(
                tc.get("narration"),
                "请听本页的普通话讲解和粤语示范，注意普通话和粤语的差别。",
            )
            zh_segs = [safe_zh(s, forbidden_targets, "请听本页的普通话讲解和粤语示范。") for s in zh_segs]
            yue_segs = yue_segments_from_source(sc, idx, "")
            segs = [{"lang": "zh", "text": s} for s in zh_segs[:2]]
            for y in yue_segs[: max(0, 8 - len(segs))]:
                segs.append({"lang": "yue", "text": y})
            card_lines.append(({"kind": "explain", "text": text}, segs))
        elif kind in ("recall", "build"):
            target = sc["target"]
            resolved_audio = idx.resolve_card_audio(target, sc.get("audio", ""))
            if not resolved_audio:
                missing_recordings.append({
                    "target": target,
                    "kind": kind,
                    "reason": "No existing shared Cantonese recording in the verified preview manifest; kept empty rather than substituting another recording.",
                })
            if kind == "recall":
                prompt = str(tc.get("prompt", "")).strip()
                gloss = str(tc.get("gloss", "")).strip()
                if not prompt or not gloss:
                    errors.append(f"{source_id} slide {slide}: recall missing prompt/gloss")
                if len(prompt.encode("utf-8")) > 500:
                    errors.append(f"{source_id} slide {slide}: recall prompt {len(prompt.encode('utf-8'))} bytes > 500")
                if ENGLISH_WORD_RE.search(prompt):
                    errors.append(f"{source_id} slide {slide}: English prose in prompt: {ENGLISH_WORD_RE.search(prompt).group(0)}")
                zh_segs = split_narration_segments(
                    tc.get("narration"),
                    "请根据卡片上的任务，用粤语说出答案。想好后，请点击显示答案。",
                )
                zh_segs = [safe_zh(s, forbidden_targets, "请根据卡片上的任务，用粤语说出答案。想好后，请点击显示答案。") for s in zh_segs]
                yue_segs = yue_segments_from_source(sc, idx, resolved_audio)
                segs = [{"lang": "zh", "text": s} for s in zh_segs[:2]]
                for y in yue_segs[: max(0, 8 - len(segs))]:
                    segs.append({"lang": "yue", "text": y})
                card_lines.append((
                    {"kind": "recall", "prompt": prompt, "target": target,
                     "english": gloss, "audio": resolved_audio},
                    segs,
                ))
            else:
                tokens = list(sc["tokens"])
                gloss = str(tc.get("gloss", "")).strip()
                if not gloss:
                    errors.append(f"{source_id} slide {slide}: build missing gloss")
                zh_segs = split_narration_segments(
                    tc.get("narration"),
                    "请按顺序点击词块，组装句子。完成后请点击显示句子，查看顺序并听粤语读音。",
                )
                zh_segs = [safe_zh(s, forbidden_targets, "请按顺序点击词块，组装句子。完成后请点击显示句子，查看顺序并听粤语读音。") for s in zh_segs]
                yue_segs = yue_segments_from_source(sc, idx, resolved_audio)
                segs = [{"lang": "zh", "text": s} for s in zh_segs[:1]]
                for y in yue_segs[: max(0, 8 - len(segs))]:
                    segs.append({"lang": "yue", "text": y})
                card_lines.append((
                    {"kind": "build", "tokens": tokens, "target": target,
                     "english": gloss, "audio": resolved_audio},
                    segs,
                ))
        elif kind in ("introduce", "listen"):
            target = sc["target"]
            resolved_audio = idx.resolve_card_audio(target, sc.get("audio", ""))
            if not resolved_audio:
                missing_recordings.append({
                    "target": target, "kind": kind,
                    "reason": "No existing shared Cantonese recording; kept empty.",
                })
            text = str(tc.get("gloss") or tc.get("text") or tc.get("prompt") or "").strip()
            if not text:
                errors.append(f"{source_id} slide {slide}: {kind} missing translated text")
            if len(text.encode("utf-8")) > 500:
                errors.append(f"{source_id} slide {slide}: {kind} text too long")
            zh_segs = split_narration_segments(tc.get("narration"), "请听这句粤语表达。")
            zh_segs = [safe_zh(s, forbidden_targets, "请听这句粤语表达。") for s in zh_segs]
            yue_segs = yue_segments_from_source(sc, idx, resolved_audio)
            segs = [{"lang": "zh", "text": s} for s in zh_segs[:2]]
            for y in yue_segs[: max(0, 8 - len(segs))]:
                segs.append({"lang": "yue", "text": y})
            if kind == "introduce":
                card_lines.append((
                    {"kind": "introduce", "target": target, "english": text,
                     "lex": sc.get("lex") or "", "audio": resolved_audio},
                    segs,
                ))
            else:
                card_lines.append((
                    {"kind": "listen", "target": target, "english": text, "audio": resolved_audio},
                    segs,
                ))
        else:
            errors.append(f"{source_id} slide {slide}: unsupported source card kind {kind}")

        if kind in ("recall", "build", "introduce", "listen"):
            target = sc["target"]
            toks = idx.lesson_tokens.get((source_id, target))
            if toks and "".join(toks) == target:
                alignments[target] = toks
            else:
                alignments[target] = [target]

    # Alignments for every target-bearing card (also source introduce/listen).
    # Ensure every alignment surface is in lexicon.
    def add_surface_row(surface: str, gloss_hint: str = "", audio_hint: str = ""):
        if surface in lex_by_surface:
            return lex_by_surface[surface]
        ex = existing_surface.get(surface)
        if ex:
            add_row(dict(ex), "existing")
            return lex_by_surface[surface]
        w = idx.words_by_surface.get(surface)
        if not w:
            errors.append(f"{source_id}: no shared lexicon entry for required surface {surface!r}")
            return None
        gloss = (gloss_hint or target_gloss.get(surface) or chip.get(surface)
                 or str(w.get("gloss", "")).strip() or surface)
        if audio_hint:
            audio = audio_hint
        elif surface in target_gloss or surface in alignments:
            # Prefer the existing sentence/target recording (not a narration
            # clip) so the course lexicon resolves the target audio
            # deterministically across all lessons.
            audio = idx.resolve_card_audio(surface, "")
        else:
            audio = w.get("audio") or ""
            if audio and audio in idx.entries_by_id:
                e = idx.entries_by_id[audio]
                if normalize_text(e.get("text")) != normalize_text(surface) or not str(e.get("voice", "")).startswith("zh-HK-"):
                    audio = idx.resolve_card_audio(surface, audio)
            else:
                audio = ""
        wid = w.get("id") or ("w:" + surface)
        row = {
            "surface": surface,
            "id": wid,
            "jyutping": clean_jyutping(w.get("jyutping", "")),
            "gloss": gloss,
            "pos": POS_ZH.get(str(w.get("pos", "")).lower(), w.get("pos", "") or "词语"),
            "audio": audio,
        }
        add_row(row, "surface")
        return lex_by_surface[surface]

    for surface, _, _, row in vocab_rows:
        add_surface_row(surface, row.get("gloss", ""), row.get("audio", ""))
    for target in list(alignments.keys()):
        add_surface_row(target, target_gloss.get(target, ""))
    for sc in src_cards:
        if sc["kind"] == "build":
            for tok in sc["tokens"]:
                add_surface_row(tok, chip.get(tok, ""))

    # Validate build token / target coverage in alignments dict keys.
    for sc in src_cards:
        if sc["kind"] in ("recall", "build", "introduce", "listen"):
            target = sc["target"]
            toks = alignments.get(target, [target])
            if "".join(toks) != target:
                errors.append(f"{source_id}: alignment tokens do not join target {target!r}")

    # Validate runtime string limits on metadata and card fields (builder checks cards).
    def check_bytes(label, value):
        b = len(str(value).encode("utf-8"))
        if b > 500:
            errors.append(f"{source_id}: {label} is {b} UTF-8 bytes > 500")

    check_bytes("title", title)
    check_bytes("objective", objective)
    for fields, _ in card_lines:
        for k in ("text", "prompt", "english", "target"):
            if fields.get(k):
                check_bytes(f"{fields.get('kind')}.{k}", fields[k])
        for tok in fields.get("tokens", []) or []:
            check_bytes("build token", tok)

    # Build .glon source.
    out_lines = [f"lesson-title: {q(title)}", f"lesson-objective: {q(objective)}", "cards: reduce ["]
    for fields, segs in card_lines:
        kind = fields["kind"]
        if kind == "explain":
            out_lines.append(f"  explain {q(fields['text'])}")
        elif kind == "introduce":
            out_lines.append(
                f"  introduce {q(fields['target'])} {q(fields['english'])} "
                f"{q(fields['lex'])} {q(fields['audio'])}"
            )
        elif kind == "listen":
            out_lines.append(
                f"  listen {q(fields['target'])} {q(fields['english'])} {q(fields['audio'])}"
            )
        elif kind == "recall":
            out_lines.append(
                f"  recall {q(fields['prompt'])} {q(fields['target'])} "
                f"{q(fields['english'])} {q(fields['audio'])}"
            )
        elif kind == "build":
            toks = " ".join(q(t) for t in fields["tokens"])
            out_lines.append(
                f"  build [{toks}] {q(fields['target'])} {q(fields['english'])} {q(fields['audio'])}"
            )
        else:
            raise ValueError(kind)
        narr = " ".join(q(f"{s['lang']}:{s['text']}") for s in segs)
        out_lines.append(f"  narrate [ {narr} ]")
    out_lines.append("]")
    source_text = "\n".join(out_lines) + "\n"

    # Selection record.
    row_list = sorted(lex_rows.values(), key=lambda r: r["id"])
    selection = {
        "schema": "glon-mandarin-edition-selection",
        "version": 1,
        "courseId": COURSE_ID,
        "courseTitle": COURSE_TITLE,
        "lessonId": lid,
        "bundle": lid,
        "lessonTitle": title,
        "objective": objective,
        "targetExpressions": [s for s, _, _, _ in vocab_rows],
        "substitutionVariants": [t for t in target_gloss.keys() if t not in {s for s, _, _, _ in vocab_rows}],
        "goals": tr.get("goals") or {"conversational": [], "grammar": []},
        "audioRelink": [],
        "missingRecordings": missing_recordings,
        "glossOnly": [],
        "teacherReview": {
            "required": True,
            "notes": [
                "Native-speaker review of all Mandarin explanations, Mandarin-Cantonese comparisons, Jyutping readings and recordings remains outstanding.",
                "All shared Cantonese prototype recordings referenced by this lesson retain approved=false in the shared preview manifest; no new Cantonese recordings were generated or silently substituted.",
            ],
        },
        "lexicon": row_list,
        "alignments": alignments,
        "charGlosses": {},
    }
    return {
        "lessonId": lid,
        "bundle": lid,
        "sourceId": source_id,
        "title": title,
        "label": f"中级第 {tr.get('order', 0)} 课" if tr.get("order") else "",
        "objective": objective,
        "sourceText": source_text,
        "selection": selection,
        "cards": len(card_lines),
        "targetExpressions": len(selection["targetExpressions"]),
        "lexiconRows": len(row_list),
        "alignments": len(alignments),
        "declaredMissing": len(missing_recordings),
        "vocabTargets": [s for s, _, _, _ in vocab_rows],
        "textBytes": len(source_text.encode("utf-8")),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()

    base = load_base_builder()
    baseline_lex = load_json(BASELINE / "lexicon.json")
    baseline_manifest = load_json(BASELINE / "audio/manifest.json")
    idx = ResourceIndex(baseline_lex, baseline_manifest)
    existing_surface, existing_id = existing_selection_rows()

    files = source_lesson_list()
    errors = []
    built = []
    # Translation order metadata: lesson 1 prototype preserved; others 2..44.
    for order, src_path in enumerate(files, 1):
        source_id = src_path.stem
        if source_id == "fsi-original-25-day-01":
            continue
        tr_path = TRANSLATIONS_DIR / f"{source_id}.json"
        if not tr_path.is_file():
            errors.append(f"{source_id}: missing translation file {tr_path}")
            continue
        tr = load_json(tr_path)
        tr.setdefault("order", order)
        source_lesson = base.parse_lesson(src_path)
        result = build_lesson(src_path, source_lesson, tr, idx, existing_surface, existing_id, errors)
        result["order"] = order
        result["sourcePath"] = str(src_path)
        built.append(result)

    print(f"source lessons: {len(files)}; translations built: {len(built)}; errors: {len(errors)}")
    for e in errors[:200]:
        print("ERROR:", e)
    if errors:
        return 1
    if not args.write or args.check_only:
        print("CHECK_OK")
        for b in built:
            print(f"{b['order']:2d} {b['lessonId']} cards={b['cards']} targets={b['targetExpressions']} lex={b['lexiconRows']} align={b['alignments']} missing={b['declaredMissing']}")
        return 0

    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    SELECTIONS_DIR.mkdir(parents=True, exist_ok=True)

    # Harmonize shared lexicon rows across all generated selections: a surface
    # may occur in multiple lessons (vocabulary, build tokens, sentence
    # targets), and the course builder requires one consistent gloss/id/
    # pronunciation/audio row for each surface.
    canonical_by_surface = {}
    surface_by_id = {}
    for b in sorted(built, key=lambda x: x["order"]):
        for row in b["selection"]["lexicon"]:
            sfc, rid = row["surface"], row["id"]
            if sfc in canonical_by_surface:
                canon = canonical_by_surface[sfc]
                # Identity, reading and audio must agree; glosses may be worded
                # slightly differently by lesson translators, so keep the first
                # lesson's Mandarin gloss consistently for the whole course.
                for k in ("id", "jyutping", "pos", "audio"):
                    if canon.get(k) != row.get(k):
                        errors.append(
                            f"{b['lessonId']}: shared lexicon surface {sfc!r} differs on {k}: "
                            f"{canon.get(k)!r} vs {row.get(k)!r}"
                        )
            else:
                canonical_by_surface[sfc] = row
            prev_sfc = surface_by_id.get(rid)
            if prev_sfc is not None and prev_sfc != sfc:
                errors.append(f"{b['lessonId']}: lexicon id {rid} maps to both {prev_sfc!r} and {sfc!r}")
            surface_by_id[rid] = sfc
    if errors:
        print(f"source lessons: {len(files)}; translations built: {len(built)}; errors: {len(errors)}")
        for e in errors[:200]:
            print("ERROR:", e)
        return 1
    for b in built:
        newlex = []
        seen = set()
        for row in b["selection"]["lexicon"]:
            sfc = row["surface"]
            if sfc in seen:
                continue
            seen.add(sfc)
            newlex.append(dict(canonical_by_surface[sfc]))
        b["selection"]["lexicon"] = sorted(newlex, key=lambda r: r["id"])

    # Preserve prototype lesson 1 files and entry; add new lessons.
    proto = base.parse_lesson(LESSONS_DIR / "mandarin-intermediate-25-day-01.glon")
    proto_sel = load_json(INTERMEDIATE / "selection.json")
    lesson_entries = []
    proto_entry = {
        "id": "mandarin-intermediate-25-day-01",
        "bundle": "mandarin-intermediate-25-day-01",
        "lesson": "lessons/mandarin-intermediate-25-day-01.glon",
        "selection": "selection.json",
        "title": proto["title"],
        "label": "中级第 1 课",
    }
    lesson_entries.append(proto_entry)
    for b in sorted(built, key=lambda x: x["order"]):
        lesson_path = LESSONS_DIR / (b["lessonId"] + ".glon")
        sel_path = SELECTIONS_DIR / (b["lessonId"] + ".json")
        lesson_path.write_text(b["sourceText"], encoding="utf-8")
        write_json(sel_path, b["selection"])
        lesson_entries.append({
            "id": b["lessonId"],
            "bundle": b["bundle"],
            "lesson": f"lessons/{b['lessonId']}.glon",
            "selection": f"selections/{b['lessonId']}.json",
            "title": b["title"],
            "label": f"中级第 {b['order']} 课",
        })

    # Intermediate-only course manifest (used for narration generation and validation).
    intermediate_course = {
        "schema": "glon-mandarin-course",
        "version": 1,
        "experiment": EXPERIMENT,
        "build": BUILD,
        "narrationRevision": NARRATION_REVISION,
        "courseId": COURSE_ID,
        "courseTitle": COURSE_TITLE,
        "unitTitle": "中级粤语（FSI 第25–30课）",
        "lessons": lesson_entries,
    }
    write_json(INTERMEDIATE / "course.json", intermediate_course)

    # Combined preview manifest: four accepted beginner lessons + complete intermediate course.
    old_combined = load_json(MANDARIN / "course-intermediate-preview.json")
    beginner_entries = [e for e in old_combined["lessons"] if e["id"].startswith("mandarin-0") and e["id"] != "mandarin-intermediate-25-day-01"]
    if len(beginner_entries) != 4:
        raise SystemExit("expected four accepted beginner lesson entries in old combined manifest")
    combined_lessons = list(beginner_entries)
    # Convert intermediate entries to paths relative to mandarin/.
    combined_lessons.append({
        "id": proto_entry["id"], "bundle": proto_entry["bundle"],
        "lesson": "intermediate/" + proto_entry["lesson"],
        "selection": "intermediate/" + proto_entry["selection"],
        "narrationRoot": "intermediate",
        "title": proto_entry["title"], "label": proto_entry["label"],
    })
    for b in sorted(built, key=lambda x: x["order"]):
        combined_lessons.append({
            "id": b["lessonId"], "bundle": b["bundle"],
            "lesson": f"intermediate/lessons/{b['lessonId']}.glon",
            "selection": f"intermediate/selections/{b['lessonId']}.json",
            "narrationRoot": "intermediate",
            "title": b["title"], "label": f"中级第 {b['order']} 课",
        })

    units = [{
        "id": "unit-1",
        "mainUnitId": "main-1",
        "number": 1,
        "title": "基础粤语会话（四课）",
        "status": "preview",
        "lessonIds": [e["id"] for e in beginner_entries],
    }]
    for chapter in range(25, 31):
        ids = [e["id"] for e in combined_lessons
               if re.match(rf"^mandarin-intermediate-{chapter}-day-\d+$", e["id"])]
        if not ids:
            continue
        units.append({
            "id": f"unit-fsi-original-{chapter}",
            "mainUnitId": "main-2",
            "number": chapter - 24,
            "title": UNIT_TITLES[chapter],
            "status": "preview",
            "lessonIds": ids,
        })
    combined = {
        "schema": "glon-mandarin-course",
        "version": 1,
        "experiment": EXPERIMENT,
        "build": BUILD,
        "courseId": COURSE_ID,
        "courseTitle": COURSE_TITLE,
        "unitTitle": "基础粤语会话",
        "defaultMainUnitId": "main-1",
        "defaultUnitId": "unit-1",
        "mainUnits": [
            {"id": "main-1", "number": 1, "title": "初级粤语（普通话讲解）", "status": "preview"},
            {"id": "main-2", "number": 2, "title": "中级粤语（FSI 第25–30课）", "status": "preview"},
        ],
        "units": units,
        "lessons": combined_lessons,
    }
    write_json(MANDARIN / "course-intermediate-preview.json", combined)
    print(f"WROTE {len(lesson_entries)} intermediate lessons, {len(combined_lessons)} combined lessons")
    print("BUILD_MANDARIN_INTERMEDIATE_EXPANSION_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
