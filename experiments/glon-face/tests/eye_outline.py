"""Which eye corners are right: the detector's or the exact points?  A third opinion from
the pictures' masks: the ends of the visible eye.  python tests/eye_outline.py FACES FULL.npz"""
import sys, numpy as np
from PIL import Image
d, f = sys.argv[1:]; f = np.load(f); m = f['m']; M = f['mat'][:, :3, :3]
yaw = np.degrees(np.arctan2(M[:, 0, 2], M[:, 2, 2])); pitch = np.degrees(np.arcsin(-M[:, 1, 2]))
rows = []
for k in np.where((abs(yaw) <= 15) & (abs(pitch) <= 15))[0]:
    t = np.loadtxt(f'{d}/{k:06d}_ldmks.txt'); s = np.asarray(Image.open(f'{d}/{k:06d}_seg.png'))
    w = t[45] - t[36]; W = np.hypot(*w); u = w / W; r = []
    # (the masks' RIGHT_EYE, 3, is the one on the right of the picture)
    for cls, (ou, inn), (mo, mi) in ((4, (36, 39), (33, 133)), (3, (45, 42), (263, 362))):
        y, x = np.nonzero(s == cls)
        if len(x) < 40: break                      # closed or covered
        a = np.stack([x + .5, y + .5], 1) @ u; lo, hi = (a.min(), a.max()) if cls == 4 else (a.max(), a.min())
        sg = 1 if cls == 4 else -1                 # positive: towards the nose
        r += [sg * (t[ou] @ u - lo), sg * (m[k, mo, :2] @ u - lo), sg * (t[inn] @ u - hi), sg * (m[k, mi, :2] @ u - hi)]
    if len(r) == 8: rows.append(np.array(r) / W * 100)
r = np.array(rows); print(len(r), 'faces with both eyes open; place along the eye line, percent of the eyes\' width, 0 = end of the visible eye, + towards the nose')
for n, a, b in (('outer corner, exact points', 0, 4), ('outer corner, detector', 1, 5), ('inner corner, exact points', 2, 6), ('inner corner, detector', 3, 7)):
    x = np.r_[r[:, a], r[:, b]]; print(f'   {n:28} mean {x.mean():5.1f}  scatter {x.std():4.1f}')
