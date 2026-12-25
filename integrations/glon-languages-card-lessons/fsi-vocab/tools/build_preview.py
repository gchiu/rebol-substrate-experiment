#!/usr/bin/env python3
"""Assemble a servable preview tree: the existing Cantonese preview plus the
vocabulary-first FSI overlay.

  build_preview.py --base BASE_WEB --out NEW_DIR --build-id ID [--recordings PATH]

BASE_WEB is the vocabulary-01 preview (/var/tmp/glon-fsi-vocab-01-preview); it is
read, never written. NEW_DIR must not exist. The overlay adds, and never replaces:
  - bundles/<lesson>.glon and empty prompt-roles/<lesson>.json;
  - lexicon words (only ids the base does not have) and lesson token alignments;
  - the units, inserted in main-1 after unit-numbers-counting;
  - the Kokoro English narration MP3s and their manifest entries;
  - narration/<lesson>.json sidecars: English segments get their Kokoro clip,
    Cantonese segments the card's own recording, or are dropped when it has none;
  - characters/data/*.json for characters the base lacks.
The build id replaces the base build id in the versioned shell files so the
service worker fetches the new lessons.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsivocab  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
OVERLAY = HERE / "overlay"
NARR = HERE / "narration-audio"
CARD = re.compile(r'^\s*(introduce|recall|build|listen|explain|character|review)\b(.*)$')
NARRATE = re.compile(r'^\s*narrate\s+\[(.*)\]\s*$')
SEG = re.compile(r'"((?:[^"\\]|\\.)*)"')
SHELL = ["index.html", "evaluation/index.html", "version.js", "preview.html", "sw.js", "student/index.html"]
SKIP = re.compile(r"^(Caddyfile.*|.*\.caddy|deploy-meta\.json)$")


def unesc(s: str) -> str:
    return s.replace('\\"', '"').replace("\\\\", "\\")


def card_audio(kind: str, rest: str) -> str:
    strs = SEG.findall(rest.partition("]")[2] if kind == "build" else rest)
    if kind in ("introduce", "recall", "build"):
        return unesc(strs[-1]) if strs else ""
    if kind == "listen":
        return unesc(strs[2]) if len(strs) > 2 else ""
    return ""


def sidecar(lesson: str, src: str, narr_ids: dict, man: dict, lex: dict, goals) -> dict:
    slides, cards, audio = 0, [], ""
    for line in src.splitlines():
        m = CARD.match(line)
        if m:
            slides += 1
            audio = card_audio(m.group(1), m.group(2))
            if audio not in man:  # a lexicon id: resolve as the player does
                w = lex.get(audio)
                audio = w.get("audio", "") if w and w.get("audio") in man else ""
            continue
        m = NARRATE.match(line)
        if not m:
            continue
        segs = []
        for raw in SEG.findall(m.group(1)):
            lang, _, text = unesc(raw).partition(":")
            if lang == "en":
                segs.append({"lang": "en", "text": text, "audio": narr_ids[text]})
            elif audio:
                segs.append({"lang": lang, "text": text, "audio": audio})
        cards.append({"slide": slides, "segments": segs})
    return {"schema": "glon-narration-plan", "version": 1, "lessonId": lesson,
            "bundleHash": fsivocab.bundle_hash(src), "goals": goals, "cards": cards}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--build-id", required=True)
    a = ap.parse_args()
    base, out = Path(a.base), Path(a.out)
    if out.exists():
        raise SystemExit("--out must not exist")
    shutil.copytree(base, out, symlinks=True,
                    ignore=lambda d, names: [n for n in names if SKIP.match(n) and Path(d) == base])

    lex_path = out / "lexicon.json"
    lex = json.loads(lex_path.read_text(encoding="utf-8"))
    ov = json.loads((OVERLAY / "lexicon-overlay.json").read_text(encoding="utf-8"))
    have = {w["id"] for w in lex["words"]}
    added = [w for w in ov["words"] if w["id"] not in have]
    lex["words"].extend(added)
    clash = [k for k in ov["lessons"] if k in lex["lessons"]]
    if clash:
        raise SystemExit(f"lesson ids already in the base lexicon: {clash}")
    lex["lessons"].update(ov["lessons"])
    lex.setdefault("stats", {})["words"] = len(lex["words"])
    lex["stats"]["lessons"] = len(lex["lessons"])
    lex_path.write_text(json.dumps(lex, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    man_path = out / "audio" / "manifest.json"
    manifest = json.loads(man_path.read_text(encoding="utf-8"))
    narr = json.loads((NARR / "manifest.json").read_text(encoding="utf-8"))["entries"]
    ids = {e["resourceId"] for e in manifest["entries"]}
    for e in narr:
        if e["resourceId"] in ids:
            raise SystemExit(f"narration id clash {e['resourceId']}")
        shutil.copy2(NARR / e["file"], out / "audio" / e["file"])
        manifest["entries"].append({k: v for k, v in e.items() if k != "file"} |
                                   {"file": e["file"], "url": "audio/" + e["file"], "revision": e["sha256"][:12],
                                    "approved": False})
    man_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    man = {e["resourceId"]: e for e in manifest["entries"]}
    narr_ids = {e["text"]: e["resourceId"] for e in narr}
    words = {w["id"]: w for w in lex["words"]}

    cur_path = out / "student" / "curriculum.json"
    cur = json.loads(cur_path.read_text(encoding="utf-8"))
    cov = json.loads((OVERLAY / "curriculum-overlay.json").read_text(encoding="utf-8"))
    units = [u for u in cur["units"] if u["id"] not in {x["id"] for x in cov["units"]}]
    at = next(i for i, u in enumerate(units) if u["id"] == cov["insertAfter"]) + 1
    goals = {}
    for u in cov["units"]:
        lessons = []
        for l in u["lessons"]:
            goals[l["id"]] = l["goals"]
            lessons.append({k: v for k, v in l.items() if k != "goals"})
        units.insert(at, u | {"lessons": lessons})
        at += 1
    # FSI chapter units in chapter order within the slots they hold: the existing FSI 16
    # unit must come after FSI 15 and before FSI 17, and FSI 25-30 stay where they are.
    fsi = re.compile(r"^unit-fsi-original-(\d\d)$")
    slots = [i for i, u in enumerate(units) if fsi.match(u["id"])]
    ordered = sorted((units[i] for i in slots), key=lambda u: int(fsi.match(u["id"]).group(1)))
    for i, u in zip(slots, ordered):
        if u.get("mainUnitId") != units[i].get("mainUnitId"):
            raise SystemExit(f"ordering {u['id']} would move it out of {u.get('mainUnitId')}")
        units[i] = u
    # unit numbers are positions within the main unit (display only; progress is keyed by
    # lesson id): renumber the main units that received new units, so FSI 16 shows as 16
    for main in {u["mainUnitId"] for u in cov["units"]}:
        for n, u in enumerate((u for u in units if u.get("mainUnitId") == main), 1):
            u["number"] = n
    for x in cov.get("extend", []):
        unit = next(u for u in units if u["id"] == x["unitId"])
        have = {l["id"] for l in unit["lessons"]}
        clash = [l["id"] for l in x["lessons"] if l["id"] in have]
        if clash:
            raise SystemExit(f"{x['unitId']} already has {clash}")
        for l in x["lessons"]:
            goals[l["id"]] = l["goals"]
            unit["lessons"].append({k: v for k, v in l.items() if k != "goals"})
    cur["units"] = units
    cur_path.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    n_b = 0
    for b in sorted((OVERLAY / "bundles").glob("*.glon")):
        src = b.read_text(encoding="utf-8")
        shutil.copy2(b, out / "bundles" / b.name)
        plan = sidecar(b.stem, src, narr_ids, man, words, goals.get(b.stem))
        (out / "narration" / (b.stem + ".json")).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
                                                            encoding="utf-8")
        roles = out / "prompt-roles" / (b.stem + ".json")
        if not roles.exists():
            roles.write_text(json.dumps({"schema": "glon-prompt-roles", "version": 1, "lessonId": b.stem,
                                         "cards": []}) + "\n", encoding="utf-8")
        n_b += 1
    n_c = 0
    for f in sorted((OVERLAY / "characters" / "data").glob("*.json")) if (OVERLAY / "characters").exists() else []:
        dst = out / "characters" / "data" / f.name
        if not dst.exists():
            shutil.copy2(f, dst)
            n_c += 1

    old = re.search(r'__GLON_BUILD__ = "([^"]+)"', (out / "version.js").read_text()).group(1)
    for rel in SHELL:
        p = out / rel
        if p.exists():
            p.write_text(p.read_text(encoding="utf-8").replace(old, a.build_id), encoding="utf-8")
    meta = {"status": "candidate", "courseReleaseId": a.build_id, "basedOn": old,
            "content": "GL-LANG-CANTONESE-FSI-VOCAB vocabulary-first FSI lessons (provisional)"}
    (out / "deploy-meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"built {out}: {n_b} lessons, {len(added)} lexicon entries, {len(narr)} narration clips, "
          f"{n_c} character files; build {old} -> {a.build_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
