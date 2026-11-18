#!/usr/bin/env python3
"""Validate GCS-7 material recipes against the frozen GCS-6 executable."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = Path(os.environ.get("GCS6_BIN", "/mnt/d/repos/glon-worktrees/glon-gcs6-openktg/experiments/glon-gcs6-openktg/build/glon-gcs6"))
GLON_ROOT = os.environ.get("GLON_ROOT", "/mnt/d/repos/glon-worktrees/glon-gcs6-openktg")
EXPECTED = {
    "glon_raylib_host.c": "44ecc63ceb95788dad61855a11aa8edddffcf8f9b871560531a480525593e295",
    "oktg_adapter.cpp": "abe7840dc438e11a38a074782a3076e91c30c08344a103ac87c1b96ea7f3027f",
    "host-components.glon": "7f9c5db28ae868be273ccd5095ac5ce055bacdf1b3aa41ec1bc27a7f90c00030",
}
G6 = Path(GLON_ROOT) / "experiments/glon-gcs6-openktg"

def run(args):
    e = os.environ.copy(); e["GLON_ROOT"] = GLON_ROOT
    return subprocess.run(args, cwd=ROOT, env=e, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=120)

def check_engine():
    if not BIN.exists():
        raise SystemExit(f"missing frozen executable {BIN}")
    h = hashlib.sha256(BIN.read_bytes()).hexdigest()
    assert h == "d0c02a0f6e60478089fdf703b0bf7729962e661c5ce6e49839f2c36181de805d", h
    for name, expected in EXPECTED.items():
        actual = hashlib.sha256((G6 / name).read_bytes()).hexdigest()
        assert actual == expected, (name, actual)
    graph = G6 / "third_party/openktg/gentexture.cpp"
    assert hashlib.sha256(graph.read_bytes()).hexdigest() == "7654adfe27a9306baa9f2c807374976eb31035eeedbcafe2b3783da1f1ee76fc"
    print("PASS frozen engine hashes")

def main():
    check_engine()
    catalogue = json.loads((ROOT / "materials/catalogue.json").read_text())
    assert len(catalogue["materials"]) == 8
    for m in catalogue["materials"]:
        rid = m["id"]
        recipe = ROOT / "materials" / rid / "recipe.gcs"
        p = run([str(BIN), "--oktg-test", str(recipe)])
        assert p.returncode == 0, (rid, p.stdout)
        assert "repeated=identical" in p.stdout, (rid, p.stdout)
        assert "OKTG PASSED" in p.stdout, (rid, p.stdout)
        assert f"graph={m['graph']} hash={m['expected_hash']}" in p.stdout, (rid, p.stdout)
        assert f"graph={m['graph']}-normal hash={m['normal_hash']}" in p.stdout, (rid, p.stdout)
        assert m["peak_intermediate_bytes"] <= 8 * 1024 * 1024
        assert m["retained_bytes"] <= 2 * 1024 * 1024
        q = run([str(BIN), "--scene-test", str(recipe)])
        assert q.returncode == 0 and "PASSED" in q.stdout, (rid, q.stdout)
        print(f"PASS {rid} hash={m['expected_hash']} normal={m['normal_hash']} peak={m['peak_intermediate_bytes']}")
    for scene in ["clean", "worn", "ai-authored", "ai-session"]:
        p = run([str(BIN), "--scene-test", str(ROOT / "scenes" / f"{scene}.gcs")])
        assert p.returncode == 0 and "PASSED" in p.stdout, (scene, p.stdout)
        assert "loader=43316->43316" in p.stdout, (scene, p.stdout)
        print(f"PASS scene {scene}")
    print("GCS-7 library tests PASSED")

if __name__ == "__main__":
    main()
