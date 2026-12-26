#!/usr/bin/env python3
"""native.py BUILD WORK -- makes WORK/native, a run/glon with a native back end (../../s1-aot) that has blocks for the code of one module in the arena.
test.py then runs on it as on any other: modules are put over that code all the time, so its native blocks must be dropped when they are no longer right."""
import os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); sys.path[:0] = [UP, UP + '/../s1-aot']; import measure as m
build, work = map(os.path.abspath, sys.argv[1:]); os.makedirs(work, exist_ok=True)
src = open(H + '/test.py').read(); ns = {'__file__': H + '/test.py', '__name__': 'test'}; exec(compile(src.replace('\nmain()\n', '\n'), 'test.py', 'exec'), ns)
P = build + '/profile'; frozen = '-DS1_FROZEN_SOURCE="%s/s1_profile.c"' % P; dump = [frozen, m.A + '/code_dump.c']
if not os.path.exists(work + '/glon-lib'): os.symlink(build + '/run/glon-lib', work + '/glon-lib')
m.cc(work + '/dump', P, *m.RUNTIME, *dump); m.cc(work + '/evaluator', P, m.A + '/evaluator.c', *m.RUNTIME[1:], *dump)
k = ns['Maker'](build + '/run/glon', work + '/files'); a = k.file(ns['V1']); module = k.module(a)[0]; ask = k.file('[ sum 5 odd 0 ]')
def image(name, *cmd): subprocess.run(cmd, env=dict(os.environ, S1_DUMP='%s/%s.txt' % (work, name)), check=True, stdout=subprocess.DEVNULL)
image('evaluator', work + '/evaluator'); image('module', work + '/dump', *ns['NEEDS'], k.file(ns['POISON']), a, module, ask)
subprocess.run([sys.executable, m.A + '/translate.py', work + '/native.h', '--evaluator', work + '/evaluator.txt', 'module=%s/module.txt' % work], check=True)
m.cc(work + '/native', P, *m.RUNTIME, frozen, '-DS1_AOT_BLOCKS="%s/native.h"' % work, m.A + '/s1_aot.c')
