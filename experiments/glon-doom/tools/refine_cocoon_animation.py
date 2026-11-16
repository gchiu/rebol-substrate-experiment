#!/usr/bin/env python3
"""G6j.3 two: repair cropped alert/pulse frames.

The extracted pulse2/pulse3 images lost the right side of the cocoon.  Build
them from the complete pulse0/pulse1 frames so the pulse cycle retains the
closed-shell silhouette; this does not alter frame order or timing.
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "assets" / "cocoons"


def scaled(src: str, factor: float, out: str) -> None:
    im = Image.open(C / src).convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            px[x, y] = (min(255, int(r * factor)), min(255, int(g * factor)),
                        min(255, int(b * factor)), a)
    im.save(C / out)


def stretch_to_body_height(src: str, target_visible_h: int) -> None:
    """Scale an abnormally compressed hatching frame around the root base."""
    path = C / src
    im = Image.open(path).convert("RGBA")
    alpha = im.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        return
    visible_h = bbox[3] - bbox[1]
    if visible_h >= target_visible_h:
        return
    factor = target_visible_h / visible_h
    new_h = round(im.height * factor)
    scaled = im.resize((im.width, new_h), Image.LANCZOS)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.alpha_composite(scaled.crop((0, scaled.height - im.height, im.width, scaled.height)))
    out.save(path)
    print(f"stretched {src}: {visible_h}->{target_visible_h}px visible height")


def main() -> None:
    # Peak pulse from the complete bright pulse frame; fade from the dim frame.
    scaled("pulse1.png", 1.12, "pulse2.png")
    scaled("pulse0.png", 0.88, "pulse3.png")
    # hatching 1 and 3 are compressed closed-shell poses between full-height 0/2.
    stretch_to_body_height("hatch1.png", 118)
    stretch_to_body_height("hatch3.png", 118)
    print("replaced cropped pulse2/pulse3 and stabilised compressed hatching frames")


if __name__ == "__main__":
    main()
