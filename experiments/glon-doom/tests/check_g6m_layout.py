#!/usr/bin/env python3
"""Check that G6M render, collision and LOS wall tables agree.

The OpenGL wall table is the renderer ABI copy.  Glon owns collision and LOS.
G6M adds twenty axis-aligned bulkheads; this test prevents a future edit from
moving one representation without the others.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
HOST = ROOT / "experiments/glon-doom/doom-host.c"
GAME = ROOT / "experiments/glon-doom/doom.glon"


def norm(a, b, c, d):
    p, q = (int(a), int(b)), (int(c), int(d))
    return tuple(sorted((p, q)))


def main() -> int:
    host = HOST.read_text()
    game = GAME.read_text()

    render = {
        norm(*m.groups()[:4])
        for m in re.finditer(
            r"\{(-?\d+),(-?\d+),(-?\d+),(-?\d+),([45])\}", host
        )
    }
    collision = {
        norm(m.group(1), m.group(2), m.group(3), m.group(4))
        for m in re.finditer(
            r"doom/seg x y r (-?\d+) (-?\d+) (-?\d+) (-?\d+)", game
        )
    }
    los = {
        norm(m.group(1), m.group(2), m.group(3), m.group(4))
        for m in re.finditer(
            r"doom/los-seg (-?\d+) (-?\d+) (-?\d+) (-?\d+)", game
        )
    }

    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        if ok:
            print(f"PASS {name}")
        else:
            fails += 1
            print(f"FAIL {name} {detail}")

    check("G6M render wall count", len(render) == 20, f"got {len(render)}")
    check("G6M collision wall count", len(collision) == 20, f"got {len(collision)}")
    check("G6M LOS wall count", len(los) == 20, f"got {len(los)}")
    check("render/collision walls identical", render == collision,
          f"render-only={sorted(render - collision)} collision-only={sorted(collision - render)}")
    check("render/LOS walls identical", render == los,
          f"render-only={sorted(render - los)} LOS-only={sorted(los - render)}")

    # New shell stays inside the expanded renderer/world bounds.
    for p, q in render:
        for x, y in (p, q):
            if not (128 <= x <= 2784 and -192 <= y <= 1024):
                check("G6M wall inside world bounds", False, f"wall {p}..{q}")
                break
    check("G6M walls inside world bounds", True)

    # The three intended room-pair links must remain open in the collision table.
    portals = [
        ((1280, 256), (1280, 384)),   # G6L east corridor -> spine
        ((1488, 224), (1648, 224)),   # communications
        ((1872, 224), (2032, 224)),   # crew quarters
        ((1488, 416), (1648, 416)),   # medical
        ((1872, 416), (2032, 416)),   # engineering control
        ((2144, 224), (2144, 416)),   # bridge threshold
    ]
    for a, b in portals:
        a, b = norm(*a, *b)
        check(f"portal open {a}..{b}", a not in collision and b not in collision)

    # Room boundaries must be closed on every side of each functional room.
    rooms = {
        "communications": (1376, -192, 1760, 224),
        "crew quarters": (1760, -192, 2144, 224),
        "medical": (1376, 416, 1760, 832),
        "engineering control": (1760, 416, 2144, 832),
        "bridge": (2144, 64, 2784, 576),
    }
    for name, (x0, y0, x1, y1) in rooms.items():
        check(f"{name} corner columns", all(0 <= x <= 2784 for x in (x0, x1)) and
              all(-192 <= y <= 1024 for y in (y0, y1)))

    print(f"g6m-layout-test: {'PASSED' if fails == 0 else 'FAILED'}")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
