#!/usr/bin/env python3
"""Validate the G6L observation-window texture conversion and source pack."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parent.parent
space = root / "assets" / "space"
expected = {
    "planet.rgb": (512, 256),
    "space-wide.rgb": (768, 256),
    "space-dust.rgb": (768, 256),
}
fails = 0
for name, (w, h) in expected.items():
    p = space / name
    if not p.exists():
        print(f"FAIL missing {p}")
        fails += 1
        continue
    size = p.stat().st_size
    want = w * h * 3
    if size != want:
        print(f"FAIL {name}: {size} bytes, expected {want}")
        fails += 1
    else:
        print(f"PASS {name} {w}x{h}")
for name in ("space-wide.jpg", "nebula.jpg", "planet.jpg", "deep-field.jpg"):
    p = space / "source" / name
    if not p.exists():
        print(f"FAIL missing source {p}")
        fails += 1
    else:
        print(f"PASS source {name}")
print("check-space-assets: " + ("FAILED" if fails else "PASSED"))
sys.exit(1 if fails else 0)
