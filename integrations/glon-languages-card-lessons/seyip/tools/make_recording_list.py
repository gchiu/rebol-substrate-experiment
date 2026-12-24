#!/usr/bin/env python3
"""Native-speaker recording list for the Seyip lessons (GL-LANG-SEYIP-02).

Collects every Seyip expression the lessons show or ask for (introduce, recall,
build and listen targets) and every narrate segment that is not English, checks
each one is in web/lexicon.json, and writes:

  recording-list.csv  one row per recording, in lesson order
  recording-list.md   the same list for the speaker, grouped by lesson

The proposed file name of each recording is <lexicon id with ':' as '-'>.wav.
Usage: make_recording_list.py   (no arguments; paths are relative to seyip/)
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
WEB = HERE / "web"
STR = r'"((?:[^"\\]|\\.)*)"'
TARGET = {
    "introduce": re.compile(r'^\s*introduce\s+' + STR),
    "recall": re.compile(r'^\s*recall\s+' + STR + r'\s+' + STR),
    "build": re.compile(r'^\s*build\s+\[[^\]]*\]\s+' + STR),
    "listen": re.compile(r'^\s*listen\s+' + STR),
}
NARRATE = re.compile(r'^\s*narrate\s+\[([^\]]*)\]\s*$')


def targets(src: str):
    for line in src.splitlines():
        for kind, rx in TARGET.items():
            m = rx.match(line)
            if m:
                yield m.groups()[-1]
        m = NARRATE.match(line)
        if m:
            for seg in re.findall(STR, m.group(1)):
                lang, _, text = seg.partition(":")
                if lang.strip() != "en":
                    yield text.strip()


def main() -> int:
    lex = json.loads((WEB / "lexicon.json").read_text(encoding="utf-8"))
    by_form = {}
    for w in lex["words"]:
        by_form.setdefault(w["traditional"], w)
    cur = json.loads((WEB / "student" / "curriculum.json").read_text(encoding="utf-8"))
    rows, seen, missing = [], set(), []
    for u in cur["units"]:
        for les in u["lessons"]:
            src = (WEB / "bundles" / (les["bundle"] + ".glon")).read_text(encoding="utf-8")
            for t in targets(src):
                if t in seen:
                    continue
                seen.add(t)
                w = by_form.get(t)
                if not w:
                    missing.append((les["id"], t))
                    continue
                rows.append({
                    "no": len(rows) + 1,
                    "lesson": les["label"],
                    "kind": "sentence" if w["pos"] == "sentence" else "word",
                    "characters": t,
                    "dli_romanisation": w["jyutping"],
                    "english": w["gloss"],
                    "file": w["id"].replace(":", "-") + ".wav",
                    "existing_audio": ("DLI clip " + w["audio"]) if w["audio"] else "none",
                    "review_note": w.get("note", ""),
                })
    if missing:
        for lid, t in missing:
            print("NOT IN LEXICON:", lid, t)
        return 1
    fields = list(rows[0])
    with open(HERE / "recording-list.csv", "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)
    words = sum(r["kind"] == "word" for r in rows)
    out = [
        "# Seyip recording list — Lessons 1–4",
        "",
        f"{len(rows)} recordings: {words} words and short expressions, {len(rows) - words} complete sentences.",
        "The English narration is spoken English only and needs no Seyip recording.",
        "",
        "**For the speaker.** Please say each item naturally, as you would say it at home, once,",
        "with a short pause before and after. If the characters, the romanisation or the English",
        "do not match how you would say it, say it your way and note the difference: every word,",
        "character and pronunciation here is provisional, taken from a 1962 U.S. Army course,",
        "and is waiting for your review. Items marked *DLI clip* already have an old recording;",
        "please record them too, so the whole course is in one voice.",
        "",
        "Technical: WAV or any lossless format; mono is fine; 24 kHz or higher; quiet room.",
        "Name each file as in the *File* column, or read the numbers aloud before each item.",
        "",
    ]
    for les in [l for u in cur["units"] for l in u["lessons"]]:
        part = [r for r in rows if r["lesson"] == les["label"]]
        if not part:
            continue
        out += [f"## {les['label']} — {les['title']}", "",
                "| No. | Seyip | DLI romanisation | English | File | Existing audio |",
                "|---:|---|---|---|---|---|"]
        out += [f"| {r['no']} | {r['characters']} | {r['dli_romanisation']} | {r['english']} | "
                f"`{r['file']}` | {r['existing_audio']} |" for r in part]
        out.append("")
    out += ["## Questions for the speaker", "",
            "- Which Seyip variety and town do you speak (for example Taicheng, Doumen, Sun Wui)?",
            "- 該乃 / 嚀乃 / 乃乃 (this, that, which): the old course writes each with a mouth radical "
            "(口+該, 口+寧, 口+乃). Which characters, if any, would you write?",
            "- In the Lesson 4 answers the old course's characters print 有 (have) where its romanisation "
            "says mò (have not). We follow mò (冇). Is that right?",
            "- 簿 (notebook) and 枱 (table): the old course prints 部 and 抬. Which do you use?",
            "- 乜野 (what?): is this how you say it, or do you say something else?",
            "- 天早 (tomorrow): you corrected the old course's 聽早 to 天早; the lessons now use 天早.",
            ""]
    (HERE / "recording-list.md").write_text("\n".join(out), encoding="utf-8")
    print(f"{len(rows)} recordings ({words} words, {len(rows) - words} sentences); "
          f"{sum(r['existing_audio'] != 'none' for r in rows)} have a DLI clip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
