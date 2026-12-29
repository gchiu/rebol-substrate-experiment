"""How good are the landmarks and the measurements?

    python tests/evaluate.py FACES MODEL [FULL.npz] > results/evaluation.txt

FACES: Microsoft's FaceSynthetics sample (dataset_100, unpacked): rendered faces of
nobody, with the exact place of 70 points.  FULL.npz: MediaPipe's own answers, with the
pose it gives each face (tests/full_mediapipe.py).  Measurements here come from
reference.py, which test_metrics.py holds against metrics.glon.
"""
import io, os, sys, time
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')]
import detect, reference as ref

MESH = [i for _, i in detect.POINTS]
IBUG = [36, 39, 42, 45, 27, 31, 35, 33, 51, 48, 54, 8, 0, 16]  # the same places in the 68-point scheme
NAMES = [n for n, _ in detect.POINTS]


def load(d, k):
    img = Image.open(f'{d}/{k:06d}.png').convert('RGB')
    return img, np.loadtxt(f'{d}/{k:06d}_ldmks.txt'), np.asarray(Image.open(f'{d}/{k:06d}_seg.png'))


def ratios(p):
    """The measurements that do not change with the size of the picture:
    lengths against the outer intercanthal distance, percent; angles, degrees."""
    m = ref.measure(p)
    m[[0, 2, 3, 6, 7, 8, 9]] *= 100 / m[1]
    m[10:] *= 100
    return m


def spin(img, deg):
    """The picture turned in its plane, and the function that turns points."""
    W, H = img.size
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return (img.rotate(-deg, Image.Resampling.BICUBIC),
            lambda p: (p - [W / 2, H / 2]) @ np.array([[c, s], [-s, c]]) + [W / 2, H / 2])


def jpeg(img, q):
    b = io.BytesIO(); img.save(b, 'JPEG', quality=q); return Image.open(b).convert('RGB')


def side_light(img):
    a = np.asarray(img, np.float32) * np.linspace(.25, 1.3, img.size[0])[None, :, None]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def noisy(img):
    a = np.asarray(img, np.float32) + np.random.default_rng(0).normal(0, 20, (*img.size[::-1], 3))
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def main():
    d, model = sys.argv[1:3]
    full = np.load(sys.argv[3])
    det = detect.Detector(model)
    data = [load(d, k) for k in range(100)]
    got = [det.mesh(i) for i, _, _ in data]
    ok = np.array([g is not None and g[1] >= .5 for g in got])
    M = full['mat'][:, :3, :3]
    yaw = np.degrees(np.arctan2(M[:, 0, 2], M[:, 2, 2])); pitch = np.degrees(np.arcsin(-M[:, 1, 2]))
    near = ok & (np.abs(yaw) <= 15) & (np.abs(pitch) <= 15)
    print(f'faces 100, found {ok.sum()}, within 15 degrees of the front {near.sum()}: {np.where(near)[0].tolist()}')

    auto = np.array([g[0][MESH, :2] if o else np.full((14, 2), np.nan) for g, o in zip(got, ok)])
    true = np.array([t[IBUG] for _, t, _ in data])
    wide = np.hypot(*(true[:, 0] - true[:, 3]).T)
    print(f'eye width in the near-frontal pictures: {wide[near].min():.0f} to {wide[near].max():.0f} pixels')

    print('\n1. LANDMARKS against the exact points, near-frontal faces; percent of the eyes\' width')
    print('   (offset: the mean, that is, the two schemes put the point elsewhere; scatter: what is left)')
    print(f'   {"":18}{"median":>8}{"p95":>8}{"offset":>8}{"scatter":>9}')
    u = true[:, 3] - true[:, 0]; u /= np.hypot(*u.T)[:, None]
    e = auto - true
    e = np.stack([(e * u[:, None]).sum(2), e[..., 1] * u[:, None, 0] - e[..., 0] * u[:, None, 1]], 2) / wide[:, None, None] * 100
    for j, n in enumerate(NAMES):
        x = e[near, j]; r = np.hypot(*x.T); o = x.mean(0)
        print(f'   {n:18}{np.median(r):8.1f}{np.percentile(r, 95):8.1f}{np.hypot(*o):8.1f}{np.sqrt(((x - o) ** 2).sum(1).mean()):9.1f}')

    print('\n2. MEASUREMENTS against the same made from the exact points, near-frontal faces')
    print(f'   {"":10}{"true":>8}{"bias":>8}{"scatter":>9}{"worst":>8}   unit')
    A = np.array([ratios(p) if o else np.full(13, np.nan) for p, o in zip(auto, ok)]); B = np.array([ratios(p) for p in true])
    # lengths against the TRUE eye width too: the ratio hides an error in the eyes' width itself
    A[:, 1] = np.hypot(*(auto[:, 0] - auto[:, 3]).T) / wide * 100; B[:, 1] = 100
    unit = ['%eyes', '%true', '%eyes', '%eyes', 'deg', 'deg', '%eyes', '%eyes', '%eyes', '%eyes', '%', '%eyes', '%eyes']
    for j, n in enumerate(ref.NAMES):
        x = (A - B)[near, j]
        print(f'   {n:10}{np.median(B[near, j]):8.1f}{x.mean():8.1f}{x.std():9.1f}{np.abs(x).max():8.1f}   {unit[j]}')
    print('   nose width against the outline of the nose in the pictures\' own masks (its widest row across the face):')
    w = []
    for k in np.where(near)[0]:
        y, x = np.nonzero(data[k][2] == 2); t = np.stack([x + .5, y + .5], 1) @ u[k]
        w.append((t.max() - t.min()) / wide[k] * 100 - np.hypot(*(auto[k, 5] - auto[k, 6])) / wide[k] * 100)
    print(f'   outline minus landmarks: mean {np.mean(w):.1f}, scatter {np.std(w):.1f} %eyes')

    print('\n3. HOW THE ERROR GROWS as the face turns (all found faces; |error| of the measurement, median)')
    print('   ' + f'{"yaw":>10}{"faces":>7}' + ''.join(f'{n:>10}' for n in ref.NAMES))
    for lo, hi in ((0, 10), (10, 20), (20, 35), (35, 90)):
        g = ok & (np.abs(yaw) >= lo) & (np.abs(yaw) < hi)
        print('   ' + f'{lo:>5}-{hi:<4}{g.sum():>7}' + ''.join(f'{v:10.1f}' for v in np.median(np.abs(A - B)[g], 0)))

    print('\n4. REPEATABILITY: the same near-frontal picture, changed; how far each measurement moves')
    print('   median / 95th percentile, same units; "lost": no face found any more')
    idx = np.where(near)[0]; same = lambda p: p
    size = lambda f: (lambda i: (i.resize((round(512 * f),) * 2, Image.Resampling.LANCZOS), lambda p: p * f))
    keep = lambda f: (lambda i: (f(i), same))
    changes = {'2 x size': size(2), '1/2 size': size(.5), '1/4 size': size(.25), '1/8 size': size(.125),
               'half as bright': keep(lambda i: ImageEnhance.Brightness(i).enhance(.5)),
               '1/5 as bright': keep(lambda i: ImageEnhance.Brightness(i).enhance(.2)),
               '1.6 x as bright': keep(lambda i: ImageEnhance.Brightness(i).enhance(1.6)),
               'light from a side': keep(side_light), 'noise': keep(noisy), 'blur 2 px': keep(lambda i: i.filter(ImageFilter.GaussianBlur(2))),
               'JPEG 30': keep(lambda i: jpeg(i, 30)), 'tilted 10': lambda i: spin(i, 10), 'tilted 25': lambda i: spin(i, 25),
               'tilted 45': lambda i: spin(i, 45), 'tilted 90': lambda i: spin(i, 90)}
    base = {k: ratios(auto[k]) for k in idx}
    print('   ' + f'{"":18}{"lost":>5}{"point":>12}' + ''.join(f'{n:>12}' for n in ref.NAMES if n != 'outer'))
    for name, f in changes.items():
        dm, dp, lost = [], [], 0
        for k in idx:
            img, move = f(data[k][0]); g = det.mesh(img)
            if g is None or g[1] < .5: lost += 1; continue
            p = g[0][MESH, :2]; q = move(auto[k])
            dm.append(np.abs(ratios(p) - base[k])); dp.append(np.hypot(*(p - q).T).mean() / np.hypot(*(q[0] - q[3])) * 100)
        cell = lambda x: f'{np.median(x):.1f} / {np.percentile(x, 95):.1f}'
        print('   ' + f'{name:18}{lost:5}{cell(dp):>12}' + ''.join(f'{cell(np.array(dm)[:, j]):>12}' for j in range(13) if j != 1))

    print('\n5. WHAT TURNING DOES TO A PERFECT MEASUREMENT: the detector\'s own 3-D points of the')
    print('   near-frontal faces, turned by computation and seen from far away; mean change (signed)')
    print('   ' + f'{"":18}' + ''.join(f'{n:>10}' for n in ref.NAMES))
    for what, ax in (('yaw', 1), ('pitch', 0)):
        for deg in (5, 10, 15, 20, 30):
            c = []
            for k in idx:
                p = got[k][0][MESH]; p = p - p.mean(0); R = lambda t: turn(ax, t)
                x, y = ref.measure(p[:, :2]), ref.measure((p @ R(np.radians(deg)).T)[:, :2])
                r = (y / x - 1) * 100; r[4:6] = (y - x)[4:6]; r[11:] = (y - x)[11:] * 100
                c.append(r)
            print('   ' + f'{what} {deg:>2} degrees    ' + ''.join(f'{v:10.1f}' for v in np.mean(c, 0)))
    print('   (lengths and height/width: percent of themselves; slants: degrees; the last two: points of %eyes)')

    print('\n6. NOSE OFF MIDLINE as a sign that the face is turned (all found faces)')
    off = np.abs(A[:, 12])
    for lim in (2, 4, 6, 8):
        g = ok & np.isfinite(yaw)
        print(f'   above {lim} %: of {(g & (np.abs(yaw) <= 10)).sum()} within 10 degrees {(g & (np.abs(yaw) <= 10) & (off > lim)).sum()}; '
              f'of {(g & (np.abs(yaw) > 15)).sum()} beyond 15 degrees {(g & (np.abs(yaw) > 15) & (off > lim)).sum()}')
    t = []
    for k in range(100):
        s = time.perf_counter(); det.mesh(data[k][0]); t.append((time.perf_counter() - s) * 1e3)
    print(f'\n7. TIME for one 512 x 512 picture: median {np.median(t):.0f} ms, slowest {max(t):.0f} ms')


def turn(ax, t):
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]] if ax == 1 else [[1, 0, 0], [0, c, -s], [0, s, c]])


if __name__ == '__main__':
    main()
