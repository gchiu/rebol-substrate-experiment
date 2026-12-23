#!/usr/bin/env python3
"""Import approved Seyip recordings into a lesson asset set (GL-LANG-SEYIP-03).

Reads the Seyip recorder's data directory and copies every **approved** take
into a new asset directory, with a manifest that keeps the provenance and the
mapping from each recording to its queue item, list numbers and lexicon
entries. build_seyip_preview.py --recordings DIR then puts these recordings on
the matching lesson cards.

Rules:
  - only takes the speaker approved are imported; saved-but-unapproved takes
    and items still to record are listed and left out;
  - an item with an open suggested correction is held back (its recording may
    not match the text on the card) unless named in --accept-open-corrections;
  - suggested corrections are never applied: they are written to
    corrections-open.md for a person to decide and edit the course;
  - nothing in the recorder's data is changed. Original takes stay where the
    recorder keeps them (originals/), and the historical DLI clips stay in
    their private archive.

  import_seyip_recordings.py --data DIR --queue queue.json --out NEW_DIR --operator NAME
      [--only ID,ID] [--accept-open-corrections ID,ID]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--queue", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--operator", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--accept-open-corrections", default="")
    a = ap.parse_args()
    data, out = Path(a.data).expanduser(), Path(a.out).expanduser()
    if out.exists() and any(out.iterdir()):
        raise SystemExit("--out must be a new or empty directory")
    queue = json.loads(Path(a.queue).read_text(encoding="utf-8"))
    items = {i["id"]: i for i in queue["items"]}
    reg = json.loads((data / "recordings.json").read_text(encoding="utf-8"))["entries"]
    corr_path = data / "corrections.json"
    corr = json.loads(corr_path.read_text(encoding="utf-8"))["entries"] if corr_path.exists() else []
    only = {x for x in a.only.split(",") if x}
    accept = {x for x in a.accept_open_corrections.split(",") if x}
    open_by_item = {}
    for c in corr:
        if c.get("status") == "open":
            open_by_item.setdefault(c["itemId"], []).append(c)

    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    entries, held, unapproved = [], [], []
    for item_id, it in items.items():
        if only and item_id not in only:
            continue
        e = reg.get(item_id) or {}
        if e.get("status") != "approved" or not e.get("approved"):
            if e.get("status") == "saved":
                unapproved.append(item_id)
            continue
        if open_by_item.get(item_id) and item_id not in accept:
            held.append(item_id)
            continue
        take = e["approved"]
        src = data / take["file"]
        if sha256(src) != take["sha256"]:
            raise SystemExit(f"{item_id}: approved take {src} does not match its recorded SHA-256")
        rid = f"seyip-native-{item_id}-r{take['revision']}"
        shutil.copy2(src, out / f"{rid}.wav")
        entries.append({
            "resourceId": rid, "file": f"{rid}.wav", "itemId": item_id, "sha256": take["sha256"],
            "characters": it["characters"], "romanisation": it["romanisation"], "english": it["english"],
            "kind": it["kind"], "lexIds": it["lexIds"], "listNumbers": it["listNumbers"],
            "contexts": [{k: c[k] for k in ("no", "lesson", "kind", "characters", "english")} for c in it["contexts"]],
            "replacesOldRecording": it["existingAudio"],
            "durationSec": take.get("durationSec"), "sampleRate": take.get("sampleRate"),
            "peakDbfs": take.get("peakDbfs"), "rmsDbfs": take.get("rmsDbfs"),
            "provenance": {
                "source": "native-speaker", "service": "GL-LANG-SEYIP-03 Seyip recorder",
                "revision": take["revision"], "recordedBy": take["recordedBy"], "recordedAt": take["recordedAt"],
                "approvedBy": take["approvedBy"], "approvedAt": take["approvedAt"],
                "original": str(data / take["original"]), "originalSha256": take["originalSha256"],
                "importedBy": a.operator, "importedAt": stamp,
                "openCorrectionsAccepted": [c["id"] for c in open_by_item.get(item_id, [])],
            },
            "review": {"speakerApproved": True, "status": "imported-for-private-preview"},
        })
    manifest = {"schema": "glon-seyip-native-recordings", "version": 1, "queueId": queue["id"],
                "importedAt": stamp, "importedBy": a.operator, "recorderData": str(data),
                "entries": entries, "heldForOpenCorrections": held, "savedNotApproved": unapproved}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Open suggested corrections (not applied)", "",
             "Decide each one and edit the course (bundles, lexicon, recording list) by hand.", ""]
    for c in corr:
        if c.get("status") != "open":
            continue
        if c["itemId"].startswith("question:"):
            lines.append(f"- {c['id']} {c['itemId']} ({c['by']}, {c['at']}): Q: {c['question']} — A: {c['answer']}")
        else:
            sug = "; ".join(f"{k}: {c['current'][k]} → {v}" for k, v in c["suggested"].items())
            lines.append(f"- {c['id']} {c['itemId']} ({c['by']}, {c['at']}): {sug or 'no field change'}"
                         + (f" — \"{c['comment']}\"" if c.get("comment") else ""))
    (out / "corrections-open.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"imported {len(entries)} approved recordings into {out}")
    if held:
        print("held back for open corrections:", ", ".join(held))
    if unapproved:
        print("saved but not approved (left out):", ", ".join(unapproved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
