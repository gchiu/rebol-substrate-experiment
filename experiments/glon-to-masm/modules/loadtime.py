#!/usr/bin/env python3
"""loadtime.py BIN WORK MODULES-DIR -- how long one loading of the step of the traffic simulation takes, from outside: unlike steps.py it needs no special build, so it runs
on Windows too.  BIN has run/glon, run/fast and run/frozen.  The least of seven runs, each with 20 loadings or 20 collections, less one with none."""
import os, subprocess, sys, time
b, w, H = (os.path.abspath(x) for x in sys.argv[1:4]); os.makedirs(w, exist_ok=True); os.chdir(w); UP = os.path.dirname(H); sys.path[:0] = [UP, H]
s = open(H + '/replace.py').read(); r = {'__file__': H + '/replace.py', '__name__': 'r'}; exec(s[:s.rindex('main()')], r); r['versions'](b + '/run/glon')
files = [UP + '/support.glon', UP + '/link.glon', H + '/arena.glon', H + '/modules.glon', 'steps/words.glon', H + '/unpack.glon', 'nasch.glon'] + [r['text'](v, open('steps-%s.packed' % v[-1]).read()) for v in ('va', 'vb')]
def least(who, body):
    f = r['write']('go.glon', '[ g2m/slots 3 40000 g2m/load va g2m/load vb count: 0 %s none ]' % body); t = 9
    for _ in range(7):
        a = time.perf_counter(); p = subprocess.run([b + '/run/' + who, *files, f], capture_output=True, text=True); t = min(t, time.perf_counter() - a); assert not p.returncode, p.stderr
    return t * 1000, p.stdout
steps = '[ g2m/load-begin va loop/while [ g2m/load-step ] [ set \'count + count 1 ] g2m/load-begin vb loop/while [ g2m/load-step ] [ set \'count + count 1 ] ]'
for who in ('fast', 'frozen'):
    none, _ = least(who, 'print count'); some, out = least(who, 'loop/repeat 10 %s print count' % steps); gc, _ = least(who, 'loop/repeat 20 [ g2m/collect ]')
    print('%s: one loading %.1f ms, in %d steps; one garbage collection %.1f ms' % (who, (some - none) / 20, int(out.split()[-1]) // 20 + 1, (gc - none) / 20))
