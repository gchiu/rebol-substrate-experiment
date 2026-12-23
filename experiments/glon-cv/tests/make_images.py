#!/usr/bin/env python3
"""make_images.py DIR -- the test images, original to this experiment: each as
an ASCII PGM (what Glon reads) and the same grey values as a PNG (what the
source pane and RedCV load).  No image library is needed."""
import math, os, struct, sys, zlib


def save(d, name, w, h, px):
    with open(os.path.join(d, name + '.pgm'), 'w') as f:
        f.write('P2\n# Glon CV test image\n%d %d\n255\n' % (w, h))
        for y in range(h):
            f.write(' '.join(map(str, px[y * w:y * w + w])) + '\n')
    raw = b''.join(b'\0' + bytes(v for v in px[y * w:y * w + w] for _ in range(3)) for y in range(h))
    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    with open(os.path.join(d, name + '.png'), 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def image(w, h, inside, seed=7):
    px, r = [], seed
    for y in range(h):
        for x in range(w):
            r = (r * 1103515245 + 12345) & 0x7fffffff
            px.append((40 if inside(x, y) else 200) + (r >> 16) % 40)
    return px


def leaf(cx, cy, r):
    def f(x, y):
        a = math.atan2(y - cy, x - cx)
        return math.hypot(x - cx, y - cy) < r * (0.72 + 0.2 * math.sin(5 * a) + 0.06 * math.sin(11 * a))
    return f


if __name__ == '__main__':
    d = sys.argv[1]
    save(d, 'leaf', 256, 256, image(256, 256, leaf(128, 124, 108)))
    save(d, 'square', 256, 256, image(256, 256, lambda x, y: 60 <= x < 190 and 70 <= y < 200))
    save(d, 'small', 64, 64, image(64, 64, leaf(31, 32, 27)))
    save(d, 'wide', 96, 48, image(96, 48, leaf(47, 23, 20)))
