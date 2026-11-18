#!/usr/bin/env python3
"""Measure frozen-engine results and update material metadata/catalogue."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAT = ROOT / "materials"
BIN = Path("/mnt/d/repos/glon-worktrees/glon-gcs6-openktg/experiments/glon-gcs6-openktg/build/glon-gcs6")

def parse(path):
    text = path.read_text()
    meta = {}
    m = re.search(r"OKTG graph=(\S+) hash=([0-9a-f]+) bytes=(\d+) peak=(\d+) scratch=(\d+)", text)
    if m:
        meta["expected_hash"] = m.group(2)
        meta["retained_bytes"] = int(m.group(3))
        meta["peak_intermediate_bytes"] = int(m.group(4))
        meta["operator_scratch_bytes"] = int(m.group(5))
    m = re.search(r"OKTG graph=(\S+-normal) hash=([0-9a-f]+)", text)
    if m:
        meta["normal_hash"] = m.group(2)
    m = re.search(r"generation_ms=([\d.]+)", text)
    if m:
        meta["generation_ms"] = float(m.group(1))
    return meta

def main():
    catalogue = {"schema": 1, "backend": "openktg",
                 "backend_version": "8c8f82c2ae01133370e649bbc05916e7aceecadd",
                 "materials": []}
    for d in sorted(MAT.iterdir()):
        if not d.is_dir() or not (d / "metadata.json").exists():
            continue
        meta = json.loads((d / "metadata.json").read_text())
        measured = parse(d / "test.txt")
        meta.update(measured)
        meta["recipe_size_bytes"] = (d / "recipe.gcs").stat().st_size
        meta["adjustable"] = {
            "repeat": {"default": meta["repeat"], "min": 0.5, "max": 8.0,
                       "note": "runtime material scale; graph node parameters are recipe edits"},
        }
        meta["approved"] = True
        meta["quality_status"] = "approved with documented translation limitations"
        (d / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
        catalogue["materials"].append(meta)
    (MAT / "catalogue.json").write_text(json.dumps(catalogue, indent=2) + "\n")
    print("updated", len(catalogue["materials"]), "metadata entries")

if __name__ == "__main__":
    main()
