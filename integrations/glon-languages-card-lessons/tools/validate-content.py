#!/usr/bin/env python3
"""Exhaustive, deterministic validation of authored lesson resources.

This is a publication gate, not a player: it resolves card resources with the
same rules the static application uses and verifies every resulting local and
deployed resource. It does not modify content.

Checks, for every authored card in the curriculum:

* every target / build token resolves to a lexicon word, or a sentence target
  resolves through the lesson's explicit token alignment;
* every resolved word has Jyutping and per-character entries;
* every required audio value resolves through the audio manifest, including
  exact full-target recall audio; component-token substitution is not a valid
  resolution;
* the recording text matches the card target;
* every taught character has metadata and, where Make Me a Hanzi has stroke
  geometry, a deployed drawing resource;
* local audio WAVs are non-empty and readable;
* every used URL returns the expected resource with the exact version query
  the browser builds.

Usage:

    python3 validate-content.py --content /path/to/web \
        [--base-url https://canto.tungjung.nz --auth user:password] \
        [--source-graphics /path/to/makemeahanzi/graphics.txt] \
        [--json /tmp/content-audit.json]

Exit status is 0 only when there are no ``error`` findings. ``info`` and
``warning`` findings are reported but do not fail the gate.

The source index defaults to ``characters/makemeahanzi-graphics.txt`` beside
this integration. ``--source-graphics`` additionally compares the deployed
stroke paths and medians with the Make Me a Hanzi source.
"""
from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import json
import os
import re
import ssl
import sys
import urllib.request
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CATEGORIES = {
    1: "missing_source_data",
    2: "missing_deployed_resource",
    3: "incorrect_reference",
    4: "defective_resource_resolution",
    5: "defective_player_behaviour",
}
CJK = re.compile(r"[\u3400-\u9fff]")


def unesc(value: str) -> str:
    return value.replace('\\"', '"').replace("\\\\", "\\")


def norm_text(value: str) -> str:
    return (value or "").strip().rstrip("。！？")


@dataclass
class Word:
    raw: dict[str, Any]

    @property
    def id(self) -> str:
        return self.raw.get("id", "")

    @property
    def traditional(self) -> str:
        return self.raw.get("traditional", "")

    @property
    def jyutping(self) -> str:
        return self.raw.get("jyutping", "")

    @property
    def audio(self) -> str:
        return self.raw.get("audio", "")

    @property
    def characters(self) -> list[dict[str, Any]]:
        return self.raw.get("characters") or []


class Lexicon:
    """Mirror the two lookups the application actually performs."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.words = [Word(w) for w in data.get("words", [])]
        self.by_id: dict[str, Word] = {w.id: w for w in self.words}
        self.lesson_phrases: dict[str, Any] = data.get("lessons", {})
        # app.js resolveToken builds bySurface by assignment, so the last
        # duplicate wins.
        self.by_surface_last: dict[str, Word] = {}
        for w in self.words:
            for key in ("traditional", "simplified"):
                if w.raw.get(key):
                    self.by_surface_last[w.raw[key]] = w
        # host.js lexiconWordByRef returns the first word in lexicon order.
        self.by_surface_first: dict[str, Word] = {}
        for w in self.words:
            for key in ("traditional", "simplified"):
                if w.raw.get(key):
                    self.by_surface_first.setdefault(w.raw[key], w)

    def app_word(self, surface: str, explicit: str = "") -> tuple[Word | None, str]:
        """Return (word, lexId) exactly as student/app.js resolveToken."""
        if explicit and explicit in self.by_id:
            return self.by_id[explicit], explicit
        word = self.by_surface_last.get(surface)
        if word:
            return word, word.id
        return None, explicit or ("w:" + surface)

    def alignment(self, lesson_id: str, slide: int, target: str) -> list[dict[str, Any]] | None:
        phrase = (
            self.lesson_phrases.get(lesson_id, {})
            .get("phrases", {})
            .get(str(slide), {})
        )
        tokens = phrase.get("tokens") or []
        if not tokens:
            return None
        if "".join(t.get("surface", "") for t in tokens) != target:
            return None
        return tokens

    def host_word(self, ref: str) -> Word | None:
        """Return the word host.js would show for a lexId or surface."""
        if not ref:
            return None
        if ref in self.by_id:
            return self.by_id[ref]
        return self.by_surface_first.get(ref)


@dataclass
class Card:
    kind: str
    target: str = ""
    english: str = ""
    lex: str = ""
    audio: str = ""
    prompt: str = ""
    text: str = ""
    tokens: list[str] = field(default_factory=list)


@dataclass
class Lesson:
    id: str
    bundle: str
    title: str
    cards: list[Card]
    tokens: list[dict[str, Any]]


def parse_lesson(path: Path, lesson_id: str, bundle: str) -> Lesson:
    src = path.read_text(encoding="utf-8")
    title_m = re.search(r'lesson-title:\s*"((?:[^"\\]|\\.)*)"', src)
    title = unesc(title_m.group(1)) if title_m else ""
    if "cards: reduce [" not in src:
        raise ValueError(f"{path}: no cards block")
    block = src[src.index("cards: reduce [") + len("cards: reduce [") :]
    cards: list[Card] = []
    tokens: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add_token(surface: str, explicit_lex: str, explicit_audio: str) -> None:
        word, lex_id = lexicon.app_word(surface, explicit_lex)
        key = lex_id or surface
        if key in seen:
            return
        seen.add(key)
        tokens.append(
            {
                "surface": surface,
                "lexId": lex_id,
                "word": word,
                "audio": explicit_audio or (word.audio if word else ""),
            }
        )

    for raw in block.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line == "]":
            break
        # narrate is an optional presentation directive; it attaches to the
        # preceding card and is not a card itself.
        if re.match(r'narrate\s+\[', line):
            continue
        m = re.match(
            r'introduce\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$',
            line,
        )
        if m:
            target, english, lex, audio = (unesc(x) for x in m.groups())
            cards.append(Card("introduce", target, english, lex, audio))
            add_token(target, lex, audio)
            continue
        m = re.match(
            r'listen\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$',
            line,
        )
        if m:
            target, english, audio = (unesc(x) for x in m.groups())
            cards.append(Card("listen", target, english, audio=audio))
            add_token(target, "", audio)
            continue
        m = re.match(
            r'recall\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$',
            line,
        )
        if m:
            prompt, target, english, audio = (unesc(x) for x in m.groups())
            cards.append(Card("recall", target, english, audio=audio, prompt=prompt))
            add_token(target, "", audio)
            continue
        m = re.match(r'explain\s+"((?:[^"\\]|\\.)*)"\s*$', line)
        if m:
            cards.append(Card("explain", text=unesc(m.group(1))))
            continue
        m = re.match(
            r'build\s+\[([^\]]*)\]\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$',
            line,
        )
        if m:
            toks = [unesc(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]
            target, english, audio = (unesc(x) for x in m.groups()[1:])
            cards.append(Card("build", target, english, audio=audio, tokens=toks))
            for token in toks:
                add_token(token, "", "")
            continue
        m = re.match(
            r'character\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$', line
        )
        if m:
            target, lex = (unesc(x) for x in m.groups())
            cards.append(Card("character", target, lex=lex))
            add_token(target, lex, "")
            continue
        if re.match(r"review\s*$", line):
            cards.append(Card("review"))
            continue
        raise ValueError(f"{path}: unparsed card line: {line}")
    return Lesson(lesson_id, bundle, title, cards, tokens)


def audio_version(entry: dict[str, Any]) -> str:
    return entry.get("generatedAt") or entry.get("revision") or ""


def audio_url(base: str, entry: dict[str, Any]) -> str:
    url = entry.get("url", "")
    version = audio_version(entry)
    if version:
        url += ("&" if "?" in url else "?") + "v=" + version
    return base + url.lstrip("/")


def char_url(base: str, char: str, build: str) -> str:
    cp = f"{ord(char):04X}"
    return f"{base}characters/data/{cp}.json?v={build}"


class Validator:
    def __init__(
        self,
        content: Path,
        base_url: str,
        auth: str,
        build: str,
        source_index: set[str],
        source_graphics: dict[str, dict[str, Any]],
        check_http: bool,
        insecure: bool = False,
    ) -> None:
        self.content = content
        self.base_url = base_url.rstrip("/") + "/" if base_url else ""
        self.auth = auth
        self.build = build
        self.source_index = source_index
        self.source_graphics = source_graphics
        self.check_http = check_http
        self.insecure = insecure
        self.ssl_context = ssl._create_unverified_context() if insecure else None
        self.findings: list[dict[str, Any]] = []
        self.card_rows: list[dict[str, Any]] = []
        self.used_audio: set[str] = set()
        self.used_chars: set[str] = set()
        self.lect = Lexicon(json.loads((content / "lexicon.json").read_text(encoding="utf-8")))
        # parse_lesson resolves targets through the same lexicon; keep the
        # module-level instance in sync for direct Validator use.
        global lexicon
        lexicon = self.lect
        manifest = json.loads((content / "audio" / "manifest.json").read_text(encoding="utf-8"))
        self.audio = {e["resourceId"]: e for e in manifest.get("entries", [])}
        self.curriculum = json.loads(
            (content / "student" / "curriculum.json").read_text(encoding="utf-8")
        )

    # -- findings ---------------------------------------------------------
    def add(
        self,
        lesson: str,
        slide: int,
        kind: str,
        target: str,
        check: str,
        category: int,
        severity: str,
        detail: str,
        mechanism: str = "",
    ) -> None:
        self.findings.append(
            {
                "lesson": lesson,
                "slide": slide,
                "kind": kind,
                "target": target,
                "check": check,
                "category": category,
                "categoryLabel": CATEGORIES[category],
                "severity": severity,
                "detail": detail,
                "mechanism": mechanism,
            }
        )

    def http(self, url: str) -> tuple[int, str, bytes]:
        headers = {}
        if self.auth:
            token = base64.b64encode(self.auth.encode("utf-8")).decode("ascii")
            headers["Authorization"] = "Basic " + token
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=30, context=self.ssl_context) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read()

    # -- resolution -------------------------------------------------------
    def resolve_audio(self, value: str) -> tuple[str | None, dict[str, Any] | None, str]:
        if not value:
            return None, None, "empty"
        if value in self.audio:
            return value, self.audio[value], "manifest"
        word = self.lect.host_word(value)
        if word and word.audio and word.audio in self.audio:
            return word.audio, self.audio[word.audio], "lexicon"
        return None, None, "unresolved"

    def recall_token(self, target: str, tokens: list[dict[str, Any]]) -> dict[str, Any] | None:
        text = target.strip()
        token = next(
            (t for t in tokens if t.get("audio") and t.get("surface") and t["surface"] in text),
            None,
        )
        if not token:
            token = next(
                (t for t in tokens if t.get("audio") and t.get("surface") == text), None
            )
        return token

    def check_word_characters(
        self, lesson: str, slide: int, kind: str, surface: str, word: Word
    ) -> None:
        for char in CJK.findall(surface):
            self.used_chars.add(char)
            entries = [c for c in word.characters if c.get("char") == char]
            if not entries:
                self.add(
                    lesson,
                    slide,
                    kind,
                    surface,
                    "lexicon_character_missing",
                    1,
                    "error",
                    f"{word.id} has no characters entry for {char}",
                )
            elif not entries[0].get("jyutping"):
                self.add(
                    lesson,
                    slide,
                    kind,
                    surface,
                    "lexicon_character_jyutping_missing",
                    1,
                    "error",
                    f"{word.id} character {char} has no Jyutping",
                )

    # -- audit ------------------------------------------------------------
    def run(self) -> None:
        lessons: list[dict[str, Any]] = [
            lesson for unit in self.curriculum.get("units", []) for lesson in unit.get("lessons", [])
        ]
        if not lessons:
            self.add("all", 0, "curriculum", "", "curriculum_empty", 1, "error", "no lessons")
        for lesson_meta in lessons:
            lesson_id = lesson_meta.get("id", "")
            bundle = lesson_meta.get("bundle", "")
            path = self.content / "bundles" / f"{bundle}.glon"
            if not path.exists():
                self.add(
                    lesson_id,
                    0,
                    "lesson",
                    bundle,
                    "bundle_missing",
                    2,
                    "error",
                    str(path),
                )
                continue
            try:
                lesson = parse_lesson(path, lesson_id, bundle)
            except Exception as exc:  # noqa: BLE001 - report, do not crash the audit
                self.add(
                    lesson_id,
                    0,
                    "lesson",
                    bundle,
                    "lesson_parse_error",
                    4,
                    "error",
                    str(exc),
                )
                continue
            if not lesson.title:
                self.add(lesson_id, 0, "lesson", "", "lesson_title_missing", 1, "error", "lesson-title missing")
            for slide, card in enumerate(lesson.cards, 1):
                self.audit_card(lesson, slide, card)
        self.audit_characters()
        self.audit_audio()
        self.audit_narration()
        self.audit_core()

    def audit_card(self, lesson: Lesson, slide: int, card: Card) -> None:
        row: dict[str, Any] = {
            "lesson": lesson.id,
            "slide": slide,
            "kind": card.kind,
            "target": card.target,
            "jyutping": "",
            "lexicalVia": "",
            "targetBearing": card.kind in ("introduce", "listen", "recall", "build", "character"),
        }
        readings: list[str] = []
        lexical_via = ""
        if card.kind == "explain":
            self.used_chars.update(CJK.findall(card.text))
        if card.kind in ("introduce", "listen", "recall", "build", "character"):
            surfaces = card.tokens if card.kind == "build" else [card.target]
            for surface in surfaces:
                self.used_chars.update(CJK.findall(surface))
                word, lex_id = self.lect.app_word(surface, card.lex if card.kind in ("introduce", "character") else "")
                alignment = None
                if not word and card.kind in ("introduce", "listen", "recall"):
                    alignment = self.lect.alignment(lesson.id, slide, card.target)
                if alignment:
                    row["lexicalAlignment"] = True
                    lexical_via = "alignment"
                    alignment_ok = True
                    for token in alignment:
                        token_surface = token.get("surface", "")
                        token_lex = token.get("lexId", "")
                        self.used_chars.update(CJK.findall(token_surface))
                        if not token_lex:
                            continue
                        token_word = self.lect.by_id.get(token_lex)
                        if not token_word:
                            alignment_ok = False
                            self.add(
                                lesson.id,
                                slide,
                                card.kind,
                                token_surface,
                                "alignment_lexicon_reference_invalid",
                                3,
                                "error",
                                f"alignment references {token_lex}, which is not a lexicon word",
                            )
                            continue
                        if not token_word.jyutping:
                            alignment_ok = False
                            self.add(
                                lesson.id,
                                slide,
                                card.kind,
                                token_surface,
                                "alignment_jyutping_missing",
                                1,
                                "error",
                                f"{token_word.id} has empty Jyutping",
                            )
                        else:
                            readings.append(token_word.jyutping)
                        self.check_word_characters(lesson.id, slide, card.kind, token_surface, token_word)
                    if not alignment_ok:
                        self.add(
                            lesson.id,
                            slide,
                            card.kind,
                            card.target,
                            "lexical_alignment_invalid",
                            3,
                            "error",
                            "the lesson alignment contains unresolved token references",
                        )
                elif not word:
                    lexical_via = "missing"
                    self.add(
                        lesson.id,
                        slide,
                        card.kind,
                        surface,
                        "lexicon_word_missing",
                        1,
                        "error",
                        "no lexicon word supplies Jyutping, a gloss or character entries for this surface",
                        mechanism=f"player builds synthetic reference {lex_id}",
                    )
                    self.add(
                        lesson.id,
                        slide,
                        card.kind,
                        surface,
                        "synthetic_lexicon_reference",
                        3,
                        "warning",
                        f"{lex_id} is not a lexicon id; host falls back to segment-only text and 'Lexical data not available'",
                    )
                else:
                    if not word.jyutping:
                        self.add(
                            lesson.id,
                            slide,
                            card.kind,
                            surface,
                            "jyutping_missing",
                            1,
                            "error",
                            f"{word.id} has empty Jyutping",
                        )
                    lexical_via = "word"
                    readings.append(word.jyutping)
                    self.check_word_characters(lesson.id, slide, card.kind, surface, word)
                    for char in CJK.findall(surface):
                        self.used_chars.add(char)
            if card.kind in ("introduce", "character") and card.lex and card.lex not in self.lect.by_id:
                fallback, _ = self.lect.app_word(card.target)
                self.add(
                    lesson.id,
                    slide,
                    card.kind,
                    card.target,
                    "explicit_lexicon_reference_invalid",
                    3,
                    "warning" if fallback else "error",
                    f"{card.lex!r} is not a lexicon id"
                    + (f"; surface fallback resolves to {fallback.id}" if fallback else "; no fallback"),
                )
        # Audio actually required by the player for this card kind.
        if card.kind in ("introduce", "listen"):
            value = card.audio or card.target
            resource, entry, how = self.resolve_audio(value)
            row.update({"audioValue": value, "audioId": resource, "audioHow": how})
            if not resource:
                self.add(
                    lesson.id,
                    slide,
                    card.kind,
                    card.target,
                    "required_audio_unresolved",
                    3 if card.audio else 4,
                    "error",
                    f'audio value "{value}" resolves to no manifest entry',
                )
            else:
                self.used_audio.add(resource)
                if norm_text(entry.get("text", "")) != norm_text(card.target):
                    self.add(
                        lesson.id,
                        slide,
                        card.kind,
                        card.target,
                        "audio_text_mismatch",
                        3,
                        "error",
                        f'{resource} is "{entry.get("text", "")}" but the card target is "{card.target}"',
                    )
        elif card.kind == "recall":
            # The corrected card renders its own audio: explicit audio is
            # authoritative, otherwise the exact full target is used. No
            # component-token fallback is permitted.
            value = card.audio or card.target
            resource, entry, how = self.resolve_audio(value)
            row.update(
                {
                    "audioValue": value,
                    "audioId": resource,
                    "audioHow": how,
                    "expectedAudioValue": value,
                    "expectedAudioId": resource,
                }
            )
            if not resource:
                self.add(
                    lesson.id,
                    slide,
                    card.kind,
                    card.target,
                    "recall_audio_unresolved",
                    3 if card.audio else 4,
                    "error",
                    f'answer audio value "{value}" resolves to no manifest entry',
                )
            else:
                self.used_audio.add(resource)
                if norm_text(entry.get("text", "")) != norm_text(card.target):
                    self.add(
                        lesson.id,
                        slide,
                        card.kind,
                        card.target,
                        "recall_audio_text_mismatch",
                        3,
                        "error",
                        f'{resource} is "{entry.get("text", "")}" but the card target is "{card.target}"',
                    )
        row["jyutping"] = " ".join(readings).strip()
        row["lexicalVia"] = lexical_via
        self.card_rows.append(row)

    def audit_characters(self) -> None:
        # Collect every authored Chinese character, not only the ones in a
        # resolved word, plus characters listed in used words.
        for row in self.card_rows:
            self.used_chars.update(CJK.findall(row.get("target", "")))
        for char in sorted(self.used_chars):
            cp = f"{ord(char):04X}"
            path = self.content / "characters" / "data" / f"{cp}.json"
            if not path.exists():
                self.add("all", 0, "character", char, "character_file_missing", 2, "error", str(path))
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                self.add("all", 0, "character", char, "character_file_invalid", 4, "error", str(exc))
                continue
            if data.get("char") != char:
                self.add(
                    "all",
                    0,
                    "character",
                    char,
                    "character_identity_mismatch",
                    3,
                    "error",
                    f'file says {data.get("char")!r}',
                )
            if data.get("codepoint") != f"U+{ord(char):04X}":
                self.add(
                    "all",
                    0,
                    "character",
                    char,
                    "character_codepoint_mismatch",
                    3,
                    "error",
                    f'file says {data.get("codepoint")!r}',
                )
            for key in ("strokeCount", "radical", "jyutping", "mandarin", "sources"):
                if not data.get(key):
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        f"character_{key}_missing",
                        1,
                        "error",
                        f"missing {key}",
                    )
            if not data.get("decomposition"):
                self.add(
                    "all",
                    0,
                    "character",
                    char,
                    "character_decomposition_missing",
                    1,
                    "info",
                    "no decomposition in the available source data",
                )
            strokes = data.get("strokes") or []
            medians = data.get("medians") or []
            if data.get("strokeData"):
                if not strokes or not medians:
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        "character_geometry_empty",
                        4,
                        "error",
                        "strokeData is true but strokes/medians are empty",
                    )
                if data.get("strokeCount") and len(strokes) != data["strokeCount"]:
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        "character_stroke_count_mismatch",
                        4,
                        "error",
                        f"{len(strokes)} strokes vs strokeCount {data['strokeCount']}",
                    )
            elif char in self.source_index:
                self.add(
                    "all",
                    0,
                    "character",
                    char,
                    "character_geometry_missing",
                    2,
                    "error",
                    "Make Me a Hanzi has stroke geometry but the deployed file has strokeData false",
                )
            else:
                self.add(
                    "all",
                    0,
                    "character",
                    char,
                    "character_source_geometry_absent",
                    1,
                    "info",
                    "no stroke geometry in Make Me a Hanzi / hanzi-writer-data; metadata fallback expected",
                )
            source = self.source_graphics.get(char)
            if source:
                if strokes and strokes != source.get("strokes"):
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        "character_geometry_mismatch",
                        4,
                        "error",
                        "deployed strokes differ from Make Me a Hanzi source",
                    )
                if medians and medians != source.get("medians"):
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        "character_geometry_mismatch",
                        4,
                        "error",
                        "deployed medians differ from Make Me a Hanzi source",
                    )
                if data.get("strokeCount") and len(source.get("strokes") or []) != data["strokeCount"]:
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        "character_stroke_count_mismatch",
                        4,
                        "error",
                        f"strokeCount {data['strokeCount']} vs source {len(source.get('strokes') or [])}",
                    )
            if self.check_http:
                url = char_url(self.base_url, char, self.build)
                try:
                    status, content_type, body = self.http(url)
                    if status != 200:
                        self.add(
                            "all", 0, "character", char, "character_http_status", 2, "error", f"{status} {url}"
                        )
                    else:
                        served = json.loads(body)
                        if served.get("char") != char:
                            self.add(
                                "all",
                                0,
                                "character",
                                char,
                                "character_http_identity",
                                4,
                                "error",
                                f'served char {served.get("char")!r}',
                            )
                        if (served.get("strokes") or []) != strokes or (served.get("medians") or []) != medians:
                            self.add(
                                "all",
                                0,
                                "character",
                                char,
                                "character_http_geometry_mismatch",
                                4,
                                "error",
                                "served geometry differs from the deployed file",
                            )
                except Exception as exc:  # noqa: BLE001
                    self.add(
                        "all",
                        0,
                        "character",
                        char,
                        "character_http_error",
                        2,
                        "error",
                        f"{type(exc).__name__}: {exc} {url}",
                    )

    def audit_narration(self) -> None:
        """Reject Han characters in English narration segments.

        English narration is spoken by an English voice.  Chinese words that
        are meant to be heard must be separate yue: segments.
        """
        directory = self.content / "narration"
        if not directory.exists():
            return
        for path in sorted(directory.glob("*.json")):
            try:
                plan = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001 - report, do not crash
                self.add("all", 0, "narration", path.name, "narration_plan_invalid", 1, "error", str(exc))
                continue
            lesson_id = str(plan.get("lessonId") or path.stem)
            for card in plan.get("cards", []):
                slide = int(card.get("slide") or 0)
                for segment in card.get("segments", []):
                    text = str(segment.get("text") or "")
                    if str(segment.get("lang") or "") == "en" and CJK.search(text):
                        self.add(
                            lesson_id,
                            slide,
                            "narration",
                            text,
                            "narration_english_han",
                            5,
                            "error",
                            "English narration segment contains Han characters; use a separate yue: segment",
                        )

    def audit_audio(self) -> None:
        for resource in sorted(self.used_audio):
            entry = self.audio[resource]
            path = self.content / "audio" / entry.get("file", "")
            if not path.exists():
                self.add("all", 0, "audio", resource, "audio_file_missing", 2, "error", str(path))
                continue
            size = path.stat().st_size
            try:
                with wave.open(str(path), "rb") as wf:
                    frames = wf.getnframes()
                    rate = wf.getframerate()
                    duration = frames / rate if rate else 0
                if frames <= 0 or duration <= 0:
                    self.add(
                        "all",
                        0,
                        "audio",
                        resource,
                        "audio_wav_empty",
                        5,
                        "error",
                        "zero-length WAV",
                    )
            except Exception as exc:  # noqa: BLE001
                self.add(
                    "all",
                    0,
                    "audio",
                    resource,
                    "audio_wav_invalid",
                    5,
                    "error",
                    f"{type(exc).__name__}: {exc}",
                )
            if self.check_http:
                url = audio_url(self.base_url, entry)
                try:
                    status, content_type, body = self.http(url)
                    if status != 200:
                        self.add(
                            "all", 0, "audio", resource, "audio_http_status", 2, "error", f"{status} {url}"
                        )
                    else:
                        if not content_type.lower().startswith("audio/"):
                            self.add(
                                "all",
                                0,
                                "audio",
                                resource,
                                "audio_http_content_type",
                                4,
                                "error",
                                f"served as {content_type!r}",
                            )
                        if len(body) != size:
                            self.add(
                                "all",
                                0,
                                "audio",
                                resource,
                                "audio_http_length",
                                4,
                                "error",
                                f"{len(body)} served vs {size} local",
                            )
                        if hashlib.sha256(body).hexdigest() != hashlib.sha256(path.read_bytes()).hexdigest():
                            self.add(
                                "all",
                                0,
                                "audio",
                                resource,
                                "audio_http_hash",
                                4,
                                "error",
                                "served bytes differ from the deployed file",
                            )
                except Exception as exc:  # noqa: BLE001
                    self.add(
                        "all",
                        0,
                        "audio",
                        resource,
                        "audio_http_error",
                        2,
                        "error",
                        f"{type(exc).__name__}: {exc} {url}",
                    )

    def audit_core(self) -> None:
        if not self.check_http:
            return
        checks = {
            "lexicon.json": self.content / "lexicon.json",
            "audio/manifest.json": self.content / "audio" / "manifest.json",
            "student/curriculum.json": self.content / "student" / "curriculum.json",
            "characters/vendor/hanzi-writer.min.js": self.content
            / "characters"
            / "vendor"
            / "hanzi-writer.min.js",
            "fonts/VF-Canto-Large_monochrome.ttf": self.content
            / "fonts"
            / "VF-Canto-Large_monochrome.ttf",
        }
        for rel, path in checks.items():
            if not path.exists():
                self.add("all", 0, "core", rel, "core_local_missing", 2, "error", str(path))
                continue
            url = self.base_url + rel + ("" if rel == "audio/manifest.json" else "?v=" + self.build)
            try:
                status, _content_type, body = self.http(url)
                if status != 200:
                    self.add("all", 0, "core", rel, "core_http_status", 2, "error", f"{status} {url}")
                elif len(body) != path.stat().st_size:
                    self.add(
                        "all",
                        0,
                        "core",
                        rel,
                        "core_http_length",
                        4,
                        "error",
                        f"{len(body)} served vs {path.stat().st_size} local",
                    )
            except Exception as exc:  # noqa: BLE001
                self.add(
                    "all",
                    0,
                    "core",
                    rel,
                    "core_http_error",
                    2,
                    "error",
                    f"{type(exc).__name__}: {exc} {url}",
                )
        for lesson_meta in [
            lesson for unit in self.curriculum.get("units", []) for lesson in unit.get("lessons", [])
        ]:
            rel = "bundles/" + lesson_meta.get("bundle", "") + ".glon"
            url = self.base_url + rel + ("" if rel == "audio/manifest.json" else "?v=" + self.build)
            try:
                status, _content_type, body = self.http(url)
                local = self.content / rel
                if status != 200:
                    self.add(
                        lesson_meta.get("id", ""), 0, "core", rel, "bundle_http_status", 2, "error", f"{status} {url}"
                    )
                elif local.exists() and len(body) != local.stat().st_size:
                    self.add(
                        lesson_meta.get("id", ""),
                        0,
                        "core",
                        rel,
                        "bundle_http_length",
                        4,
                        "error",
                        f"{len(body)} served vs {local.stat().st_size} local",
                    )
            except Exception as exc:  # noqa: BLE001
                self.add(
                    lesson_meta.get("id", ""),
                    0,
                    "core",
                    rel,
                    "bundle_http_error",
                    2,
                    "error",
                    f"{type(exc).__name__}: {exc} {url}",
                )


# The parser and card audit need one shared lexicon instance.
lexicon = Lexicon({"words": []})


def load_source_index(path: Path | None) -> set[str]:
    if not path or not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def load_source_graphics(path: Path | None) -> dict[str, dict[str, Any]]:
    if not path or not path.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if item.get("character"):
            out[item["character"]] = item
    return out


def main(argv: list[str] | None = None) -> int:
    here = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--content", required=True, type=Path, help="deployed web root")
    ap.add_argument("--base-url", default="", help="production/staging URL for HTTP checks")
    ap.add_argument("--auth", default="", help="user:password for HTTP basic auth")
    ap.add_argument("--build", default="", help="override build id (default: read version.js)")
    ap.add_argument(
        "--source-index",
        type=Path,
        default=here / "characters" / "makemeahanzi-graphics.txt",
        help="index of characters with Make Me a Hanzi stroke geometry",
    )
    ap.add_argument(
        "--source-graphics",
        type=Path,
        default=None,
        help="optional Make Me a Hanzi graphics.txt for exact geometry comparison",
    )
    ap.add_argument("--insecure", action="store_true", help="skip TLS verification (self-signed staging)")
    ap.add_argument("--json", type=Path, default=None, help="write the exhaustive result as JSON")
    ap.add_argument("--verbose", action="store_true", help="print every finding")
    args = ap.parse_args(argv)

    global lexicon
    content = args.content.resolve()
    build = args.build
    if not build:
        match = re.search(
            r'__GLON_BUILD__\s*=\s*"([^"]+)"',
            (content / "version.js").read_text(encoding="utf-8"),
        )
        build = match.group(1) if match else ""
    lexicon = Lexicon(json.loads((content / "lexicon.json").read_text(encoding="utf-8")))
    validator = Validator(
        content=content,
        base_url=args.base_url,
        auth=args.auth,
        build=build,
        source_index=load_source_index(args.source_index),
        source_graphics=load_source_graphics(args.source_graphics),
        check_http=bool(args.base_url),
        insecure=args.insecure,
    )
    validator.run()
    findings = validator.findings
    errors = [f for f in findings if f["severity"] == "error"]
    by_category = collections.Counter(f["categoryLabel"] for f in findings)
    by_check = collections.Counter(f["check"] for f in findings)
    print(f"content: {content}")
    print(f"build:   {build or '(unknown)'}")
    print(f"base:    {args.base_url or '(no HTTP checks)'}")
    lesson_count = len([l for u in validator.curriculum.get("units", []) for l in u["lessons"]])
    print(
        f"lessons: {lesson_count}"
        f"  cards: {len(validator.card_rows)}"
        f"  audio: {len(validator.used_audio)}"
        f"  characters: {len(validator.used_chars)}"
    )
    print(f"findings: {len(findings)}  errors: {len(errors)}")
    for label, count in sorted(by_category.items()):
        print(f"  {count:5d}  {label}")
    print("by check:")
    for check, count in sorted(by_check.items()):
        print(f"  {count:5d}  {check}")
    print("by lesson (errors):")
    for lesson in [l for u in validator.curriculum.get("units", []) for l in u["lessons"]]:
        lesson_errors = [f for f in errors if f["lesson"] == lesson.get("id")]
        if lesson_errors:
            print(
                f"  {lesson.get('id')}: {len(lesson_errors)}"
                f"  " + ", ".join(sorted({f['check'] for f in lesson_errors}))
            )
    if findings:
        print("findings detail:")
        for finding in findings if args.verbose else errors:
            print(
                f"  [{finding['severity']}] {finding['lesson']} slide {finding['slide']}"
                f" {finding['kind']} {finding['target']!r}: {finding['check']}"
                f" ({finding['categoryLabel']}) — {finding['detail']}"
            )
    result = {
        "content": str(content),
        "build": build,
        "baseUrl": args.base_url,
        "lessons": len([l for u in validator.curriculum.get("units", []) for l in u["lessons"]]),
        "cards": len(validator.card_rows),
        "audioResources": len(validator.used_audio),
        "characters": len(validator.used_chars),
        "findings": findings,
        "cardsDetail": validator.card_rows,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"json: {args.json}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
