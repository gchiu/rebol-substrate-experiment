#!/usr/bin/env python3
"""Assemble the Seyip preview from Git plus the private DLI assets (GL-LANG-SEYIP-02).

Git holds the public course tree (web/), the generated English narration audio
(narration-audio/) and these tools. The historical DLI recordings are
rights-unconfirmed and are kept outside public Git; pass their private archive
with --private to include them. Without it the preview still builds, and the
cards whose audio is private show "Audio unavailable".

  build_seyip_preview.py --out DIR [--private DIR] [--write-sidecars]

  --out DIR         new directory to write the servable preview into
  --private DIR     private archive with dli-clips/manifest.json (inline DLI
                    clips), dli-clips/audio-data.js and fonts/ (optional)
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
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
WEB = HERE / "web"
NARR = HERE / "narration-audio"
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


def sidecar(bundle: Path, narr_ids: dict) -> dict:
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
            audio = narr_ids.get(text) if lang == "en" else None
            if lang == "en" and not audio:
                raise SystemExit(f"{bundle.name}: no narration audio for: {text}")
            segs.append({"lang": lang, "text": text, **({"audio": audio} if audio else {})})
        cards.append({"slide": slides, "segments": segs})
    return {"schema": "glon-narration-plan", "version": 1, "lessonId": bundle.stem,
            "bundleHash": bundle_hash(src), "cards": cards}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--private")
    ap.add_argument("--write-sidecars", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("--out must be a new or empty directory")
    shutil.copytree(WEB, out, dirs_exist_ok=True)

    narr = json.loads((NARR / "manifest.json").read_text(encoding="utf-8"))["entries"]
    narr_ids = {e["text"]: e["resourceId"] for e in narr}
    entries, clip_map = [], {}
    private = Path(a.private).expanduser() if a.private else None
    if private:
        pm = json.loads((private / "dli-clips" / "manifest.json").read_text(encoding="utf-8"))
        entries += pm["entries"]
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

    for b in sorted((out / "bundles").glob("taishanese-dli-*.glon")):
        plan = json.dumps(sidecar(b, narr_ids), ensure_ascii=False, indent=2) + "\n"
        (out / "narration" / (b.stem + ".json")).write_text(plan, encoding="utf-8")
        committed = WEB / "narration" / (b.stem + ".json")
        if a.write_sidecars:
            committed.write_text(plan, encoding="utf-8")
        elif committed.read_text(encoding="utf-8") != plan:
            raise SystemExit(f"committed sidecar {committed.name} is stale: rerun with --write-sidecars")
    shutil.copy2(out / "bundles" / "taishanese-dli-01.glon", out / "lesson.glon")
    print(f"built {out}: {len(entries)} audio entries ({'with' if private else 'without'} private DLI clips)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
