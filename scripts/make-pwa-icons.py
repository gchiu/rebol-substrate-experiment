#!/usr/bin/env python3
"""Generate the Glon Worlds PWA PNG icons (no third-party dependencies).

Draws a blocky "G" in the interface accent colour on the interface background.
Writes:
  web/icons/icon-192.png       192x192, normal icon
  web/icons/icon-512.png       512x512, normal icon
  web/icons/maskable-512.png   512x512, maskable (extra safe-zone padding)
"""
import pathlib
import struct
import zlib

BG = (0x10, 0x16, 0x1D)
FG = (0x8F, 0xD3, 0xFF)
GLYPH = (
    "01110",
    "10001",
    "10000",
    "10111",
    "10001",
    "10001",
    "01110",
)


def chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path: pathlib.Path, size: int, margin: float) -> None:
    rows = []
    span = size * (1.0 - 2.0 * margin)
    cell = max(1, int(span / 7))
    gw = cell * 5
    gh = cell * 7
    x0 = (size - gw) // 2
    y0 = (size - gh) // 2
    bg = bytes(BG)
    fg = bytes(FG)
    for y in range(size):
        row = bytearray(b"\x00")
        gy = (y - y0) // cell if y0 <= y < y0 + gh else -1
        for x in range(size):
            gx = (x - x0) // cell if x0 <= x < x0 + gw else -1
            on = (gy >= 0 and gx >= 0 and GLYPH[gy][gx] == "1")
            row += fg if on else bg
        rows.append(bytes(row))
    data = zlib.compress(b"".join(rows), 9)
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", data) + chunk(b"IEND", b""))
    path.write_bytes(png)


def main() -> None:
    out = pathlib.Path(__file__).resolve().parents[1] / "examples" / "glon-worlds-g3b" / "web" / "icons"
    out.mkdir(parents=True, exist_ok=True)
    write_png(out / "icon-192.png", 192, 0.14)
    write_png(out / "icon-512.png", 512, 0.14)
    write_png(out / "maskable-512.png", 512, 0.24)
    for p in sorted(out.glob("*.png")):
        print(p, p.stat().st_size)


if __name__ == "__main__":
    main()
