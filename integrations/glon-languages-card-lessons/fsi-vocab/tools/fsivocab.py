#!/usr/bin/env python3
"""Vocabulary-first FSI Cantonese lessons (GL-LANG-CANTONESE-FSI-VOCAB).

Each chapter plan (plans/fsiNN.py) is data: a word table and the sessions,
written with the Session methods below. This module turns the plans into a
web overlay for the existing ordered-card player:

  overlay/bundles/<lesson>.glon        lesson bundles (existing card types only)
  overlay/lexicon-overlay.json         new word and sentence entries + token alignment
  overlay/curriculum-overlay.json      one unit per chapter (or sessions appended to an existing unit)
  overlay/narration-text.json          every English narration segment (for Kokoro)
  recording-queue/queue.json, .md      deduplicated tutor recording queue

Teaching rules enforced here (docs/design/GL-LANGUAGES-VOCABULARY-01A.md and
release policy §12.1):
  - every word of a sentence is introduced (introduce + recall) before the
    sentence, or was taught earlier (foundation lessons or an earlier session);
  - grammatical particles are introduced like words;
  - Cantonese audio is never synthesised: a card uses an existing recording
    whose text is the card's own expression (teacher-approved first), and
    anything without one goes into the tutor recording queue;
  - listening cards are only made where a recording exists;
  - English narration never contains the Cantonese answer, and recall,
    build and listening narration never says or plays the answer;
  - the card block stays under the Glon reader's 511-cell block cap.

  fsivocab.py --base BASE_WEB --out OVERLAY [--queue DIR] [--check]
BASE_WEB needs lexicon.json, audio/manifest.json, student/curriculum.json and
bundles/ (the vocabulary-01 preview tree, or a copy of those files).
"""
from __future__ import annotations

import os
import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
PLANS = HERE / "plans"
CELL_CAP = 500           # the reader rejects a block over 511 cells (string 2, word 1, block 1)
HAN = re.compile(r"[\u3400-\u9fff]")
PUNCT_TOK = re.compile(r"^[，。！？、；：…—「」,.!?;:]+$")
NORM = re.compile(r"[\s,.;:!?，。！？；：、—–()\[\]「」『』…“”‘’\"']")
JP_PUNCT = {"，": ",", "。": ".", "！": "!", "？": "?", "、": ",", "；": ";", "：": ":", "…": "…", "—": "—"}
JYUT_SYL = re.compile(r"^[a-z]+[1-6]$")


def q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def norm(s: str) -> str:
    return NORM.sub("", s or "")


def bundle_hash(text: str) -> str:
    """student/app.js bundleHash: FNV-1a over UTF-16 code units."""
    h = 2166136261
    units = text.encode("utf-16-le")
    for i in range(0, len(units), 2):
        h ^= units[i] | (units[i + 1] << 8)
        h = (h * 16777619) & 0xFFFFFFFF
    return "%08x" % h


def narration_id(text: str) -> str:
    """Kokoro English narration id; distinct from the Azure 'nar-en-' ids."""
    return "nar-enk-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


class Base:
    """The existing course data the plans build on."""

    def __init__(self, web: Path):
        self.web = web
        self.lex = json.loads((web / "lexicon.json").read_text(encoding="utf-8"))
        self.man = {e["resourceId"]: e for e in
                    json.loads((web / "audio" / "manifest.json").read_text(encoding="utf-8"))["entries"]
                    if e.get("resourceId")}
        self.words = {w["id"]: w for w in self.lex["words"]}
        self.by_chars: dict[str, list] = {}
        for w in self.lex["words"]:
            self.by_chars.setdefault(w["traditional"], []).append(w)
        # Cantonese recordings by normalised text: teacher-approved first, then sentence
        # recordings, then anything else in Cantonese. English narration is never used.
        rank = lambda e: (0 if e.get("source") == "teacher" and e.get("approved") else
                          1 if e.get("kind") in ("sentence", "word") else 2)
        self.rec: dict[str, list] = {}
        for e in sorted(self.man.values(), key=rank):
            if (e.get("lang") == "en" or e.get("kind") == "narration" or not e.get("url")
                    or not HAN.search(e.get("text") or "")):
                continue
            self.rec.setdefault(norm(e["text"]), []).append(e)


class Word:
    def __init__(self, lex_id, chars, jyut, gloss, pos, audio, new, note=""):
        self.lex_id, self.chars, self.jyut, self.gloss, self.pos = lex_id, chars, jyut, gloss, pos
        self.audio, self.new, self.note = audio, new, note


class Course:
    """State carried across chapters: the lexicon overlay, what has been taught, the queue."""

    def __init__(self, base: Base, known: dict):
        self.base = base
        self.known = dict(known)            # chars|jyut -> lesson where it was taught
        self.extend: list = []              # sessions appended to units the course already has
        self.new_words: dict[str, dict] = {}
        self.alignment: dict[str, dict] = {}
        self.queue: dict[str, dict] = {}
        self.narr: dict[str, str] = {}
        self.units: list = []
        self.bundles: dict[str, str] = {}
        self.report: list = []
        self.flags: list = []
        self.table: dict[str, tuple] = {}   # the current chapter's word table

    # ---- words -------------------------------------------------------------------
    def word(self, spec: str) -> Word:
        """'chars', 'chars|jyutping' or 'chars=lexId'. The chapter table decides reading
        and gloss; an existing lexicon entry with the same reading is reused."""
        if "=" in spec:
            chars, _, lex_id = spec.partition("=")
            w = self.base.words.get(lex_id) or self.new_words.get(lex_id)
            if not w or w["traditional"] != chars:
                raise SystemExit(f"word {spec!r}: no lexicon entry {lex_id} for {chars}")
            row = self.table.get(spec)
            audio = w.get("audio") if self._audio_ok(w.get("audio")) else ""
            return Word(lex_id, chars, w["jyutping"], row[1] if row else w["gloss"], w.get("pos", ""),
                        audio, lex_id in self.new_words, row[3] if row and len(row) > 3 else "")
        chars, _, want = spec.partition("|")
        row = self.table.get(spec) or self.table.get(chars)
        if want and row and row[0] != want:
            row = None          # the table's row is for another reading of these characters
        jyut = want or (row[0] if row else "")
        cands = self.base.by_chars.get(chars, []) + [w for w in self.new_words.values() if w["traditional"] == chars]
        if jyut:
            match = [w for w in cands if w["jyutping"] == jyut]
        else:
            match = cands if len({w["jyutping"] for w in cands}) == 1 else []
        if not match and not row:
            raise SystemExit(f"word {spec!r}: not in the chapter table and no single lexicon reading "
                             f"({[w['id'] + ' ' + w['jyutping'] for w in cands]})")
        if match:
            w = sorted(match, key=lambda w: (not self._audio_ok(w.get("audio")), w["id"]))[0]
            audio = w.get("audio") if self._audio_ok(w.get("audio")) else self._find_word_audio(chars, w["jyutping"])
            gloss = row[1] if row else w["gloss"]
            pos = row[2] if row and len(row) > 2 else w.get("pos", "")
            if row and row[0] != w["jyutping"]:
                self.flags.append(f"{chars}: table reading {row[0]} differs from lexicon {w['jyutping']}")
            if not audio and w["id"] in self.new_words:
                audio = self.new_words[w["id"]].get("audio", "")
            return Word(w["id"], chars, w["jyutping"], gloss, pos, audio or "", w["id"] in self.new_words,
                        row[3] if row and len(row) > 3 else "")
        # a new lexicon entry
        jyut, gloss = row[0], row[1]
        pos = row[2] if len(row) > 2 else "word"
        self._check_jyut(chars, jyut)
        lex_id = "w:" + chars
        if lex_id in self.base.words or (lex_id in self.new_words and self.new_words[lex_id]["jyutping"] != jyut):
            lex_id = "w:" + chars + ":" + jyut.replace(" ", "-")
        audio = self._find_word_audio(chars, jyut)
        if lex_id not in self.new_words:
            self.new_words[lex_id] = self._entry(lex_id, chars, jyut, gloss, pos, audio,
                                                 row[3] if len(row) > 3 else "")
        return Word(lex_id, chars, jyut, gloss, pos, audio, True, row[3] if len(row) > 3 else "")

    def _audio_ok(self, rid, chars: str = "") -> bool:
        """A usable card clip: in the manifest and not narration. A lexicon entry's own
        clip is kept even when its text is a homophone (the shared lexicon gives 酒 the
        zau2 clip recorded as 走): the player plays the entry's clip, so the card must
        agree with it. Those cases are listed for the tutor."""
        e = self.base.man.get(rid) if rid else None
        if not e or e.get("kind") == "narration" or e.get("lang") == "en":
            return False
        return not chars or norm(e.get("text") or "") == norm(chars)

    def _homograph(self, chars: str, jyut: str) -> bool:
        readings = {w["jyutping"] for w in self.base.by_chars.get(chars, [])}
        readings |= {r[0] for k, r in self.table.items() if k.partition("|")[0] == chars}
        readings.add(jyut)
        return len(readings) > 1

    def _find_word_audio(self, chars: str, jyut: str) -> str:
        """An existing Cantonese recording of exactly these characters. Not for
        homographs: the recording might be the other reading."""
        if self._homograph(chars, jyut):
            return ""
        for e in self.base.rec.get(norm(chars), []):
            return e["resourceId"]
        return ""

    def _check_jyut(self, chars: str, jyut: str):
        han = HAN.findall(chars)
        syl = jyut.replace(",", " ").split()
        if len(han) != len(syl) or not all(JYUT_SYL.match(s) for s in syl):
            raise SystemExit(f"{chars}: Jyutping {jyut!r} does not give one valid syllable per character")

    def _entry(self, lex_id, chars, jyut, gloss, pos, audio, note=""):
        syl = [s for s in re.split(r"[\s,.!?;:…—]+", jyut) if s]
        han = HAN.findall(chars)
        chars_list = [{"char": c, "simplified": c, "jyutping": s, "gloss": ""} for c, s in zip(han, syl)]
        return {"id": lex_id, "traditional": chars, "simplified": chars, "jyutping": jyut, "gloss": gloss,
                "pos": pos, "audio": audio, "note": note, "characters": chars_list, "used": True,
                "audioMissing": not audio, "contentStatus": "provisional",
                "source": "GL-LANG-CANTONESE-FSI-VOCAB (FSI Cantonese Basic Course)"}

    # ---- sentences ---------------------------------------------------------------
    def sentence(self, spec: str):
        """'隨便 坐 啦 。' -> (target, jyutping, [(surface, Word|None)])."""
        toks = spec.split()
        parts, jp = [], []
        for t in toks:
            if PUNCT_TOK.match(t):
                parts.append((t, None))
                if jp:
                    jp[-1] += "".join(JP_PUNCT.get(c, c) for c in t)
            else:
                w = self.word(t)
                parts.append((w.chars, w))
                jp.append(w.jyut)
        target = "".join(s for s, _ in parts)
        jyut = " ".join(jp).replace(" ,", ",")
        return target, jyut, parts

    def sentence_audio(self, target: str) -> str:
        for e in self.base.rec.get(norm(target), []):
            return e["resourceId"]
        w = self.base.by_chars.get(target)
        if w and self._audio_ok(w[0].get("audio")):
            return w[0]["audio"]
        return ""

    def sentence_entry(self, target, jyut, english, audio, lesson):
        """A lexicon entry for a sentence target (reused if the lexicon has one)."""
        for w in self.base.by_chars.get(target, []):
            return w["id"], (w.get("audio") if self._audio_ok(w.get("audio")) else audio)
        lex_id = "w:" + target
        if lex_id not in self.new_words:
            e = self._entry(lex_id, target, jyut, english, "sentence", audio)
            e["note"] = f"FSI vocabulary-first conversion ({lesson})"
            self.new_words[lex_id] = e
        return lex_id, self.new_words[lex_id]["audio"]

    def enqueue(self, text, jyut, english, kind, lesson, slide, why):
        k = norm(text) + "|" + jyut
        if k not in self.queue:
            self.queue[k] = {"text": text, "jyutping": jyut, "english": english, "kind": kind,
                             "firstLesson": lesson, "firstSlide": slide, "uses": 0, "reason": why}
        self.queue[k]["uses"] += 1


N_RECALL = "Say the Cantonese for this meaning. Then reveal the answer to check."
N_REVIEW = "From an earlier lesson. Say the Cantonese for this meaning, then reveal the answer."
N_BUILD = "Tap the words in order to build the sentence, then say it aloud."
N_LISTEN_A = "Listen, and work out what it means."
N_LISTEN_B = "Listen again if you need to. Then reveal the text."


class Session:
    def __init__(self, course: Course, chapter: int, day: int, title: str, objective: str,
                 conversational: list, grammar: list):
        self.c, self.chapter, self.day = course, chapter, day
        self.id = f"fsi-original-{chapter:02d}-day-{day:02d}"
        self.title, self.objective = title, objective
        self.goals = {"conversational": conversational, "grammar": grammar}
        self.lines = [f"lesson-title: {q(title)}", f"lesson-objective: {q(objective)}", "cards: reduce ["]
        self.cells = 0
        self.slide = 0
        self.taught: set = set()
        self.phrases: dict = {}
        self.stats = {"cards": 0, "audio": 0, "noaudio": 0, "listen_dropped": 0}

    # ---- low level ---------------------------------------------------------------
    def _card(self, kind: str, *args):
        if kind == "recall" and set(HAN.findall(args[0])) & set(HAN.findall(args[1])):
            raise SystemExit(f"{self.id}: recall prompt {args[0]!r} gives away the answer {args[1]!r}")
        parts = []
        for a in args:
            if isinstance(a, list):
                parts.append("[ " + " ".join(q(x) for x in a) + " ]")
                self.cells += 1
            else:
                parts.append(q(a))
                self.cells += 2
        self.cells += 1
        self.lines.append(f"  {kind} " + " ".join(parts))
        self.slide += 1
        self.stats["cards"] += 1
        return self.slide

    def _narrate(self, *segs):
        segs = [s for s in segs if s]
        if not segs:
            return
        for s in segs:
            lang, _, text = s.partition(":")
            if lang == "en":
                if HAN.search(text):
                    raise SystemExit(f"{self.id} slide {self.slide}: Han characters in English narration: {text}")
                self.c.narr.setdefault(text, self.id)
        self.lines.append("  narrate [ " + " ".join(q(s) for s in segs) + " ]")
        self.cells += 2

    def _align(self, slide, parts, target):
        toks = []
        for surface, w in parts:
            toks.append({"surface": surface, "lexId": w.lex_id if w else "", "role": "word" if w else "punctuation",
                         "segment": 1})
        self.phrases[str(slide)] = {"phrase": slide, "target": target, "tokens": toks,
                                    "components": [{"role": "phrase", "tokens": list(range(len(toks)))}]}

    def _known(self, w: Word) -> bool:
        key = w.chars + "|" + w.jyut
        return key in self.c.known or w.chars in self.c.known or key in self.taught

    def _need(self, parts, what):
        missing = [w.chars for _, w in parts if w and not self._known(w)]
        if missing:
            raise SystemExit(f"{self.id} slide {self.slide + 1} ({what}): not yet taught: {missing}")

    def _audio_stat(self, audio, text, jyut, english, kind, why):
        if audio:
            self.stats["audio"] += 1
        else:
            self.stats["noaudio"] += 1
            self.c.enqueue(text, jyut, english, kind, self.id, self.slide, why)

    # ---- cards -------------------------------------------------------------------
    def explain(self, text: str, *say: str):
        self._card("explain", text)
        self._narrate(*("en:" + s for s in say))

    def word(self, spec: str, spoken: str, prompt: str | None = None, english: str | None = None,
             new_meaning: bool = False):
        """introduce + recall for a new word or particle.

        A word the learner already knows is reviewed, not introduced again; new_meaning=True
        marks the one exception, a known word taught with a further meaning."""
        w = self.c.word(spec)
        key = w.chars + "|" + w.jyut
        earlier = self.c.known.get(key) if key not in self.taught else None
        if earlier and not new_meaning and os.environ.get("FSI_LIST_REINTRODUCED"):
            print(f"REINTRO {self.id} {spec!r} earlier={earlier} gloss={english or w.gloss!r}")
        elif earlier and not new_meaning:
            raise SystemExit(f"{self.id}: {w.chars} ({w.jyut}) was taught in {earlier}: review it, "
                             f"or pass new_meaning=True for a further meaning")
        if new_meaning and not earlier:
            raise SystemExit(f"{self.id}: {w.chars} ({w.jyut}) is new here, so new_meaning does not apply")
        en = english or w.gloss
        s = self._card("introduce", w.chars, en, w.lex_id, w.audio or w.lex_id)
        self._align(s, [(w.chars, w)], w.chars)
        self._narrate("en:Here is a new meaning." if new_meaning else "en:New word.", ("yue:" + w.chars) if w.audio else "",
                      "en:" + spoken + " Say it aloud.")
        self._audio_stat(w.audio, w.chars, w.jyut, en, "word", "new word in this lesson")
        s = self._card("recall", prompt or en, w.chars, en, w.audio or w.lex_id)
        self._align(s, [(w.chars, w)], w.chars)
        self._narrate("en:" + N_RECALL)
        self.taught.add(w.chars + "|" + w.jyut)
        self.c.known.setdefault(w.chars + "|" + w.jyut, self.id)
        return w

    def review(self, spec: str, prompt: str | None = None, english: str | None = None):
        """recall only, for a word taught in an earlier lesson."""
        w = self.c.word(spec)
        if not self._known(w):
            raise SystemExit(f"{self.id}: review of {w.chars}, which has not been taught")
        en = english or w.gloss
        s = self._card("recall", prompt or en, w.chars, en, w.audio or w.lex_id)
        self._align(s, [(w.chars, w)], w.chars)
        self._narrate("en:" + N_REVIEW)
        self._audio_stat(w.audio, w.chars, w.jyut, en, "word", "earlier word, reviewed")
        return w

    def character(self, spec: str):
        w = self.c.word(spec)
        if not self._known(w):
            raise SystemExit(f"{self.id}: character card for {w.chars}, which has not been taught")
        s = self._card("character", w.chars, w.lex_id)
        self._align(s, [(w.chars, w)], w.chars)
        self._narrate("en:Look at how this word is written. Tap a character to see its strokes, then try writing it.")

    def build(self, spec: str, english: str, say: str | None = None):
        target, jyut, parts = self.c.sentence(spec)
        self._need(parts, "build")
        tiles = [s for s, w in parts if w]
        audio = self.c.sentence_audio(target)
        lex_id, audio = self.c.sentence_entry(target, jyut, english, audio, self.id)
        s = self._card("build", tiles, target, english, audio or lex_id)
        self._align(s, parts, target)
        self._narrate("en:" + (say or "Build the sentence: " + (english if english[-1:] in ".?!" else english + ".")), "en:" + N_BUILD)
        self._audio_stat(audio, target, jyut, english, "sentence", "sentence built in this lesson")
        self.taught.add(target + "|" + jyut)
        return target

    def say(self, prompt: str, spec: str, english: str, narration: str | None = None):
        """spoken recall of a sentence; the prompt gives the situation or the English."""
        target, jyut, parts = self.c.sentence(spec)
        self._need(parts, "recall")
        audio = self.c.sentence_audio(target)
        lex_id, audio = self.c.sentence_entry(target, jyut, english, audio, self.id)
        s = self._card("recall", prompt, target, english, audio or lex_id)
        self._align(s, parts, target)
        self._narrate("en:" + (narration or prompt), "en:Say it in Cantonese. Then reveal the answer to check.")
        self._audio_stat(audio, target, jyut, english, "sentence", "spoken recall in this lesson")
        self.taught.add(target + "|" + jyut)
        return target

    def listen(self, spec: str, english: str):
        """listening comprehension; only where a recording of the sentence exists."""
        target, jyut, parts = self.c.sentence(spec)
        self._need(parts, "listen")
        audio = self.c.sentence_audio(target)
        lex_id, audio = self.c.sentence_entry(target, jyut, english, audio, self.id)
        if not audio:
            self.stats["listen_dropped"] += 1
            self.c.enqueue(target, jyut, english, "sentence", self.id, self.slide, "listening card waiting for a recording")
            return None
        s = self._card("listen", target, english, audio)
        self._align(s, parts, target)
        self._narrate("en:" + N_LISTEN_A, "yue:" + target, "en:" + N_LISTEN_B)
        self.stats["audio"] += 1
        return target

    # ---- output ------------------------------------------------------------------
    def text(self) -> str:
        if self.cells > CELL_CAP:
            raise SystemExit(f"{self.id}: card block has {self.cells} cells, over {CELL_CAP}")
        return "\n".join(self.lines + ["]", ""])


def load_plan(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default=str(HERE / "overlay"))
    ap.add_argument("--queue", default=str(HERE / "recording-queue"))
    ap.add_argument("--only", help="comma-separated chapter numbers")
    ap.add_argument("--check", action="store_true", help="fail if any committed output would change")
    a = ap.parse_args()
    base = Base(Path(a.base))
    known_spec = load_plan(PLANS / "foundation_known.py")
    course = Course(base, known_spec.known(base))
    plans = sorted(PLANS.glob("fsi[0-9][0-9].py"))
    if a.only:
        want = {int(x) for x in a.only.split(",")}
        plans = [p for p in plans if int(p.stem[3:]) in want]
    questions = []          # (chapter, characters, Jyutping, English, note) for the tutor
    earlier = {}            # word-table rows of earlier chapters: a reading chosen once stays chosen
    for p in plans:
        mod = load_plan(p)
        if mod.CHAPTER >= 16:   # FSI 16 Session 1 is in the course from here on
            for k, v in known_spec.known(base, upto=mod.CHAPTER).items():
                course.known.setdefault(k, v)
        course.table = {**earlier, **mod.WORDS}
        earlier.update(mod.WORDS)
        for k, row in mod.WORDS.items():
            if len(row) > 3 and row[3]:
                questions.append((mod.CHAPTER, k.partition("|")[0].partition("=")[0], row[0], row[1], row[3]))
        sessions = mod.sessions(course, Session)
        lessons = []
        for s in sessions:
            course.bundles[s.id] = s.text()
            course.alignment[s.id] = {"title": s.title, "phrases": s.phrases}
            lessons.append({"id": s.id, "title": s.title, "bundle": s.id, "label": f"Session {s.day}",
                            "sourceSession": s.day, "goals": s.goals, "contentStatus": "provisional"})
            course.report.append({"lesson": s.id, "title": s.title, "cells": s.cells, **s.stats})
        if getattr(mod, "EXTENDS", None):
            # the chapter's unit already exists in the course: append these sessions to it
            course.extend.append({"unitId": mod.EXTENDS, "lessons": lessons})
            continue
        u = dict(mod.UNIT)
        u.update({"id": f"unit-fsi-original-{mod.CHAPTER:02d}", "status": "preview", "lessons": lessons,
                  "contentStatus": "provisional: pending tutor review of characters, Jyutping and audio"})
        course.units.append(u)
    out = Path(a.out)
    files = {f"bundles/{k}.glon": v for k, v in course.bundles.items()}
    files["lexicon-overlay.json"] = json.dumps({"schema": "glon-lexicon-overlay", "version": 1,
                                                "words": sorted(course.new_words.values(), key=lambda w: w["id"]),
                                                "lessons": course.alignment}, ensure_ascii=False, indent=1) + "\n"
    files["curriculum-overlay.json"] = json.dumps({"schema": "glon-curriculum-overlay", "version": 1,
                                                   "mainUnitId": "main-1", "insertAfter": "unit-numbers-counting",
                                                   "units": course.units, "extend": course.extend},
                                                  ensure_ascii=False, indent=1) + "\n"
    files["narration-text.json"] = json.dumps({"segments": [{"resourceId": narration_id(t), "text": t, "firstLesson": l}
                                                            for t, l in course.narr.items()]},
                                              ensure_ascii=False, indent=1) + "\n"
    qd = Path(a.queue)
    qitems = sorted(course.queue.values(), key=lambda x: (x["kind"] != "word", x["firstLesson"], x["firstSlide"]))
    qfiles = {"queue.json": json.dumps({"schema": "glon-cantonese-recording-queue", "version": 1,
                                        "note": "Deduplicated: one entry per expression and reading. Words first.",
                                        "items": qitems}, ensure_ascii=False, indent=1) + "\n",
              "RECORDING-QUEUE.md": queue_md(qitems, questions)}
    changed = []
    for root, fs in ((out, files), (qd, qfiles)):
        for rel, text in fs.items():
            path = root / rel
            if a.check:
                if not path.exists() or path.read_text(encoding="utf-8") != text:
                    changed.append(str(path))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    for r in course.report:
        print(f"{r['lesson']}: {r['cards']} cards, {r['cells']} cells, audio {r['audio']}, "
              f"waiting for a recording {r['noaudio']}, listening cards held back {r['listen_dropped']}  {r['title']}")
    print(f"new lexicon entries {len(course.new_words)}; English narration segments {len(course.narr)}; "
          f"recording queue {len(qitems)} ({sum(1 for x in qitems if x['kind'] == 'word')} words)")
    for f in course.flags:
        print("FLAG", f)
    if changed:
        print("stale:", *changed, sep="\n  ")
        return 1
    return 0


def queue_md(items, questions=()) -> str:
    lines = ["# Cantonese recording queue for the tutor", "",
             "Generated by `fsi-vocab/tools/fsivocab.py`. One line per expression; words first, then sentences, "
             "in lesson order. Everything here is used in a provisional lesson and has no recording yet. "
             "Please also correct any characters, Jyutping or meaning that are wrong.", "",
             "| # | Cantonese | Jyutping | English | Kind | First used | Uses |", "|---:|---|---|---|---|---|---:|"]
    for i, x in enumerate(items, 1):
        lines.append(f"| {i} | {x['text']} | {x['jyutping']} | {x['english']} | {x['kind']} | "
                     f"{x['firstLesson']} card {x['firstSlide']} | {x['uses']} |")
    if questions:
        lines += ["", "## Questions for the tutor", "",
                  "Readings, characters and usage this conversion chose without a native speaker. "
                  "The FSI text is in Yale romanisation only, so every character is this conversion's. "
                  "Please confirm or correct.", "",
                  "| FSI | Cantonese | Jyutping | English | Question |", "|---:|---|---|---|---|"]
        for ch, chars, jy, en, note in questions:
            lines.append(f"| {ch} | {chars} | {jy} | {en} | {note} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
