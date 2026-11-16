#!/usr/bin/env python3
"""Regenerate cocoon_sprites.h from assets/cocoons/*.png."""
from pathlib import Path
from PIL import Image
import argparse
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "cocoons"
HEADER = ROOT / "cocoon_sprites.h"
ORDER = [
    "dormant", "pulse0", "pulse1", "pulse2", "pulse3",
    "hatch0", "hatch1", "hatch2", "hatch3", "hatch4", "hatch5", "hatch6", "hatch7",
    "hatched", "collapse0", "collapse1", "collapse2",
]
HEAD = """/* G6j.1 collapse + G6j.2 corrected HATCHED frame; G6j.3 artwork refinement: 128x128 ARGB, extracted from cocoons.png. */
#ifndef COCOON_SPRITES_H
#define COCOON_SPRITES_H
#include <stdint.h>
#define COCOON_FRAME_W 128
#define COCOON_FRAME_H 128
#define COCOON_FRAME_COUNT 17
#define COCOON_DORMANT 0
#define COCOON_PULSE_BASE 1
#define COCOON_HATCH_BASE 5
#define COCOON_HATCHED 13
#define COCOON_COLLAPSE_BASE 14
#define COCOON_COLLAPSE_LAST 16
static const uint32_t cocoon_pixels[COCOON_FRAME_COUNT][COCOON_FRAME_W*COCOON_FRAME_H] = {
"""


def generated() -> str:
    out = [HEAD]
    for name in ORDER:
        im = Image.open(ASSETS / f"{name}.png").convert("RGBA")
        if im.size != (128, 128):
            raise SystemExit(f"{name}: expected 128x128, got {im.size}")
        vals = [f"{(a << 24) | (r << 16) | (g << 8) | b:08x}u" for r, g, b, a in im.getdata()]
        out.append("{\n")
        for i in range(0, len(vals), 12):
            out.append(",".join("0x" + v for v in vals[i:i + 12]) + ("," if i + 12 < len(vals) else "") + "\n")
        out.append("},\n")
    out.append("};\n#endif\n")
    return "".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = generated()
    if a.check:
        ok = HEADER.read_text() == text
        print("cocoon_sprites.h: " + ("OK" if ok else "STALE"))
        return 0 if ok else 1
    HEADER.write_text(text)
    print(f"wrote {HEADER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
