#!/usr/bin/env python3
"""excluded.py GUI_TEST ROOT EDGES IMAGE.pgm ... -- the comparisons that
parity.py leaves out, settled.

EDGES is reference/edges.red's binary.  For each image and each setting whose
foreground touches the last line, four answers are compared:

  raw    RedCV as the sample runs it, with the memory it read past its matrices
  zero   RedCV's same routines, with zeros in that memory
  model  the border check and trace written here from rcvFreeman.red, given
         either memory (it shares nothing with contour.method or the compiler)
  Glon   the application's fields

and must agree as raw = model(what RedCV read), zero = model(zeros) = Glon."""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parity import MODES, codehash  # noqa: E402

STEP = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def relative(p, root):
    """the host takes forward slashes only, on Windows too"""
    return os.path.relpath(p, root).replace(os.sep, '/')


def binary(pgm, mode):
    t = [x for l in open(pgm) if not l.startswith('#') for x in l.split()]
    w, h, top = int(t[1]), int(t[2]), int(t[3])
    white = [int(v) * 255 // top > 127 for v in t[4:]]
    return w, h, [int(v == (mode == 'BW')) for v in white]


def border(b, w, h, fg, tail):
    back, cell = (1 if fg == 0 else 0), (lambda p: b[p] if p < w * h else tail[p - w * h])
    out = []
    for y in range(h):
        for x in range(w):
            p = y * w + x
            if b[p] != fg:
                continue
            if x == 0 or b[p - 1] == back or y == 0 or b[p - w] == back:
                out.append(p)
            elif cell(p + 1) == back or y == w or (y < w and cell(p + w) == back):
                out.append(p)
    return out


def trace(marks, w, h, tail, head=None):
    # the w + 1 cells before the matrix: only their being 255 would matter
    v = list(head or [0] * (w + 1)) + [0] * (w * h) + list(tail)
    for p in marks:
        v[w + 1 + p] = 255
    x, y = marks[0] % w, marks[0] // w
    codes = ''
    for _ in range(len(marks) - 1):
        d = -1
        for k, (dx, dy) in enumerate(STEP):
            if v[w + 1 + (y + dy) * w + x + dx] == 255:
                d = k
                break
        v[w + 1 + y * w + x] = 0
        if d >= 0:
            codes += str(d)
            x, y = x + STEP[d][0], y + STEP[d][1]
    return codes


def main(a):
    gui, root, edges, images = a[0], os.path.abspath(a[1]), a[2], a[3:]
    app = relative(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'contour_test.glon'), root)

    def one(pgm):
        name, rows, total, bad = os.path.basename(pgm)[:-4], [], 0, []
        out = subprocess.run([gui, root, app, relative(os.path.abspath(pgm), root)], capture_output=True, text=True).stdout
        runs, g = [], {}
        for l in out.splitlines():
            if l.startswith('GUI '):
                _, m, k, v = (l.split(' ', 3) + [''])[:4]
                if k == 'source':
                    g = {}
                    runs.append((m, g))
                g[k] = v
        for m in MODES:
            r = {}
            for l in subprocess.run([edges, os.path.basename(pgm)[:-4] + '.png', m[:2], m[2]], cwd=os.path.dirname(os.path.abspath(pgm)),
                                    capture_output=True, text=True).stdout.splitlines():
                k, _, v = l.partition(' ')
                r[k] = v.strip()
            ints = lambda k: [int(x) for x in r.get(k, '').split()]
            w, h, b = binary(pgm, m[:2])
            raw, zero = ints('raw-border'), ints('zero-border')
            last = (h - 1) * w
            fg = int(m[2])
            if not any(v == fg for v in b[last:]):
                continue
            mine = [x for x in runs if x[0] == m]
            zeros = [0] * (w + 1)
            mz, mr = border(b, w, h, fg, zeros), border(b, w, h, fg, ints('raw-b-tail'))
            cz, cr = trace(mz, w, h, zeros), trace(mr, w, h, ints('raw-v-tail'), ints('raw-v-head') if len(ints('raw-v-head')) == w + 1 else None)
            says = {'raw border = model': raw == mr, 'raw codes = model': r['raw-codes'] == cr,
                    'zero border = model': zero == mz, 'zero codes = model': r['zero-codes'] == cz,
                    'zeros stayed zero': ints('zero-b-tail') == zeros and not any(ints('zero-v-tail-after'))}
            for _, g in mine:
                total += 3
                says['Glon count = zero'] = g['status'] == '%d border pixels' % len(zero)
                says['Glon codes = zero'] = g['codehash'] == str(codehash(r['zero-codes']))
                says['Glon perimeter = zero'] = g['perimeter'] == '%d pixels' % len(r['zero-codes'])
                bad += ['%s: %s' % (m, k) for k, ok in says.items() if not ok]
            rows.append('    %s %5d border pixels with zeros, %5d as RedCV ran (all %d differences on the last line: %s); codes %s'
                        % (m, len(zero), len(raw), len(set(zero) ^ set(raw)), 'yes' if all(p >= last for p in set(zero) ^ set(raw)) else 'NO',
                           'the same' if r['raw-codes'] == r['zero-codes'] else 'differ, %d and %d' % (len(r['zero-codes']), len(r['raw-codes']))))
        return name, total, rows, bad

    n = failed = 0
    with ThreadPoolExecutor(3) as ex:
        for name, total, rows, bad in ex.map(one, images):
            print('%-8s %2d excluded comparisons, %d not confirmed' % (name, total, len(bad)))
            print('\n'.join(rows + ['      FAIL ' + x for x in bad]))
            n += total
            failed += len(bad)
    print('%d excluded comparisons confirmed, %d failures' % (n, failed) if not failed else '%d failures' % failed)
    return failed != 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
