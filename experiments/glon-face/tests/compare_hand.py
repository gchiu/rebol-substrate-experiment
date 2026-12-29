"""Points placed by hand (start.ps1 -Mark, "Save points") beside the detector's and the exact ones.

    python tests/compare_hand.py WORK FACES MODEL

Time: from the photograph's opening (work/opened.txt) to the saving of its points."""
import glob, os, sys
import numpy as np
from PIL import Image
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')]
import detect, reference as ref

work, faces, model = sys.argv[1:]
IBUG = [36, 39, 42, 45, 27, 31, 35, 33, 51, 48, 54, 8, 0, 16]
names = [n for n, _ in detect.POINTS]
det = detect.Detector(model)
opened = [l.split(' ', 1) for l in open(os.path.join(work, 'opened.txt'), encoding='utf-8').read().splitlines()]
E, M, times = [], [], []
for f in sorted(glob.glob(os.path.join(work, '*.hand'))):
    photo = os.path.basename(f)[:-5]
    rows = dict(l.split(' ', 1) for l in open(f, encoding='utf-8').read().splitlines()[3:])
    hand = np.array([[int(v) / 10 for v in rows[n].split()] for n in names])
    exact = np.loadtxt(os.path.join(faces, photo[:-4] + '_ldmks.txt'))[IBUG]
    auto = det.mesh(Image.open(os.path.join(faces, photo)).convert('RGB'))[0][[i for _, i in detect.POINTS], :2]
    w = np.hypot(*(exact[0] - exact[3]))
    far = lambda a, b: np.hypot(*(a - b).T) / w * 100
    E.append([far(auto, hand), far(exact, hand), far(auto, exact)])
    M.append([ref.measure(p) for p in (hand, auto, exact)])
    end = os.path.getmtime(f)
    start = max((float(t) for t, n in opened if n == photo and float(t) < end), default=np.nan)
    times.append(end - start)
    print(f'{photo}: {times[-1]:.0f} s to mark')
if not E:
    sys.exit('no .hand files yet')
E, M = np.array(E), np.array(M)
print(f'{len(E)} faces, {np.nansum(times) / 60:.1f} minutes, {np.nanmean(times):.0f} s a face; 20 faces would take about {np.nanmean(times) * 20 / 60:.0f} minutes')
print("\nDistance between the points, percent of the eyes' width, median over the faces")
print(f'{"":18}{"auto-hand":>11}{"exact-hand":>12}{"auto-exact":>12}')
for j, n in enumerate(names):
    print(f'{n:18}' + ''.join(f'{v:{q}.1f}' for v, q in zip(np.median(E[:, :, j], 0), (11, 12, 12))))
S = M.copy(); S[..., [0, 2, 3, 6, 7, 8, 9]] *= 100 / S[..., 1:2]; S[..., 10:] *= 100
print("\nMeasurements, mean (lengths in percent of the eyes' width, but 'outer' in pixels)")
print(f'{"":10}{"hand":>8}{"auto":>8}{"exact":>8}')
for j, n in enumerate(ref.NAMES):
    print(f'{n:10}' + ''.join(f'{v:8.1f}' for v in S[:, :, j].mean(0)))
