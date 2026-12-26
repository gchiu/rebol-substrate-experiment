#!/usr/bin/env python3
"""reload.py GLON WORK -- two versions of a module, loaded in turn in one Glon: how often until something is used up, and how long one loading takes.
Sources alone are loaded too, for comparison: the reader uses up something for good with every function in a text, compiled or not."""
import os, re, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); ns = {'__file__': H + '/test.py', '__name__': 'test'}
exec(compile(open(H + '/test.py').read().replace('\nmain()\n', '\n'), 'test.py', 'exec'), ns)
glon, work = map(os.path.abspath, sys.argv[1:]); k = ns['Maker'](glon, work); a, b = k.file(ns['V1']), k.file(ns['V2']); ma, mb = k.module(a), k.module(b); ask = k.file('[ sum 5 ]')
for name, once, two in [('source', [], [a, ask, b, ask]), ('source and compiled file', ns['NEEDS'][:2], [a, ma[2], ask, b, mb[2], ask]), ('source and module', ns['NEEDS'], [a, ma[0], ask, b, mb[0], ask])]:
    def go(n): return ns['run'](glon, once + two * (n // 2) + two[:len(two) // 2] * (n % 2))
    lo, hi, said = 0, 1000, ''
    while hi - lo > 1:
        m = (lo + hi) // 2; p = go(m)
        if p.returncode: hi, said = m, p.stderr.strip().split('\n')[0 if 'exhausted' in p.stderr else -1].split(': ', 1)[1][:90]
        else: lo = m; got = [l for l in p.stdout.split('\n') if re.fullmatch(r'\d+', l)]; assert got == [('165', '70')[i % 2] for i in range(m)], got
    def took(n): t = time.perf_counter(); go(n); return time.perf_counter() - t
    x, y = min(took(0) for _ in range(5)), min(took(lo) for _ in range(5)); print('| %s | %d | %s | %.2f ms |' % (name, lo, said, (y - x) / lo * 1e3))
