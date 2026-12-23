#!/usr/bin/env python3
"""parity.py GUI_TEST ROOT [--record REFERENCE] [IMAGE.pgm ...]

Runs the contour application (tests/gui_test) on each image and compares its
fields and border list with what RedCV itself computed: tests/expected/NAME.txt,
written by --record from reference/reference.red's binary (which reads
IMAGE.png).  The chain code is compared by a hash, and so is the border list.

Where the foreground touches the last line, RedCV looks for its south
neighbours past the end of the matrix and the answer depends on what is in
memory (its count changes from run to run), so there only the border above
the last line is compared, not the full count, chain code or perimeter.
Images outside images/ need --record and are not stored."""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = ('WB1', 'WB0', 'BW0', 'BW1')


def relative(p, root):
    """the host takes forward slashes only, on Windows too"""
    return os.path.relpath(p, root).replace(os.sep, '/')


def reference(ref, png):
    d = {}
    for m in MODES:
        out = subprocess.run([ref, os.path.basename(png), m[:2], '1', m[2]], cwd=os.path.dirname(png) or '.',
                             capture_output=True, text=True, timeout=60).stdout
        for l in out.splitlines():
            k, _, v = l.partition(' ')
            if k != 'TIME':
                d[m, k] = v.strip()
    return d


def codehash(s):
    b = 0
    for c in s:
        b = (b * 31 + ord(c)) % 1000003
    return b


def main(a):
    gui, root, ref, images = a[0], os.path.abspath(a[1]), None, a[2:]
    if '--record' in images:
        i = images.index('--record')
        ref = images[i + 1]
        del images[i:i + 2]
    own = os.path.join(HERE, '..', 'images')
    images = images or sorted(os.path.join(own, f) for f in os.listdir(own) if f.endswith('.pgm'))

    def one(p):
        name = os.path.basename(p)[:-4]
        store = os.path.join(HERE, 'expected', name + '.txt')
        mine = os.path.samefile(os.path.dirname(os.path.abspath(p)), own)
        if ref:
            want = reference(ref, os.path.abspath(p)[:-4] + '.png')
            if mine:
                os.makedirs(os.path.dirname(store), exist_ok=True)
                with open(store, 'w') as f:
                    f.writelines('%s %s %s\n' % (m, k, v) for (m, k), v in want.items())
        else:
            want = {}
            for l in open(store):
                m, k, v = (l.rstrip('\n').split(' ', 2) + [''])[:3]
                want[m, k] = v
        r = subprocess.run([gui, root, relative(os.path.join(HERE, '..', 'build', 'contour_test.glon'), root),
                            relative(os.path.abspath(p), root)], capture_output=True, text=True, timeout=170)
        bad = [l for l in r.stdout.splitlines() if l.startswith('FAIL')]
        if r.returncode or not r.stdout.rstrip().endswith('DONE'):
            bad.append('exit %d %s' % (r.returncode, r.stderr[-300:]))
        n = undefined = 0
        for l in r.stdout.splitlines():
            if not l.startswith('GUI '):
                continue
            _, m, k, v = (l.split(' ', 3) + [''])[:4]
            w = lambda x: want.get((m, x), 'missing')
            L, R, U, D = [w(x).split() for x in ('left', 'right', 'up', 'down')]
            exp = {'surface': w('surface') + ' pixels', 'perimeter': w('perimeter') + ' pixels',
                   'status': w('border') + ' border pixels', 'inner': w('inner'), 'hash': w('border-hash'),
                   'codehash': str(codehash(w('codes'))),
                   'tl': L[0] + 'x' + U[1], 'tr': R[0] + 'x' + U[1], 'bl': L[0] + 'x' + D[1], 'br': R[0] + 'x' + D[1]}
            if k in ('status', 'perimeter', 'codehash') and exp['status'] != w('inner') + ' border pixels':
                undefined += 1
                continue
            if k in exp:
                n += 1
                if v.strip().replace('\u00d7', 'x') != exp[k]:
                    bad.append('%s %s: Glon %.80r, RedCV %.80r' % (m, k, v, exp[k]))
        return name, n, undefined, bad

    failed = 0
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        for name, n, undefined, bad in ex.map(one, images):
            print('%-8s %3d comparisons, %d differ (%d undefined in RedCV)' % (name, n, len(bad), undefined))
            for x in bad[:12]:
                print('   ', x)
            failed += bool(bad)
    return failed != 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
