#!/usr/bin/env python3
"""where.py BUILD WORK [ROUNDS] -- does newly loaded MASM run on S1, or as native code?  The step of the traffic simulation, as a module, on four back ends:
frozen S1, the fast interpreter, a native Glon that was built without the module, and one that was built from the image with the module in it.  Then the
second one again with the module loaded once more, so that its tables are in other places.  Says how many of the translated blocks are in use (s1_aot.c
counts them when a program ends), and the time of 200 steps, less that of loading alone."""
import os, re, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); sys.path[:0] = [UP]; import measure as m
build, work = map(os.path.abspath, sys.argv[1:3]); rounds = int((sys.argv[3:] or [5])[0]); os.makedirs(work, exist_ok=True); os.chdir(work)
P = build + '/profile'; frozen = '-DS1_FROZEN_SOURCE="%s/s1_profile.c"' % P; dump = [frozen, m.A + '/code_dump.c']; glon = build + '/run/glon'
if not os.path.exists('glon-lib'): os.symlink(build + '/run/glon-lib', 'glon-lib')
def write(name, text): open(name, 'w').write(text); return name
def python(*a): return subprocess.run([sys.executable, *a], check=True, capture_output=True, text=True).stdout
def image(name, *cmd): subprocess.run(cmd, env=dict(os.environ, S1_DUMP=os.path.abspath(name + '.txt')), check=True, stdout=subprocess.DEVNULL)
source = open(m.PLACE['nasch']).read(); steps = write('steps.glon', source[:source.index('\n]\n', source.index('nasch-step: func')) + 3] + 'none\n]\n'); write('nasch.glon', source)
python(UP + '/reference.py', 'steps.glon', 'steps.masm'); python(H + '/image.py', glon, 'steps.masm', 'steps.module')
base = [UP + '/support.glon', UP + '/link.glon', H + '/arena.glon', H + '/modules.glon', 'nasch.glon']; once, twice = base + ['steps.module'], base + ['steps.module', 'steps.module']
STEPS = "nasch-init-seed 1 nasch-init loop/range 'i 0 200 [ nasch-step ]"; none = write('none.glon', '[ nasch-seed ]')
def calls(n): return write('calls%d.glon' % n, '[ %s nasch-seed ]' % ' '.join([STEPS] * n))
W = os.path.abspath('.') + '/'
m.cc(W + 'frozen', P, *m.RUNTIME, P + '/s1_profile.c'); m.cc(W + 'fast', P, *m.RUNTIME, frozen, 'experiments/s1-fast/s1_fast.c'); m.cc(W + 'dump', P, *m.RUNTIME, *dump); m.cc(W + 'evaluator', P, m.A + '/evaluator.c', *m.RUNTIME[1:], *dump)
image('evaluator', W + 'evaluator'); image('with', W + 'dump', *once, none); image('without', W + 'dump', *base, none)
for name in 'with', 'without':
    python(m.A + '/translate.py', name + '.h', '--evaluator', 'evaluator.txt', '%s=%s.txt' % (name, name)); m.cc(W + name, P, *m.RUNTIME, frozen, '-DS1_AOT_BLOCKS="%s%s.h"' % (W, name), m.A + '/s1_aot.c')
print('| back end | functions | 200 steps, ms | translated blocks in use, of the MASM |\n|---|---|---|---|'); said = set()
for label, back, files, n in [(b, b, base, 1) for b in ('frozen', 'fast', 'without')] + [('frozen', 'frozen', once, 15), ('fast', 'fast', once, 15), ('native, built without the module', 'without', once, 15), ('native, built with it', 'with', once, 15), ('native, built with it; loaded twice', 'with', twice, 15)]:
    f = calls(n); runs = [m.once([W + back, *files, f]) for _ in range(rounds)]; load = min(m.once([W + back, *files, none])[0] for _ in range(rounds)); said |= {r[1] for r in runs if 's1-aot' not in r[1]}
    p = subprocess.run([W + back, *files, f], capture_output=True, text=True, env=dict(os.environ, S1_AOT_REPORT='1')); said.add(p.stdout.split('\n')[-2]); used = re.search(r'(\d+) of its (\d+) blocks', p.stderr)
    print('| %s | %s | %.2f | %s |' % ({'without': 'native'}.get(label, label), 'evaluated' if files is base else 'the module', (min(r[0] for r in runs) - load) / n * 1000, '%s of %s' % used.groups() if used else '-' if back in ('frozen', 'fast') else p.stderr.strip().replace('\n', ' ')[-160:]), flush=True)
assert len(said) == 1, said
