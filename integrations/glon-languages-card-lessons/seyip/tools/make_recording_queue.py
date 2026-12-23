#!/usr/bin/env python3
"""Build the Seyip native-speaker recording queue (GL-LANG-SEYIP-03).

Reads the 75-item recording list (recording-list.csv) and the course lexicon,
and writes recorder/queue.json for the Seyip recorder:

  - identical pronunciation items are merged: same characters (punctuation
    ignored) and the same romanisation. Each merged item keeps every original
    list number, lesson and context, so nothing is lost;
  - each item lists the lexicon entries it gives audio to (matched by the same
    characters and romanisation);
  - items the speaker should look at closely are flagged, from the list's own
    review notes: provisional characters, unconfirmed tones, variants, adapted
    wording, the 冇/有 question, citation forms with no clean old recording,
    and syllables the old course marks with *;
  - the list's questions for the speaker are carried over.

No pronunciation is invented: the romanisation shown is the 1962 DLI course's,
labelled as proposed. It is not Jyutping.

  make_recording_queue.py [--check]   (--check: fail if queue.json is stale)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CSV = HERE / "recording-list.csv"
LIST_MD = HERE / "recording-list.md"
LEXICON = HERE / "web" / "lexicon.json"
OUT = HERE / "recorder" / "queue.json"
PUNCT = re.compile(r"[\s,.;:!?，。！？；：、—–()\[\]「」『』…“”‘’\"']")


def norm_chars(s: str) -> str:
    return PUNCT.sub("", s or "")


def norm_rom(s: str) -> str:
    s = unicodedata.normalize("NFC", (s or "").lower())
    s = re.sub(r"\(.*?\)", "", s)          # "nī (nei)" -> "nī"
    return re.sub(r"[\s,.;:!?\-]+", " ", s).strip()


def flags_for(row: dict) -> list[dict]:
    note, rom, chars = row["review_note"], row["dli_romanisation"], row["characters"]
    out = []

    def add(kind, text):
        if not any(f["text"] == text for f in out):
            out.append({"kind": kind, "text": text})

    if re.search(r"[Cc]haracters? provisional", note):
        add("characters", "The characters are a guess: the 1962 course prints them differently. "
                          "Please tell us which characters you would write.")
    if "unconfirmed" in note:
        add("pronunciation", "The tone is not confirmed. Please say it the way you normally would.")
    alt = re.search(r"variant ([^)\s]+)\)", note) or re.search(r"\(([^)]+)\)", rom)
    if alt:
        main = re.sub(r"\s*\(.*?\)", "", rom)
        add("pronunciation", f"The old course gives two pronunciations, {main} and {alt.group(1)}. "
                             "Please say the one you use.")
    if note.startswith("Adapted"):
        add("wording", "This sentence was adapted from the old course. Is this how you would say it?")
    if chars.startswith("冇") and row["kind"] == "sentence":
        add("characters", "The old course prints 有 (have) here but its pronunciation says mò (have not). "
                          "We wrote 冇. Is that right?")
    if note.startswith("Audio gap"):
        add("pronunciation", "There is no clear old recording of this on its own. "
                             "Please say it by itself, as you would when teaching the word.")
    if "*" in rom:
        add("pronunciation", "The old course marks this word with * (possibly a changed tone). "
                             "Please say it the way you normally would.")
    if chars == "乜野":
        add("wording", "Is this how you say 'what?', or do you say something else?")
    return out


def questions() -> list[str]:
    text = LIST_MD.read_text(encoding="utf-8")
    part = text.split("## Questions for the speaker", 1)[1] if "## Questions for the speaker" in text else ""
    return [l[2:].strip() for l in part.splitlines() if l.startswith("- ")]


def build() -> dict:
    rows = list(csv.DictReader(io.StringIO(CSV.read_text(encoding="utf-8"))))
    if len(rows) != 75:
        raise SystemExit(f"expected 75 recording-list rows, found {len(rows)}")
    lex = json.loads(LEXICON.read_text(encoding="utf-8"))["words"]
    items, by_key = [], {}
    for r in rows:
        key = (norm_chars(r["characters"]), norm_rom(r["dli_romanisation"]))
        ctx = {"no": int(r["no"]), "lesson": r["lesson"], "kind": r["kind"],
               "characters": r["characters"], "romanisation": r["dli_romanisation"],
               "english": r["english"], "file": r["file"], "existingAudio": r["existing_audio"],
               "note": r["review_note"]}
        if key in by_key:
            it = by_key[key]
            it["contexts"].append(ctx)
            it["listNumbers"].append(ctx["no"])
            if r["lesson"] not in it["lessons"]:
                it["lessons"].append(r["lesson"])
            if r["kind"] not in it["kinds"]:
                it["kinds"].append(r["kind"])
            for f in flags_for(r):
                if f not in it["flags"]:
                    it["flags"].append(f)
            continue
        it = {"id": Path(r["file"]).stem, "listNumbers": [ctx["no"]],
              "kinds": [r["kind"]], "lessons": [r["lesson"]],
              "characters": r["characters"], "romanisation": r["dli_romanisation"],
              "english": r["english"], "contexts": [ctx], "flags": flags_for(r),
              "lexIds": []}
        by_key[key] = it
        items.append(it)
    matched = set()
    for it in items:
        key = (norm_chars(it["characters"]), norm_rom(it["romanisation"]))
        for w in lex:
            if (norm_chars(w.get("traditional")), norm_rom(w.get("jyutping"))) == key:
                it["lexIds"].append(w["id"])
                matched.add(w["id"])
        it["existingAudio"] = sorted({c["existingAudio"].replace("DLI clip ", "")
                                      for c in it["contexts"] if c["existingAudio"] != "none"})
        it["replacesOldRecording"] = bool(it["existingAudio"])
        it["kind"] = "sentence" if it["kinds"] == ["sentence"] else "word"
    unmatched = [w["id"] for w in lex if w["id"] not in matched]
    return {
        "schema": "glon-seyip-recording-queue", "version": 1,
        "id": "seyip-lessons-01-03",
        "title": "Seyip Lessons 1–4",  # the id stays seyip-lessons-01-03: recordings are filed under it
        "source": "integrations/glon-languages-card-lessons/seyip/recording-list.csv (GL-LANG-SEYIP-02)",
        "romanisationLabel": "Romanisation (1962 DLI course, proposed)",
        "romanisationNote": ("The romanisation is the 1962 U.S. Army (DLI) course's own spelling, "
                             "shown as a proposal. It is not Jyutping."),
        "listItems": len(rows),
        "questions": questions(),
        "stats": {"items": len(items), "merged": len(rows) - len(items),
                  "words": sum(1 for i in items if i["kind"] == "word"),
                  "sentences": sum(1 for i in items if i["kind"] == "sentence"),
                  "replacesOldRecording": sum(1 for i in items if i["replacesOldRecording"]),
                  "flagged": sum(1 for i in items if i["flags"]),
                  "lexiconEntriesWithoutItem": unmatched},
        "items": items,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = json.dumps(build(), ensure_ascii=False, indent=2) + "\n"
    if a.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{OUT} is stale: run make_recording_queue.py")
        print("queue.json is current")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    q = json.loads(text)
    print(f"wrote {OUT}: {q['stats']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
