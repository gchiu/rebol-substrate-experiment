#!/usr/bin/env python3
"""steps.py BUILD WORK [STEPS-DIR] -- how long each step of loading a module holds the machine: the rules of the traffic simulation are replaced in a running Glon.
BUILD: of ../build.sh; three Glons that can tell the time are made in WORK (../latency.py): one counts instructions, two take times, of which the least
of five runs is kept, step by step."""
import os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); R = os.path.abspath(UP + '/../..')
PHASES = ['', 'tidy up; collect garbage', 'is a slot free?', 'read numbers, to see if the sum is right', 'read numbers', 'look at it; its names', 'one statement', 'the change']


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    b, w = map(os.path.abspath, sys.argv[1:3]); os.makedirs(w, exist_ok=True); os.chdir(w); sys.path[:0] = [UP, H]
    src = open(UP + '/latency.py').read(); ns = {'__file__': UP + '/latency.py', '__name__': 'l'}; exec(src[:src.rindex('main()')], ns); G = ns['build'](b, w)
    # the two versions, made as replace.py does
    src = open(H + '/replace.py').read(); rp = {'__file__': H + '/replace.py', '__name__': 'r'}; exec(src[:src.rindex('main()')], rp); rp['versions'](b + '/run/glon')
    files = [UP + '/support.glon', UP + '/link.glon', H + '/modules.glon', 'steps/words.glon', H + '/unpack.glon', 'nasch.glon'] + [rp['text'](v, open('steps-%s.packed' % v[-1]).read()) for v in ('va', 'vb')]
    go = rp['write']('go.glon', '''[ g-tick: masm 1 [ LIT 16 DIV PRINT LIT 424242 PRINT ARITY 0 EXIT ]  g2m/slots 3 40000  nasch-init-seed 1  nasch-init
ticks: func [ text ] [ g2m/load-begin text  more: 1  g-tick 0  loop/while [ more ] [ now: g2m/phase  more: g2m/load-step  g-tick now ] ]
g2m/load va g2m/load vb ticks va ticks vb loop/repeat 5 [ nasch-step ] print nasch-seed none ]''')
    seen = {}
    for who in ('count', 'fast', 'frozen'):
        for _ in range(1 if who == 'count' else 5):
            p = subprocess.run([G[who], *files, go], capture_output=True, text=True); assert not p.returncode, p.stderr[-500:]
            now = [int(x) for x in re.findall(r'^(\d+)$', p.stdout, re.M)][:-1]; k = [tuple(map(int, x)) for x in re.findall(r'^tick (\d+) (\d+)$', p.stderr, re.M)]; j = who != 'count'; assert len(now) == len(k), (len(now), len(k))
            gaps = [y[j] - x[j] for x, y in zip(k, k[1:])]; at = [i for i in range(len(gaps)) if now[i + 1]]; got = [(now[i + 1], gaps[i]) for i in at]
            seen[who] = [(a, min(x, y)) for (a, x), (_, y) in zip(got, seen.get(who, got))]
    print('| step | how many | instructions, longest | fast S1, longest | together | frozen S1, longest | together |\n|---|---:|---:|---:|---:|---:|---:|')
    n = len(seen['count']); assert n % 2 == 0
    for q in list(range(1, 8)) + [0]:
        c, f, z = ([v for a, v in seen[who] if q in (a, 0)] for who in ('count', 'fast', 'frozen'))
        print('| %s | %d | %s | %.1f ms | %.1f ms | %.1f ms | %.1f ms |' % (PHASES[q] or '**all**', len(c) // 2, format(max(c), ','), max(f) / 1e6, sum(f) / 2e6, max(z) / 1e6, sum(z) / 2e6))


main()
