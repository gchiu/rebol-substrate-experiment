"""YuNet and OpenCV's classical Haar cascades beside the face mesh, on the 100 rendered faces.
    python tests/compare_detectors.py FACES YUNET.onnx FULL.npz"""
import sys, os, time, numpy as np, cv2
d, y, f = sys.argv[1:]; m = np.load(f)['m']; T = [np.loadtxt(f'{d}/{k:06d}_ldmks.txt') for k in range(100)]
wide = np.array([np.hypot(*(t[36] - t[45])) for t in T]); I = [cv2.imread(f'{d}/{k:06d}.png') for k in range(100)]
def say(n, found, e, ms, what): print(f'{n:22} found {found:3}   error, % of the eyes\' width: median {np.median(e):4.1f}, p95 {np.percentile(e, 95):5.1f}   ({what})   {ms:.0f} ms')
err = lambda p, q, k: np.hypot(*(np.asarray(p) - q)) / wide[k] * 100
ok = [k for k in range(100) if np.isfinite(m[k, 0, 0])]
say('face mesh', len(ok), [err(m[k, a, :2], T[k][b], k) for k in ok for a, b in ((468, 68), (473, 69))], float('nan'), 'pupils')
say('face mesh', len(ok), [err(m[k, a, :2], T[k][b], k) for k in ok for a, b in ((61, 48), (291, 54))], float('nan'), 'corners of the mouth')
det = cv2.FaceDetectorYN.create(y, '', (512, 512), .6); e, c, n, t = [], [], 0, []
print('YuNet and the mesh are compared on the', len(ok), 'faces that MediaPipe finds')
for k in range(100):
    s = time.perf_counter(); r = det.detect(I[k])[1]; t.append(time.perf_counter() - s)
    if r is None or k not in ok: continue     # the same faces as the mesh
    q = min((x[4:14].reshape(5, 2) for x in r), key=lambda q: np.hypot(*(q[2] - T[k][30])))
    if np.hypot(*(q[2] - T[k][30])) > wide[k]: continue
    n += 1; e += [err(q[0], T[k][68], k), err(q[1], T[k][69], k)]; c += [err(q[3], T[k][48], k), err(q[4], T[k][54], k)]
say('YuNet, 5 points', n, e, np.median(t) * 1e3, 'pupils'); say('YuNet, 5 points', n, c, np.median(t) * 1e3, 'corners of the mouth')
h = getattr(getattr(cv2, 'data', None), 'haarcascades', ''); C = getattr(cv2, 'CascadeClassifier', None) or getattr(getattr(cv2, 'xobjdetect', None), 'CascadeClassifier', None)
if not C or not os.path.exists(h + 'haarcascade_eye.xml'): sys.exit(f'Haar cascades: not in this OpenCV ({cv2.__version__})')
F, E = C(h + 'haarcascade_frontalface_default.xml'), C(h + 'haarcascade_eye.xml'); n, n2, e, t = 0, 0, [], []
for k in range(100):
    g = cv2.cvtColor(I[k], cv2.COLOR_BGR2GRAY); s = time.perf_counter(); fs = F.detectMultiScale(g, 1.1, 5); mid = T[k][30]
    fs = [r for r in fs if r[0] < mid[0] < r[0] + r[2] and r[1] < mid[1] < r[1] + r[3]]
    if len(fs):
        n += 1; X, Y, W, H = fs[0]; q = [(X + x + w / 2, Y + yy + hh / 2) for x, yy, w, hh in E.detectMultiScale(g[Y:Y + H * 6 // 10, X:X + W], 1.05, 5)]
        two = [min((err(p, T[k][j], k) for p in q), default=999) for j in (68, 69)]
        if max(two) < 25: n2 += 1; e += two
    t.append(time.perf_counter() - s)
print(f'classical (Haar): face found in {n}, both eyes in {n2} of 100; no eye corners, nose or mouth points'); say('classical (Haar)', n2, e, np.median(t) * 1e3, 'eye centres')
