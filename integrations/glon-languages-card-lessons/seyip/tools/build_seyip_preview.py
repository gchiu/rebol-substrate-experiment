#!/usr/bin/env python3
"""Assemble the Seyip preview from Git plus the private DLI assets (GL-LANG-SEYIP-02).

Git holds the public course tree (web/), the generated English narration audio
(narration-audio/) and these tools. The historical DLI recordings are
rights-unconfirmed and are kept outside public Git; pass their private archive
with --private to include them. Without it the preview still builds, and the
cards whose audio is private show "Audio unavailable".

  build_seyip_preview.py --out DIR [--private DIR] [--recordings DIR] [--write-sidecars]

  --out DIR         new directory to write the servable preview into
  --private DIR     private archive with dli-clips/manifest.json (inline DLI
                    clips), dli-clips/audio-data.js and fonts/ (optional)
  --recordings DIR  approved native recordings from import_seyip_recordings.py
                    (GL-LANG-SEYIP-03). Each one replaces the card audio for
                    its characters (including an old DLI clip) and drops the
                    card's "Audio unavailable" note, in the built copy only
  --write-sidecars  also write the narration sidecars back into web/narration/
                    (they are committed; the build checks they match)

What it writes into --out:
  - a copy of web/;
  - audio/manifest.json: the DLI clip entries (if --private) and one entry per
    English narration segment, all as inline data: URLs, because media
    requests under the preview's Basic-auth prefix must not trigger prompts;
  - narration/<lesson>.json: the narration sidecar for each bundle, tied to
    the bundle by the student player's FNV-1a bundle hash;
  - lesson.glon: Lesson 1's bundle, at the path the original sample used.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
WEB = HERE / "web"
NARR = HERE / "narration-audio"
AUDIO_CARD = re.compile(r'^(\s*)(introduce|recall|build|listen)\b(.*)$')
PUNCT = re.compile(r"[\s,.;:!?，。！？；：、—–()\[\]「」『』…“”‘’\"']")
CARD = re.compile(r'^\s*(introduce|recall|build|listen|explain|character|review)\b')
NARRATE = re.compile(r'^\s*narrate\s+\[([^\]]*)\]\s*$')
SEG = re.compile(r'"((?:[^"\\]|\\.)*)"')


def bundle_hash(text: str) -> str:
    """student/app.js bundleHash: FNV-1a over UTF-16 code units."""
    h = 2166136261
    units = text.encode("utf-16-le")
    for i in range(0, len(units), 2):
        h ^= units[i] | (units[i + 1] << 8)
        h = (h * 16777619) & 0xFFFFFFFF
    return "%08x" % h


def unesc(s: str) -> str:
    return s.replace('\\"', '"').replace("\\\\", "\\")


def sidecar(bundle: Path, narr_ids: dict, target_ids: dict | None = None) -> dict:
    """Narration plan for one bundle. English segments get their Kokoro audio.
    Target-language segments (GL-LANG-SEYIP-04) get a real recording of the
    same characters from target_ids (native first, else the DLI clip); with
    none they stay without audio and the player leaves them out. Seyip is
    never synthesised."""
    src = bundle.read_text(encoding="utf-8")
    slides, cards = 0, []
    for line in src.splitlines():
        if CARD.match(line):
            slides += 1
            continue
        m = NARRATE.match(line)
        if not m:
            continue
        if slides == 0:
            raise SystemExit(f"{bundle.name}: narrate before any card")
        segs = []
        for raw in SEG.findall(m.group(1)):
            lang, _, text = unesc(raw).partition(":")
            lang, text = lang.strip(), text.strip()
            audio = narr_ids.get(text) if lang == "en" else (target_ids or {}).get(norm_chars(text))
            if lang == "en" and not audio:
                raise SystemExit(f"{bundle.name}: no narration audio for: {text}")
            segs.append({"lang": lang, "text": text, **({"audio": audio} if audio else {})})
        cards.append({"slide": slides, "segments": segs})
    return {"schema": "glon-narration-plan", "version": 1, "lessonId": bundle.stem,
            "bundleHash": bundle_hash(src), "cards": cards}


def norm_chars(s: str) -> str:
    return PUNCT.sub("", s or "")


def apply_recordings(src: str, by_chars: dict) -> tuple[str, int]:
    """Point each card whose target text has a native recording at it."""
    out, n = [], 0
    for line in src.splitlines(keepends=True):
        m = AUDIO_CARD.match(line)
        if not m:
            out.append(line)
            continue
        kind, rest = m.group(2), m.group(3)
        strs = SEG.findall(rest.partition("]")[2] if kind == "build" else rest)
        target = strs[1] if kind == "recall" else strs[0]
        rid = by_chars.get(norm_chars(unesc(target)))
        if not rid:
            out.append(line)
            continue
        cut = line.rfind('"' + strs[-1] + '"')
        line = line[:cut] + '"' + rid + '"' + line[cut + len(strs[-1]) + 2:]
        line = line.replace(". Audio unavailable", "").replace(" Audio unavailable", "")
        out.append(line)
        n += 1
    return "".join(out), n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--private")
    ap.add_argument("--recordings")
    ap.add_argument("--write-sidecars", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("--out must be a new or empty directory")
    shutil.copytree(WEB, out, dirs_exist_ok=True)

    narr = json.loads((NARR / "manifest.json").read_text(encoding="utf-8"))["entries"]
    narr_ids = {e["text"]: e["resourceId"] for e in narr}
    entries, clip_map = [], {}
    target_ids = {}  # characters -> recording, for target-language narration segments
    private = Path(a.private).expanduser() if a.private else None
    if private:
        pm = json.loads((private / "dli-clips" / "manifest.json").read_text(encoding="utf-8"))
        entries += pm["entries"]
        for e in pm["entries"]:
            target_ids.setdefault(norm_chars(e.get("text", "")), e["resourceId"])
        shutil.copy2(private / "dli-clips" / "audio-data.js", out / "evaluation" / "audio-data.js")
        font = private / "fonts" / "VF-Canto-Large_monochrome.ttf"
        if font.exists():
            shutil.copy2(font, out / "fonts" / font.name)
    else:
        (out / "evaluation" / "audio-data.js").write_text("window.TAISHANESE_CLIPS = {};\n")
    for e in narr:
        data = base64.b64encode((NARR / e["file"]).read_bytes()).decode("ascii")
        # no generatedAt/revision: host.js would append ?v= and corrupt a data: URL
        entries.append({k: v for k, v in e.items() if k != "file"} |
                       {"url": "data:audio/mpeg;base64," + data, "kind": "narration"})
    by_chars, native = {}, []
    if a.recordings:
        rdir = Path(a.recordings).expanduser()
        native = json.loads((rdir / "manifest.json").read_text(encoding="utf-8"))["entries"]
        lex_path = out / "lexicon.json"
        lex = json.loads(lex_path.read_text(encoding="utf-8"))
        words = {w["id"]: w for w in lex["words"]}
        for e in native:
            wav = (rdir / e["file"]).read_bytes()
            if hashlib.sha256(wav).hexdigest() != e["sha256"]:
                raise SystemExit(f"{e['file']}: SHA-256 does not match the import manifest")
            entries.append({"resourceId": e["resourceId"], "url": "data:audio/wav;base64," + base64.b64encode(wav).decode("ascii"),
                            "kind": "native-recording", "source": "native-speaker", "text": e["characters"],
                            "romanisation": e["romanisation"], "durationSec": e["durationSec"], "sha256": e["sha256"],
                            "itemId": e["itemId"], "provenance": e["provenance"]})
            for c in [e["characters"]] + [x["characters"] for x in e["contexts"]]:
                by_chars[norm_chars(c)] = e["resourceId"]
                target_ids[norm_chars(c)] = e["resourceId"]  # native recordings take priority
            for lid in e["lexIds"]:
                w = words.get(lid)
                if w:
                    w["audioReplaced"] = w.get("audio", "")
                    w["audio"] = e["resourceId"]
                    w["audioSource"] = "native-speaker"
        lex_path.write_text(json.dumps(lex, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "glon-audio-manifest", "version": 1, "generatedAt": "2026-12-23T00:00:00Z",
        "generator": {"tool": "integrations/glon-languages-card-lessons/seyip/tools/build_seyip_preview.py",
                      "provider": "historical DLI recordings (private archive) and offline Kokoro English narration",
                      "delivery": "inline data: URLs to avoid protected media-element requests"},
        "attribution": ("Chinese-Cantonese (Toishan) Basic Course, U.S. Army Language School / Defense Language "
                        "Institute, 1962. Historical DLI Taishanese; exact speaker locality unconfirmed. "
                        "No sale; no claim of authorship.") if private else "",
        "entries": entries,
    }
    (out / "audio" / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    cards_with_native = 0
    for b in sorted((out / "bundles").glob("taishanese-dli-*.glon")):
        plan = json.dumps(sidecar(b, narr_ids), ensure_ascii=False, indent=2) + "\n"
        committed = WEB / "narration" / (b.stem + ".json")
        if a.write_sidecars:
            committed.write_text(plan, encoding="utf-8")
        elif committed.read_text(encoding="utf-8") != plan:
            raise SystemExit(f"committed sidecar {committed.name} is stale: rerun with --write-sidecars")
        if by_chars:
            text, n = apply_recordings(b.read_text(encoding="utf-8"), by_chars)
            b.write_text(text, encoding="utf-8")
            cards_with_native += n
        plan = json.dumps(sidecar(b, narr_ids, target_ids), ensure_ascii=False, indent=2) + "\n"
        (out / "narration" / (b.stem + ".json")).write_text(plan, encoding="utf-8")
    shutil.copy2(out / "bundles" / "taishanese-dli-01.glon", out / "lesson.glon")
    print(f"built {out}: {len(entries)} audio entries ({'with' if private else 'without'} private DLI clips"
          + (f"; {len(native)} native recordings on {cards_with_native} cards" if a.recordings else "") + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
