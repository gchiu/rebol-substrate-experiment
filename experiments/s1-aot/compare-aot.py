#!/usr/bin/env python3
"""compare-aot.py WORK [faults | RECIPE...] -- aot.sh, without Python, against aot.py: for each recipe the same translation and the same program, byte for byte, and what
is printed is the same as without native code.  Then faults are planted, and aot.sh must notice each: exit 1, a reason, and no program left.  $GLON as for
translator.sh.  All recipes and ../s1-aot-glon/translator.aot if none is given."""
import os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..'); W = os.path.abspath(sys.argv[1]) if sys.argv[1:] else sys.exit(__doc__)
sys.path.insert(0, H); import aot
os.makedirs(W, exist_ok=True); bad = 0
recipes = [os.path.abspath(r) for r in sys.argv[2:] if r != 'faults'] if sys.argv[2:] else sorted(H + '/recipes/' + f for f in os.listdir(H + '/recipes')) + [H + '/../s1-aot-glon/translator.aot']


def say(what, ok, detail=''):
    global bad
    bad += not ok; print('%-4s %-58s %s' % ('ok' if ok else 'FAIL', what, detail), flush=True)


def run(*a, **env): return subprocess.run(a, capture_output=True, text=True, errors='replace', cwd=R, env=dict(os.environ, **env))
def read(f): return open(f, 'rb').read() if os.path.exists(f) else None


def one(r):
    n = os.path.basename(r)[:-4]; c = aot.recipe(r); a, b = W + '/sh/' + n, W + '/py/' + n; out = W + '/now/' + n          # both build in one place, since the program holds its name
    for tool, keep in (['sh', H + '/aot.sh'], a), ([sys.executable, H + '/aot.py'], b):
        shutil.rmtree(out, True); shutil.rmtree(keep, True); p = run(*tool, 'build', r, out)
        if p.returncode: return n, False, ' '.join(tool) + ': ' + (p.stdout + p.stderr)[-600:]
        os.makedirs(os.path.dirname(keep), exist_ok=True); os.rename(out, keep)
    x, y = [(read(d + '/blocks.h'), read('%s/%s' % (d, c['program'][0]))) for d in (a, b)]
    if not all(x) or x != y: return n, False, 'blocks.h %s, program %s' % tuple('the same' if p == q else 'not the same' for p, q in zip(x, y))
    # against the frozen S1, not against the other translator
    s1, inc = aot.s1_of(c, a); aot.sh(['cc', *aot.FLAGS, '-O2', *c['flags'], *inc, *c['source'], s1, '-o', a + '/frozen']); lines = 0
    for name, args in c['app']:
        p, q = (run('%s/%s' % (a, f), *args) for f in (c['program'][0], 'frozen'))
        timing = lambda t: re.sub(r'\d+(\.\d+)?(?= *(ns|us|ms|s|x|%|M|k)\b)|(?<=/sec    = )\d+|\d+\.\d+', '#', t); u, v = timing(p.stdout).split('\n'), timing(q.stdout).split('\n')
        lines += len(v) - 1
        if p.returncode != q.returncode or [' '.join(l.split()) for l in u] != [' '.join(l.split()) for l in v]: return n, False, 'prints something else than on frozen S1: ' + next((repr(s) for s in zip(u, v) if s[0] != s[1]), 'more')
    return n, lines > 0 or n == 'translator', '%s, %d bytes of program, %d lines printed as on frozen S1' % (aot.id_in('%s/%s' % (a, c['program'][0])), len(x[1]), lines)


with ThreadPoolExecutor(2) as pool:
    for n, ok, detail in pool.map(one, recipes): say(n, ok, detail)

fib = open(H + '/recipes/fib.aot').read(); d = W + '/faults'; shutil.rmtree(d, True); os.makedirs(d)
def script(name, text): open(d + '/' + name, 'w').write('#!/bin/sh\n' + text); os.chmod(d + '/' + name, 0o755); return d + '/' + name
def recipe(name, text): open(d + '/' + name, 'w').write(text); return d + '/' + name
good = recipe('good.aot', fib); T = 'sh %s/../s1-aot-glon/translate-glon "$@"' % H; J = 'case "$*" in *%s*) exit 0 ;; esac; exec cc "$@"'
FAULTS = [                                                       # what, the recipe, the environment, arguments
    ('the translator answers 0 and makes nothing', good, {'S1_AOT_TRANSLATE': script('t0', 'echo done')}),
    ('the translator makes an empty file', good, {'S1_AOT_TRANSLATE': script('t1', ': > "$1"')}),
    ('the translator makes half a file', good, {'S1_AOT_TRANSLATE': script('t2', T + '; head -c 90000 "$1" > "$1.x"; mv "$1.x" "$1"')}),
    ('a translation with a digit changed', good, {'S1_AOT_TRANSLATE': script('t3', T + "; sed '9s/1/2/' \"$1\" > \"$1.x\"; mv \"$1.x\" \"$1\"")}),
    ('the translator fails', good, {'S1_AOT_TRANSLATE': script('t4', T + '; exit 1')}),
    ('the translation of another program, whole', good, {'S1_AOT_TRANSLATE': script('t5', 'sh %s/../s1-aot-glon/translate-glon "$1" --evaluator %s/other.txt' % (H, d))}),
    ('the Glon that runs the translator does nothing', good, {'GLON': '/bin/true'}),
    ('that Glon is not there', good, {'GLON': d + '/nowhere'}),
    ('the C compiler answers 0 and makes nothing', good, {'HOSTCC': script('c0', 'exit 0')}),
    ('no C compiler', good, {'HOSTCC': d + '/nowhere'}),
    ('the last C compiler answers 0 and makes nothing', good, {}, '--cc', script('c1', J % 's1_aot.c')),
    ('the last C compiler fails', good, {}, '--cc', script('c2', 'exit 1')),
    ('a word that no recipe has', recipe('r1', fib + 'python yes\n'), {}), ('no source', recipe('r2', 'program fib\napp fib\n'), {}),
    ('a source that is not there', recipe('r3', fib.replace('source  ', 'source nowhere.c ')), {}), ('a profile that is not there', recipe('r4', fib + 'profile nowhere\n'), {}),
    ('quotes in a recipe', recipe('r5', fib + 'app x "a b"\n'), {}), ('an application that fails', recipe('r6', 'program glon\nsource glon.c r0_s1_session.c r0_s1_show.c r0_s1_runtime.c\napp x nowhere.glon\n'), {})]
# another program's code: an image of two instructions
open(d + '/other.txt', 'w').write('259\n0\n5\n7\n')
def fault(k):
    what, r, env, *more = FAULTS[k]; out = '%s/%d' % (d, k); os.makedirs(out); open(out + '/fib', 'w').write('left from before')
    p = run('sh', H + '/aot.sh', 'build', r, out, *more, **env); left = read(out + '/fib')
    said = p.stderr.strip().split('\n')[-1]; whole = left and left != b'left from before'
    return what, p.returncode == 1 and bool(said) and 'built' not in p.stdout and not whole, said[:110]
if len(sys.argv) == 2 or sys.argv[2] == 'faults':
    with ThreadPoolExecutor(4) as pool:
        for what, ok, said in pool.map(fault, range(len(FAULTS))): say('noticed: ' + what, ok, said)
    p = run('sh', H + '/evaluators.sh', W + '/ev'); names = {'default'} | {f[:-8] for f in os.listdir(R + '/profiles') if f.endswith('.profile')}
    made = {f[:-2] for f in os.listdir(W + '/ev') if f.endswith('.h')}; say('evaluators.sh makes one file for each profile', p.returncode == 0 and made == names and len(names) == 9, '%d of %d' % (len(made), len(names)))
    p = run('sh', H + '/evaluators.sh', W + '/ev', GLON='/bin/true'); made = [f for f in os.listdir(W + '/ev') if f.endswith('.h')]; say('evaluators.sh with a Glon that does nothing: exit 1, no file left', p.returncode == 1 and not made)
print('all as expected' if not bad else '%d WRONG' % bad); sys.exit(bad > 0)
