"""Find facial landmarks in a photograph, for the Glon measurements.

External component: the two networks inside Google's face_landmarker.task
(MediaPipe, Apache 2.0), run by LiteRT. This file only prepares their input and
turns their output into image coordinates. It measures nothing.

    python detect.py PHOTO [-o PHOTO.marks] [--model face_landmarker.task]
"""
import argparse, io, os, sys, zipfile
import numpy as np
from PIL import Image, ImageOps

MODEL = os.environ.get('GLON_FACE_MODEL', 'face_landmarker.task')
# name, point of the 478-point mesh. "right" is the subject's right.
POINTS = [
    ('right-outer-eye', 33), ('right-inner-eye', 133),
    ('left-inner-eye', 362), ('left-outer-eye', 263),
    ('nasion', 168), ('right-ala', 129), ('left-ala', 358), ('subnasale', 2),
    ('upper-lip', 0), ('right-mouth', 61), ('left-mouth', 291), ('chin', 152),
    ('right-face', 234), ('left-face', 454),
]


def anchors():
    """Centres of the 896 boxes of the short-range face detector."""
    out = []
    for size, each in ((16, 2), (8, 6)):
        for y in range(size):
            for x in range(size):
                out += [((x + .5) / size, (y + .5) / size)] * each
    return np.array(out)


def crop(img, cx, cy, side, angle, size, border):
    """The square of `side` pixels round (cx, cy), turned by angle, as size x size."""
    c, s, k = np.cos(angle), np.sin(angle), side / size
    a, b, d, e = k * c, -k * s, k * s, k * c
    h = size / 2
    # PIL samples at pixel centres and adds the half pixel itself
    m = (a, b, cx - a * h - b * h, d, e, cy - d * h - e * h)
    if k > 1:  # PIL's bilinear reads four pixels only: shrink large pictures first
        f = int(k)
        if f > 1:
            img = img.reduce(f)
            m = tuple(v / f for v in m)
    return img.transform((size, size), Image.Transform.AFFINE, m, Image.Resampling.BILINEAR, fillcolor=border)


class Detector:
    def __init__(self, model=None):
        from ai_edge_litert.interpreter import Interpreter
        with zipfile.ZipFile(model or MODEL) as z:
            nets = [z.read(n) for n in ('face_detector.tflite', 'face_landmarks_detector.tflite')]
        self.nets = []
        for n in nets:
            i = Interpreter(model_content=n, num_threads=2)
            i.allocate_tensors()
            self.nets.append(i)
        self.anchors = anchors()

    def run(self, k, x):
        i = self.nets[k]
        i.set_tensor(i.get_input_details()[0]['index'], x[None].astype(np.float32))
        i.invoke()
        return [i.get_tensor(o['index'])[0] for o in i.get_output_details()]

    def face(self, img):
        """The best face: score, box centre, box size, and its two eyes; or None."""
        W, H = img.size
        side = max(W, H)
        x = np.asarray(crop(img, W / 2, H / 2, side, 0, 128, (0, 0, 0)), np.float32) / 127.5 - 1
        boxes, scores = self.run(0, x)
        p = 1 / (1 + np.exp(-np.clip(scores[:, 0], -50, 50)))
        best = int(p.argmax())
        if p[best] < .5:
            return None
        # overlapping boxes are averaged, weighted by score, as MediaPipe does
        at = boxes[:, :8].reshape(-1, 4, 2) / 128
        at[:, 0] += self.anchors
        at[:, 2:] += self.anchors[:, None]
        lo, hi = at[:, 0] - at[:, 1] / 2, at[:, 0] + at[:, 1] / 2
        over = np.clip(np.minimum(hi, hi[best]) - np.maximum(lo, lo[best]), 0, None).prod(1)
        size = (hi - lo).prod(1)
        near = (over / (size + size[best] - over) > .3) & (p >= .5)
        m = (at[near] * p[near, None, None]).sum(0) / p[near].sum()
        back = lambda q: q * side + (np.array([W, H]) - side) / 2
        return p[best], back(m[0]), m[1] * side, back(m[2]), back(m[3])

    def mesh(self, img):
        """478 points in pixels (x, y, and depth on the scale of x), and the score."""
        f = self.face(img)
        if f is None:
            return None
        _, (cx, cy), wh, r, l = f
        angle, side = np.arctan2(l[1] - r[1], l[0] - r[0]), max(wh) * 1.5
        x = np.asarray(crop(img, cx, cy, side, angle, 256, (0, 0, 0)), np.float32) / 255
        pts, score, _ = self.run(1, x)
        pts = pts.reshape(478, 3) / 256
        c, s = np.cos(angle), np.sin(angle)
        q = (pts[:, :2] - .5) * side
        out = np.stack([cx + c * q[:, 0] - s * q[:, 1], cy + s * q[:, 0] + c * q[:, 1], pts[:, 2] * side], 1)
        return out, float(1 / (1 + np.exp(-np.clip(np.ravel(score)[0], -50, 50))))


def marks(img, mesh, score, name):
    """The file Glon reads: whole numbers, coordinates in tenths of a pixel."""
    lines = ['face-marks 1', f'image {img.size[0]} {img.size[1]}', f'score {round(score * 1000)}']
    lines += [f'{n} {round(mesh[i][0] * 10)} {round(mesh[i][1] * 10)}' for n, i in POINTS]
    return '\n'.join(lines) + '\n'


def main():
    a = argparse.ArgumentParser(description='Find facial landmarks in a photograph.')
    a.add_argument('photo'); a.add_argument('-o'); a.add_argument('--model')
    a = a.parse_args()
    img = ImageOps.exif_transpose(Image.open(a.photo)).convert('RGB')
    got = Detector(a.model).mesh(img)
    if got is None or got[1] < .5:
        sys.exit('no face found')
    with open(a.o or a.photo + '.marks', 'w', newline='\n') as f:
        f.write(marks(img, *got, a.photo))


if __name__ == '__main__':
    main()
