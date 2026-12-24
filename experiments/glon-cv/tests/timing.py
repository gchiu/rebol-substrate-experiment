#!/usr/bin/env python3
"""timing.py KERNEL_TEST ROOT -- the applications' routines that a masm word
can hold, on a 64 x 64 matrix (hough: 32 white
pixels of 8 x 8, 180 votes each), by target: time and code cells."""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import methodc  # noqa: E402
LIBS = ['jupyter/prelude.glon', 'demo/shop/strings.glon', 'demo/shop/strings-ext.glon', 'demo/shop/list.glon']
CASES = [('threshold', 'src dst 4096 127 255 0', 4096), ('border', 'bits 64 64 255 dst', 4096), ('find', 'src 0 1 4096 999', 4096),
         ('pgm-row', 'line 0 3072 dst 0 4096 255', 3072), ('mark', 'dst marks 4096 255', 4096),
         ('chain-code', 'blank 64 999 255', 1), ('next', '64 999 7', 1),
         ('convolve', 'src dst 64 64 src 3', 4096), ('largest', 'src 4096', 4096), ('grey-votes', 'src dst 4096 255 2', 4096),
         ('at-least', 'src 0 4096 999', 4096), ('peak?', 'src 8 4 90 255', 81), ('hough', 'src dst 8 8 127 src src 8796093022208 8192', 5760)]
WORDS = '''[ grow: func [s n] [ either < n 2 [ s ] [ grow s/+ s s / n 2 ] ]
 bytes: grow mk-string [ 0 200 127 128 255 3 90 131 ] 1024
 mk: func [x] [ s/+ x mk-string [] ] zero: grow mk-string [ 0 0 0 0 0 0 0 0 ] 1024
 src: mk bytes dst: mk bytes bits: mk bytes blank: mk zero marks: mk zero line: grow "12 200 7 255 " 256
 ]'''


def main(a):
    kt, root = os.path.abspath(a[0]), os.path.abspath(a[1])
    src = ''.join(open(os.path.join(HERE, '..', f)).read() + '\n' for f in ('common.method', 'contour.method', 'hough.method'))
    parts = {}
    for x in src.split('\nroutine ')[1:]:
        parts.setdefault(x.split()[0][3:], 'routine ' + x + '\n')
    print('%-12s %8s | %10s %10s %10s | %8s %8s | cells' % ('routine', 'elements', 'masm ms', 'plain ms', 'checked ms', 'plain/m', 'checked/m'))
    for name, args, n in CASES:
        t = {}
        for target in ('masm', 'plain', 'checked'):
            out, helpers = methodc.compile_source(parts[name], [] if target == 'masm' else ['all'], target == 'checked')
            text = '[ ' + '\n'.join([h for _, _, h in helpers] + [c.glon() for c in out]) + ' ]'
            if target == 'masm':
                cells = out[0].cells()
            with tempfile.TemporaryDirectory() as d:
                f = [os.path.join(d, x) for x in ('w.glon', 'r.glon')]
                open(f[0], 'w').write(WORDS)
                open(f[1], 'w').write(text)
                call = 'cv/%s %s' % (name, args)
                r = subprocess.run([kt] + LIBS + f + ['-t', 'x', '30' if target == 'masm' or n == 1 else '3', call], cwd=root,
                                   capture_output=True, text=True, timeout=170)
                m = re.search(r'best ([\d.]+)', r.stdout)
                if not m:
                    sys.exit(r.stdout[-500:])
                t[target] = float(m[1])
        print('%-12s %8d | %10.3f %10.3f %10.3f | %8.0f %8.0f | %d' % (name, n, t['masm'], t['plain'], t['checked'],
              t['plain'] / max(t['masm'], .001), t['checked'] / max(t['masm'], .001), cells))


if __name__ == '__main__':
    main(sys.argv[1:])
