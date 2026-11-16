#!/usr/bin/env python3
"""G6j.3 cocoon artwork refinement.

This is a one-shot artwork tool, not a runtime asset generator. It:
  * lifts the dark right petal in hatch7 with local tonal and edge highlights;
  * adds subtle organic connective tissue between the cocoon body and the
    existing lower root clusters.
It does not change alpha silhouettes of the right petal or cocoon positions.
Run it once on the G6j.2-refined PNGs, then regenerate cocoon_sprites.h.
"""
from pathlib import Path
from PIL import Image, ImageDraw
import math

ROOT = Path(__file__).resolve().parents[1]
COCOONS = ROOT / "assets" / "cocoons"

BODY_FRAMES = ["dormant", "pulse0", "pulse1", "pulse2", "pulse3"] + [
    f"hatch{i}" for i in range(8)
] + ["hatched"]


def refine_right_petal(im: Image.Image) -> None:
    """Local highlight on hatch7's right petal; alpha is unchanged."""
    px = im.load()
    for y in range(24, 105):
        for x in range(64, 123):
            r, g, b, a = px[x, y]
            if a <= 80:
                continue
            # Interior tonal lift on the dark right petal only.
            factor = 1.10 + 0.08 * (1.0 - (x - 64) / 59.0)
            nr = min(255, int(r * factor + 5))
            ng = min(255, int(g * factor + 3))
            nb = min(255, int(b * factor + 2))
            # Broken, warm edge light where the petal meets transparency.
            edge = False
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < 128 and 0 <= ny < 128 and px[nx, ny][3] < 40:
                    edge = True
                    break
            if edge:
                nr = min(255, nr + 18)
                ng = min(255, ng + 11)
                nb = min(255, nb + 7)
            px[x, y] = (nr, ng, nb, a)


def add_base_tissue(im: Image.Image) -> None:
    """Add sparse warm strands from lower body to existing root clusters."""
    draw = ImageDraw.Draw(im, "RGBA")
    roots = [(28, 121), (42, 124), (64, 126), (84, 124), (99, 121)]
    for i, (tx, ty) in enumerate(roots):
        for t in range(25):
            u = t / 24.0
            x = 64.0 + (tx - 64.0) * u
            y = 105.0 + (ty - 105.0) * u
            x += math.sin(u * math.pi * (2.0 + i)) * 1.8 * u
            draw.line((x, y, x + 0.5, y + 1.0), fill=(88, 53, 40, 105), width=1)
    # A short central bridge keeps the body and root mass visually continuous.
    draw.line((64, 104, 64, 118), fill=(92, 55, 42, 120), width=1)


def main() -> None:
    right = Image.open(COCOONS / "hatch7.png").convert("RGBA")
    refine_right_petal(right)
    right.save(COCOONS / "hatch7.png")

    for name in BODY_FRAMES:
        p = COCOONS / f"{name}.png"
        im = Image.open(p).convert("RGBA")
        add_base_tissue(im)
        im.save(p)
    print("refined hatch7 right petal and body/root continuity")


if __name__ == "__main__":
    main()
