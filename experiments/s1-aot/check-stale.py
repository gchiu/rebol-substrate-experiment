#!/usr/bin/env python3
"""check-stale.py [aot.sh | aot.py] -- is a translation that no longer fits noticed, by aot.sh (the default) or aot.py and by the program,
and is making it again reproducible?  Works in copies of the repository; about a minute, and for aot.sh longer without $GLON (translator.sh)."""
import filecmp, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
T = tempfile.mkdtemp(prefix='aot-stale-'); A, B = T + '/a', T + '/somewhere/else/b'
TOOL = (sys.argv[1:] or ['aot.sh'])[0]; RUN = ['sh'] if TOOL == 'aot.sh' else [sys.executable]
files = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=R, capture_output=True, text=True).stdout.splitlines()
for root in A, B:
    for f in files:
        if f.startswith(('demo/', 'modules/', 'experiments/glon-deflate/', 'experiments/s1-', 'profiles/', 'scripts/', 'glon-lib/', 'jupyter/')) or '/' not in f:
            os.makedirs(os.path.dirname(root + '/' + f), exist_ok=True); shutil.copy(R + '/' + f, root + '/' + f)
RECIPE = 'experiments/s1-aot/recipes/stale.aot'
ONE = '[ first: masm 0 [ LIT %d ARITY 1 EXIT ] s/print s/from-int first ]\n'
for root in A, B:
    open(root + '/one.glon', 'w').write(ONE % 112)
    open(root + '/two.glon', 'w').write('[ second: masm 0 [ LIT 240 ARITY 1 EXIT ] s/print s/from-int second ]\n')
    open(root + '/' + RECIPE, 'w').write('program glon\nsource glon.c r0_s1_session.c r0_s1_show.c r0_s1_runtime.c\napp one demo/shop/strings-ext.glon one.glon\n')
bad = 0


def say(what, ok, *detail):
    global bad
    bad += not ok; print('%-4s %s' % ('ok' if ok else 'FAIL', what), *([] if ok else detail), flush=True)


def aot(root, *a):
    p = subprocess.run([*RUN, root + '/experiments/s1-aot/' + TOOL, a[0], root + '/' + RECIPE, root + '/out', *a[1:]], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def run(*files, **env):
    p = subprocess.run([A + '/out/glon', 'demo/shop/strings-ext.glon', *files], cwd=A, capture_output=True, text=True, env=dict(os.environ, **env))
    return p.stdout.replace('#[func]\n', ''), p.stderr


def edit(name, old, new, root=A):
    s = open(root + '/' + name).read()
    if old not in s: sys.exit('%s: no %r' % (name, old))
    open(root + '/' + name, 'w').write(s.replace(old, new, 1))


for root, (r, t) in zip((A, B), ThreadPoolExecutor(2).map(lambda root: aot(root, 'build'), (A, B))):
    say('built in ' + root[len(T):], r == 0 and 'one          current' in t, t)
say('the same translation in both places, byte for byte', filecmp.cmp(A + '/out/blocks.h', B + '/out/blocks.h', False))
say('and the same program', filecmp.cmp(A + '/out/glon', B + '/out/glon', False))
r, t = aot(A, 'build'); say('built again: nothing changes', r == 0 and 'unchanged' in t, t)
r, t = aot(A, 'check'); say('check: current', r == 0 and 'current:' in t, t)
o, e = run('one.glon'); say('the program runs and says nothing', o == '7\n' and not e, o, e)
o, e = run('one.glon', S1_AOT_REPORT='1'); say('asked, it says current', 's1-aot: current' in e and 'nearest to one' in e, e)

o, e = run('one.glon', 'two.glon'); say('more masm than translated: INCOMPLETE', o == '7\n15\n' and 'INCOMPLETE' in e, o, e)
o, e = run('two.glon', 'one.glon'); say('loaded in another order: STALE, right answers', o == '15\n7\n' and 'STALE: the application' in e, o, e)
o, e = run('two.glon', S1_AOT_REPORT='0'); say('told to be quiet, it is', o == '15\n' and not e, o, e)
o, e = run('two.glon', S1_AOT_LOG=T + '/log'); say('or writes to a file', not e and 'STALE' in open(T + '/log').read(), e)

open(A + '/one.glon', 'w').write(ONE % 128)
o, e = run('one.glon'); say("the application's masm edited: STALE, the new answer", o == '8\n' and 'STALE: the application' in e, o, e)
r, t = aot(A, 'check'); say('check: STALE', r == 1 and 'STALE' in t, t)
r, t = aot(A, 'build'); say('built: made again, current', r == 0 and 'made again' in t and 'one          current' in t, t)

shutil.copy(A + '/out/blocks.h', T + '/old.h')
edit('r0_s1_runtime.c', '\n    asm_drop();\n', '\n    asm_dup(); asm_drop(); asm_drop();\n')
r, t = aot(A, 'check'); say('the evaluator edited: check says STALE', r == 1 and 'STALE' in t, t)
S = 'glon.c r0_s1_session.c r0_s1_show.c r0_s1_runtime.c'.split()
subprocess.run(['cc', '-std=gnu17', '-fwrapv', '-O1', '-w', '-I.', *S, '-DS1_FROZEN_SOURCE="%s/s1.c"' % A, '-DS1_AOT_BLOCKS="%s/old.h"' % T,
                'experiments/s1-aot/s1_aot.c', '-o', A + '/out/glon'], cwd=A, check=True)
o, e = run('one.glon'); say('a program made with the old translation: STALE, right answer', o == '8\n' and "STALE: Glon's evaluator" in e, o, e)
r, t = aot(A, 'build'); say('built: made again, current', r == 0 and 'made again' in t, t)
if TOOL == 'aot.sh': edit('experiments/s1-aot-glon/write.glon', ';; write.glon', ';; edited.  write.glon')
else: edit('experiments/s1-aot/translate.py', 'import hashlib, sys', 'import hashlib, sys  # edited')
r, t = aot(A, 'check'); say('a comment in the translator edited, the same text comes out: current', r == 0 and 'current:' in t, t)
if TOOL == 'aot.sh': edit('experiments/s1-aot-glon/write.glon', 'line "#endif"', 'line "/* edited */" line "#endif"')
else: edit('experiments/s1-aot/translate.py', "w('#endif')", "w('/* edited */'); w('#endif')")
r, t = aot(A, 'check'); say('the translator edited, another text comes out: check says STALE', r == 1 and 'STALE' in t, t)
shutil.rmtree(T); sys.exit(bad != 0)
