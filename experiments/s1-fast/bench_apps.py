#!/usr/bin/env python3
"""bench_apps.py BIN ROOT [ROUNDS] -- unrelated Glon programs on frozen S1 and on the fast backend.

BIN is build_apps.sh's output, ROOT the repository (or a copy of the files named here).
The two run in turn, one at a time; the best of ROUNDS is kept.  What they print must be
the same, times apart.  "time" is the program's own clock where it has one (the work
without loading), otherwise the whole process, loading included."""
import os, re, subprocess, sys, time
B, R = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ROUNDS = int(sys.argv[3]) if len(sys.argv) > 3 else 5
X = '.exe' if os.name == 'nt' else ''
LX = 'experiments/glon-latex/'
JS = 'glon-lib/strings-ext.glon modules/json.glon tests/json-j2/reference.glon tests/json-j2/tests.glon'
DF = 'experiments/glon-deflate/'

APPS = [   # what, program, arguments, its own time
    ('fib 25: recursion', 'fib', '', r'fib 25.*?min[= ]+([\d.]+)'),
    ('traffic: 25 cars, 300 steps', 'traffic', '300 25', r'simulation\s*=\s*([\d.]+) ms'),
    ('LaTeX to MathML, its tests', 'glon', LX + 'latex.glon ' + LX + 'test-helpers.glon ' + LX + 'latex-tests.glon', None),
    ('JSON, its J2 tests', 'glon-large', JS, None),
    ('DEFLATE, its unit tests', 'glon', 'demo/shop/strings-ext.glon ' + DF + 'f2buf.glon ' + DF + 'inflate.glon ' + DF + 'tests/unit-tests.glon', None),
    ('Patrol, the game\'s rules', 'patrol', '', None),
    ('Kaka, the game\'s rules', 'kaka', '', None),
]
NOISE = re.compile(r'[\d.]+ ?(ms|s)\b|(min|median|max|raw|ms/tick|updates/sec|sim_sec/wall|init|source load|simulation).*')


def plain(kind, prog, args, own):
    t = time.perf_counter()
    p = subprocess.run([os.path.join(B, kind, prog + X)] + args.split(), cwd=R, capture_output=True, text=True, errors='replace', timeout=600)
    t = (time.perf_counter() - t) * 1000
    text = p.stdout
    if p.returncode: sys.exit('%s failed (%d)\n%s' % (prog, p.returncode, (text + p.stderr)[-600:]))
    if own:
        m = re.search(own, text, re.S)
        if not m: sys.exit(prog + ': no time in\n' + text[-600:])
        t = float(m.group(1)) * (1 if 'ms' in own else 1000)
    return t, NOISE.sub('', text)


rows = [(w, lambda k, p=p, a=a, o=o: plain(k, p, a, o)) for w, p, a, o in APPS]
if __name__ == '__main__':
    bad = 0
    print('%-32s %10s %10s %7s  %s' % ('program', 'frozen ms', 'fast ms', 'times', 'same output'))
    for what, f in rows:
        best = {}
        for _ in range(ROUNDS):
            for k in ('frozen', 'fast'):
                t, out = f(k)
                best[k] = min(best.get(k, (1e30, 0)), (t, 0))
                best[k + ' out'] = out
        same = best['frozen out'] == best['fast out']; bad += not same
        a, b = best['frozen'][0], best['fast'][0]
        print('%-32s %10.1f %10.1f %7.2f  %s' % (what, a, b, a / b, 'yes' if same else 'NO'), flush=True)
    sys.exit(bad != 0)
