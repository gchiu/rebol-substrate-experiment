"""Why do automatic and exact landmarks differ: another definition, or an error?

    python tests/definitions.py FACES MODEL FULL.npz [SHEET.png]

Works with the renderer's exact points and its masks only; nobody marks anything.
Rules for leaving a point out are set here, before any error is computed, and use
the picture and the masks, never the detector's answer.
"""
import os, sys
import numpy as np
from PIL import Image
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')]
import detect, reference as ref

MESH = [i for _, i in detect.POINTS]; NAMES = [n for n, _ in detect.POINTS]
IBUG = [36, 39, 42, 45, 27, 31, 35, 33, 51, 48, 54, 8, 0, 16]
SKIN, NOSE, EYE_R, EYE_L, INMOUTH, LIPS = 1, 2, 4, 3, 9, (10, 11)      # EYE_R: the person's right (the masks name it from the picture)
COVER = {13: 'hair', 14: 'beard', 15: 'clothing', 16: 'glasses', 17: 'headwear', 18: 'facewear'}
YAW = PITCH = 15
NEAR = .04          # of the eyes' width: the surroundings of a point
FLAT = 6            # grey levels between the 10th and 90th percentile round a point: nothing to see
SHUT = .12          # an eye's opening over its length, below which its corners merge with the lashes


def why_not(j, p, seg, grey, wide, side_eye):
    """None, or the reason why point j cannot be seen well."""
    r = max(2, round(NEAR * wide)); x, y = np.floor(p).astype(int)
    if not (r <= x < 512 - r and r <= y < 512 - r): return 'outside'
    s = seg[y - r:y + r + 1, x - r:x + r + 1]
    n = np.bincount(s.ravel(), minlength=256)
    for c, w in COVER.items():
        # beard hides what lies under it (chin, lip edge, base of the nose); the rest hide anything
        if n[c] >= .25 * s.size: return w
    b = max(4, round(.08 * wide)); g = grey[max(0, y - b):y + b + 1, max(0, x - b):x + b + 1]
    if np.percentile(g, 90) - np.percentile(g, 10) < FLAT: return 'too dark or flat'
    if j < 4:
        yy, xx = np.nonzero(seg == (EYE_R if j < 2 else EYE_L))
        if len(xx) < 20: return 'eye closed or covered'
        # area over length squared: a lens-shaped opening of ratio h/w has about .65 h/w
        if len(xx) / (np.ptp(xx) + 1) ** 2 < .65 * SHUT: return 'eye nearly closed'
    return None


def boot(x, n=2000):
    """95 % interval of the mean."""
    r = np.random.default_rng(0); m = x[r.integers(0, len(x), (n, len(x)))].mean(1)
    return np.percentile(m, 2.5, 0), np.percentile(m, 97.5, 0)


def main():
    d, model, full = sys.argv[1:4]
    M = np.load(full)['mat'][:, :3, :3]
    yaw = np.degrees(np.arctan2(M[:, 0, 2], M[:, 2, 2])); pitch = np.degrees(np.arcsin(-M[:, 1, 2]))
    faces = np.where((np.abs(yaw) <= YAW) & (np.abs(pitch) <= PITCH))[0]
    det = detect.Detector(model)
    F = []
    for k in faces:
        img = Image.open(f'{d}/{k:06d}.png').convert('RGB'); seg = np.asarray(Image.open(f'{d}/{k:06d}_seg.png'))
        t = np.loadtxt(f'{d}/{k:06d}_ldmks.txt'); m = det.mesh(img)[0]
        w = np.hypot(*(t[45] - t[36])); u = (t[45] - t[36]) / w; v = np.array([-u[1], u[0]])
        o = (t[36] + t[45]) / 2
        own = lambda p, o=o, u=u, v=v, w=w: np.stack([(p - o) @ u, (p - o) @ v], -1) / w * 100
        no = [why_not(j, t[i], seg, np.asarray(img.convert('L')), w, None) for j, i in enumerate(IBUG)]
        F.append(dict(k=k, img=img, seg=seg, t=t, m=m, w=w, own=own, no=no, T=own(t), A=own(m[:, :2])))
    use = np.array([[n is None for n in f['no']] for f in F])
    print(f'{len(F)} faces within {YAW} degrees of the front. Units: percent of the exact distance between the outer eye corners.')
    print('Directions: "in" towards the midline, "down" towards the chin.\n\n1. LEFT OUT (rules at the top of this file)')
    for j, n in enumerate(NAMES):
        r = [f'{f["k"]} {f["no"][j]}' for f in F if f['no'][j]]
        print(f'   {n:16} used {use[:, j].sum():2}   {"; ".join(r)}')

    # right and left together: x mirrored so that + is towards the midline
    G = [('outer eye', 0, 3), ('inner eye', 1, 2), ('nose wing', 5, 6), ('mouth corner', 9, 10), ('face edge', 12, 13),
         ('nasion', 4, None), ('subnasale', 7, None), ('upper lip', 8, None), ('chin', 11, None)]
    MIR = mirror_of(np.mean([np.c_[f['A'], f['m'][:, 2] / f['w'] * 100] for f in F], 0))
    T = np.array([f['T'] for f in F]); A = np.array([f['A'] for f in F])

    def rows(j, l):
        """(face, side, exact point) of every used observation, right side's axes."""
        out = [(i, 1, T[i, IBUG[j]]) for i in range(len(F)) if use[i, j]]
        if l is not None: out += [(i, -1, T[i, IBUG[l]] * [-1, 1]) for i in range(len(F)) if use[i, l]]
        return out
    at = lambda i, s, q: A[i, q] if s == 1 else A[i, MIR[q]] * [-1, 1]

    print('\n2. OFFSET of the detector\'s point from the exact one (automatic minus exact), faces as the unit')
    print(f'   {"":13}{"n":>4}{"in (95 %)":>22}{"down (95 %)":>22}{"scatter":>9}')
    off = {}
    for n, j, l in G:
        R = rows(j, l); e = np.array([at(i, s, MESH[j]) - p for i, s, p in R]); who = np.array([i for i, _, _ in R])
        per = np.array([e[who == i].mean(0) for i in np.unique(who)]); lo, hi = boot(per); mu = per.mean(0)
        off[n] = mu
        c = [f'{mu[a]:+.1f} ({lo[a]:+.1f} to {hi[a]:+.1f})' for a in (0, 1)]
        print(f'   {n:13}{len(per):4}{c[0] if l is not None else "":>22}{c[1]:>22}{np.sqrt(((e - e.mean(0)) ** 2).sum(1).mean()):9.1f}')

    print('\n3. ANOTHER POINT OF THE MESH? The mesh point that fits the exact place best, chosen on half of the')
    print('   faces and judged on the other half, 200 random halves (rms distance; ours: the point used now).')
    print('   A much better, steadily chosen neighbour means: another definition. None better: an error, or no such point.')
    r = np.random.default_rng(1); best = {}
    for n, j, l in G:
        R = rows(j, l); who = np.array([i for i, _, _ in R]); ids = np.unique(who)
        E = np.array([np.hypot(*(at(i, s, q) - p)) for i, s, p in R for q in range(468)]).reshape(len(R), 468)
        a, b, picks = [], [], []
        for _ in range(200):
            half = np.isin(who, r.permutation(ids)[:len(ids) // 2])
            q = np.sqrt((E[half] ** 2).mean(0)).argmin(); picks.append(q)
            a.append(np.sqrt((E[~half, MESH[j]] ** 2).mean())); b.append(np.sqrt((E[~half, q] ** 2).mean()))
        v, c = np.unique(picks, return_counts=True); o = np.argsort(-c)[:3]
        best[n] = v[o[0]]
        e = np.array([at(i, s, v[o[0]]) - p for i, s, p in R])
        where = np.mean([at(i, s, v[o[0]]) - at(i, s, MESH[j]) for i, s, _ in R], 0)
        print(f'   {n:13} ours {MESH[j]:3}: {np.mean(a):4.1f}   best: {np.mean(b):4.1f}   chosen: ' + ', '.join(f'{v[x]} ({c[x] / 2:.0f} %)' for x in o)
              + f'   {v[o[0]]} lies {where[0]:+.1f} in, {where[1]:+.1f} down from ours')

    print('\n4. A THIRD WITNESS: outlines in the masks. Distance from the visible edge, + in / + down')
    print(f'   {"":44}{"n":>4}{"exact":>14}{"automatic":>14}')
    W = {}
    for i, f in enumerate(F):
        s, w = f['seg'], f['w']; yy, xx = np.nonzero(np.ones((512, 512), bool)); P = f['own'](np.stack([xx + .5, yy + .5], 1)).reshape(512, 512, 2)
        X, Y = P[..., 0], P[..., 1]
        for j, sgn, l in ((0, 1, 'r'), (3, -1, 'l')):
            e = s == (EYE_R if j == 0 else EYE_L); inn = 1 if j == 0 else 2
            if use[i, j] and use[i, inn]:
                x = X[e] * sgn
                W.setdefault('outer eye: outer end of the visible eye, in', []).append((i, T[i, IBUG[j], 0] * sgn - x.min(), A[i, MESH[j], 0] * sgn - x.min()))
                W.setdefault('inner eye: inner end of the visible eye, in', []).append((i, T[i, IBUG[inn], 0] * sgn - x.max(), A[i, MESH[inn], 0] * sgn - x.max()))
        for j, sgn in ((5, 1), (6, -1)):
            if use[i, j]:
                x = X[s == NOSE] * sgn; W.setdefault('nose wing: widest edge of the nose, in', []).append((i, T[i, IBUG[j], 0] * sgn - x.min(), A[i, MESH[j], 0] * sgn - x.min()))
        lip = np.isin(s, LIPS)
        for j, sgn in ((9, 1), (10, -1)):
            if use[i, j] and lip.sum() > 40:
                x = X[lip] * sgn; W.setdefault('mouth corner: end of the red of the lips, in', []).append((i, T[i, IBUG[j], 0] * sgn - x.min(), A[i, MESH[j], 0] * sgn - x.min()))
        top = s == 10
        if use[i, 8]:
            c = top & (np.abs(X - T[i, 51, 0]) < 2)
            if c.any(): y = Y[c].min(); W.setdefault('upper lip: upper edge of the red, down', []).append((i, T[i, 51, 1] - y, A[i, 0, 1] - y))
        if use[i, 7]:
            c = (s == NOSE) & (np.abs(X - T[i, 33, 0]) < 2)
            if c.any(): y = Y[c].max(); W.setdefault('subnasale: lower edge of the nose, down', []).append((i, T[i, 33, 1] - y, A[i, 2, 1] - y))
        if use[i, 11]:
            c = (s == 12) & (np.abs(X - T[i, 8, 0]) < 2) & (Y > T[i, 57, 1])
            if c.any(): y = Y[c].min(); W.setdefault('chin: where the neck begins, down', []).append((i, T[i, 8, 1] - y, A[i, 152, 1] - y))
        for j, sgn, q in ((12, 1, 0), (13, -1, 16)):
            if use[i, j]:
                # the skin's edge at the height of each point, ears not counted
                def edge(y0): b = (s == SKIN) & (np.abs(Y - y0) < 1.5); return (X[b] * sgn).min() if b.any() else np.nan
                W.setdefault('face edge: edge of the skin at its height, in', []).append((i, T[i, q, 0] * sgn - edge(T[i, q, 1]), A[i, MESH[j], 0] * sgn - edge(A[i, MESH[j], 1])))
    for n, x in W.items():
        x = np.array(x); x = x[np.isfinite(x).all(1)]
        print(f'   {n:44}{len(np.unique(x[:, 0])):4}' + ''.join(f'{x[:, c].mean():+8.1f} ±{x[:, c].std():4.1f}' for c in (1, 2)))

    print('\n5. FROM POINTS TO MEASUREMENTS: bias of each length, and the part each end adds (faces with both ends used)')
    print(f'   {"":10}{"n":>4}{"exact":>8}{"bias (95 %)":>24}{"scatter":>9}   from')
    for n, i, j in (('inner', 1, 2), ('outer', 0, 3), ('fis-r', 0, 1), ('fis-l', 2, 3), ('nose-w', 5, 6), ('nose-h', 4, 7), ('philtrum', 7, 8), ('mouth', 9, 10), ('face-h', 4, 11), ('face-w', 12, 13)):
        g = use[:, i] & use[:, j]
        if g.sum() < 3: print(f'   {n:10}{g.sum():4}   too few'); continue
        p, q, a, b = T[g][:, IBUG[i]], T[g][:, IBUG[j]], A[g][:, MESH[i]], A[g][:, MESH[j]]
        e = (q - p) / np.hypot(*(q - p).T)[:, None]; L = np.hypot(*(q - p).T); x = np.hypot(*(b - a).T) - L
        lo, hi = boot(x); s1, s2 = -((a - p) * e).sum(1).mean(), ((b - q) * e).sum(1).mean()
        print(f'   {n:10}{g.sum():4}{L.mean():8.1f}{f"{x.mean():+.1f} ({lo:+.1f} to {hi:+.1f})":>24}{x.std():9.1f}   {NAMES[i]} {s1:+.1f}, {NAMES[j]} {s2:+.1f}')
    print('   slants, degrees, against the line between the exact outer corners; what each corner\'s height alone adds')
    for n, i, o, sg in (('slant-r', 1, 0, -1), ('slant-l', 2, 3, 1)):
        g = use[:, i] & use[:, o]; ang = lambda I, O: np.degrees(np.arctan2(I[:, 1] - O[:, 1], sg * (O[:, 0] - I[:, 0])))
        ti, to_, ai, ao = T[g][:, IBUG[i]], T[g][:, IBUG[o]], A[g][:, MESH[i]], A[g][:, MESH[o]]
        x = ang(ai, ao) - ang(ti, to_); lo, hi = boot(x)
        mix = lambda t, a: np.stack([t[:, 0], a[:, 1]], 1)
        print(f'   {n:10}{g.sum():4}{ang(ti, to_).mean():8.1f}{f"{x.mean():+.1f} ({lo:+.1f} to {hi:+.1f})":>24}{x.std():9.1f}   {NAMES[i]} {(ang(mix(ti, ai), to_) - ang(ti, to_)).mean():+.1f}, {NAMES[o]} {(ang(ti, mix(to_, ao)) - ang(ti, to_)).mean():+.1f}')
    m = np.array([[ref.measure(f['m'][MESH, :2])[4:6], ref.measure(f['t'][IBUG])[4:6]] for f in F])[use[:, :4].all(1)]
    print('   the same against the axis the program uses (all five pairs): bias ' + ', '.join(f'{v:+.1f}' for v in (m[:, 0] - m[:, 1]).mean(0)))

    print('\n6. DOES IT DEPEND ON OUR CHOICES?  offset in / down')
    own_full = np.load(full)['m']
    B = np.array([f['own'](own_full[f['k'], :, :2]) for f in F])
    def table(name, X, sel):
        c = []
        for n, j, l in G[:3] + G[5:8]:
            e = [X[i, MESH[j]] - T[i, IBUG[j]] for i in range(len(F)) if sel(i, j)]
            if l is not None: e += [(X[i, MESH[l]] - T[i, IBUG[l]]) * [-1, 1] for i in range(len(F)) if sel(i, l)]
            c.append(f'{np.mean(e, 0)[0]:+.1f}/{np.mean(e, 0)[1]:+.1f}' if e else '-')
        print(f'   {name:34}' + ''.join(f'{x:>13}' for x in c))
    print(f'   {"":34}' + ''.join(f'{n:>13}' for n, _, _ in G[:3] + G[5:8]))
    table('as above', A, lambda i, j: use[i, j])
    table("Google's whole package", B, lambda i, j: use[i, j])
    table('nothing left out', A, lambda i, j: True)
    yw = yaw[faces]
    table('within 8 degrees only', A, lambda i, j: use[i, j] and abs(yw[i]) <= 8)
    table('first half of the faces', A, lambda i, j: use[i, j] and i < len(F) // 2)
    table('second half', A, lambda i, j: use[i, j] and i >= len(F) // 2)
    if len(sys.argv) > 4: sheet(F, use, best, G, MIR, sys.argv[4])


PAIRS = [(33, 263), (133, 362), (129, 358), (61, 291), (234, 454), (70, 300), (105, 334), (50, 280), (172, 397), (145, 374), (159, 386)]
CHECK = [(173, 398), (154, 381), (155, 382), (7, 249), (64, 294), (98, 327), (127, 356), (111, 340), (48, 278), (93, 323)]


def mirror_of(X):
    """For every mesh point its partner on the other side: the mean face in 3-D, mirrored by
    the affine map that swaps the known PAIRS, and matched one to one.  CHECK must come out right."""
    X = X[:468]; a, b = np.array(PAIRS).T
    P, Q = np.r_[X[a], X[b]], np.r_[X[b], X[a]]
    H = np.linalg.lstsq(np.c_[P, np.ones(len(P))], Q, rcond=None)[0]
    Y = np.c_[X, np.ones(468)] @ H
    C = np.linalg.norm(Y[:, None] - X[None], axis=2)
    m = C.argmin(1)
    for x, y in PAIRS: m[x], m[y] = y, x
    wrong = [(x, y, m[x]) for x, y in CHECK if m[x] != y or m[y] != x]
    lone = (m[m] != np.arange(468)).sum()
    print(f'   (left and right: {len(CHECK) - len(wrong)} of {len(CHECK)} known pairs found{", wrong " + str(wrong) if wrong else ""}; {lone} of 468 points without a mutual partner)')
    return m


def sheet(F, use, best, G, MIR, to):
    """Close-ups to look at: exact point green, the detector's red, the best other mesh point blue."""
    from PIL import ImageDraw
    show = [(1, 2, None), (5, 6, None), (4, None, None), (12, None, None)]
    n = 8; S = 230; out = Image.new('RGB', (S * n, S * 4))
    name = {j: g for g, j, _ in G}
    for r, (j, _, _) in enumerate(show):
        c = 0
        for i, f in enumerate(F):
            if not use[i, j] or c == n: continue
            h = (.22 if r else .16) * f['w'] * (1.6 if r > 1 else 1); x, y = f['t'][IBUG[j]]
            im = f['img'].crop((round(x - h), round(y - h), round(x + h), round(y + h))); z = S / im.size[0]
            im = im.resize((S, S), Image.Resampling.BICUBIC); g = ImageDraw.Draw(im)
            for p, col in ((f['t'][IBUG[j]], (60, 255, 60)), (f['m'][MESH[j], :2], (255, 60, 60)), (f['m'][best[name[j]], :2], (90, 170, 255))):
                a, b = (p[0] - round(x - h)) * z, (p[1] - round(y - h)) * z; g.ellipse((a - 5, b - 5, a + 5, b + 5), outline=col, width=2)
            g.text((5, 5), f'{f["k"]} {NAMES[j]}', fill=(255, 255, 0)); out.paste(im, (c * S, r * S)); c += 1
    out.save(to)


if __name__ == '__main__':
    main()
