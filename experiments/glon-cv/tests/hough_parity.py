#!/usr/bin/env python3
"""hough_parity.py HOUGH_TEST ROOT [--record REFERENCE] [IMAGE.pgm ...]

Runs the line detection application (tests/hough_test) on each image and
compares every step with what RedCV itself computed: the edge image, its black
and white version, the accumulator, its largest value, the Hough space image
at two contrasts, and the end points of every line at three thresholds.
RedCV's answers are in tests/expected-hough/NAME.txt, written by --record from
reference/hough.red's binary (which reads IMAGE.png).

RedCV works out the Hough space's grey in floating point.  Where the exact
answer is a whole number its product can fall just short and lose 1; the
reference counts those cells ("below") and checks that nothing else differs,
and Glon is compared with the exact answer ("whole")."""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from parity import relative
HERE = os.path.dirname(os.path.abspath(__file__))
LIMITS = ('32', '60', '100')


def fields(text, start):
    d = {}
    for l in text.splitlines():
        if start and not l.startswith(start):
            continue
        w = l[len(start):].split()
        if not w or w[0] == 'TIME':
            continue
        k = 2 if w[0] in ('space', 'whole', 'below', 'lines') else 1
        d[' '.join(w[:k])] = ' '.join(w[k:])
    return d


def main(a):
    gui, root, ref, images = os.path.abspath(a[0]), os.path.abspath(a[1]), None, a[2:]
    if '--record' in images:
        i = images.index('--record')
        ref = os.path.abspath(images[i + 1])
        del images[i:i + 2]
    own = os.path.join(HERE, '..', 'images')
    images = images or sorted(os.path.join(own, f) for f in os.listdir(own) if f.endswith('.pgm'))

    def one(p):
        p = os.path.abspath(p)
        name = os.path.basename(p)[:-4]
        store = os.path.join(HERE, 'expected-hough', name + '.txt')
        if ref:
            text = subprocess.run([ref, name + '.png', '1', *LIMITS], cwd=os.path.dirname(p), capture_output=True, text=True).stdout
            text = ''.join(l + '\n' for l in text.splitlines() if l and not l.startswith('TIME'))
            if os.path.samefile(os.path.dirname(p), own):
                os.makedirs(os.path.dirname(store), exist_ok=True)
                open(store, 'w').write(text)
        else:
            text = open(store).read()
        want = fields(text, '')
        r = subprocess.run([gui, root, relative(os.path.join(HERE, '..', 'build', 'hough_test.glon'), root), relative(p, root)],
                           capture_output=True, text=True, timeout=1500)
        got = fields(r.stdout, 'GUI ')
        bad = [l for l in r.stdout.splitlines() if l.startswith('FAIL')]
        if r.returncode or not r.stdout.rstrip().endswith('DONE'):
            bad.append('exit %d %s' % (r.returncode, r.stderr[-300:]))
        below, n = 0, 0
        for k in ['edges', 'bw', 'size', 'acc', 'max', 'space 1', 'space 6'] + ['lines ' + l for l in LIMITS]:
            exp = want.get(k)
            if k.startswith('space'):
                c = k[6:]
                b, other = map(int, want['below ' + c].split())
                below += b
                if other or (b == 0 and want['whole ' + c] != exp):
                    bad.append('%s: RedCV differs from the exact answer in %d other cells' % (k, other))
                exp = want['whole ' + c]
            n += 1
            if got.get(k) != exp:
                bad.append('%s: Glon %.80r, RedCV %.80r' % (k, got.get(k), exp))
        count = '/'.join(want['lines ' + l].split()[0] for l in LIMITS)
        return name, n, count, below, bad, r.stdout

    failed = 0
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        for name, n, count, below, bad, out in ex.map(one, images):
            print('%-8s %3d comparisons, %d differ; %s lines at %s; %d grey cells where RedCV loses 1 to rounding'
                  % (name, n, len(bad), count, '/'.join(LIMITS), below), flush=True)
            for x in bad[:12]:
                print('   ', x)
            if '--times' in os.environ.get('HOUGH', ''):
                print('\n'.join('    ' + l for l in out.splitlines() if l[:4] in ('TIME', 'STEP', 'MAXR', 'CODE')))
            failed += bool(bad)
    return failed != 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
