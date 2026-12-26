#!/usr/bin/env python3
"""latency.py BUILD WORK -- how long can a call keep the other tasks waiting?  BUILD is a directory made by build.sh.
Two cooperative tasks (modules/task.glon): one only says "tick" and yields, the other makes calls and yields between them.  What is measured is the
time from one tick to the next: all that the other task does before it yields, and the scheduler.  The interpreters are copies of BUILD's, made in
WORK, that note the clock, or the number of S1 instructions, at each tick; nothing else is changed.  The same program is run evaluated and compiled.
For each: the most instructions between two ticks (frozen S1; the same in every run) and the longest time, the least of ROUNDS runs, because
the operating system can only make it longer.  `usually` is the median: the first call into a unit also checks its guards."""
import os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..'); ROUNDS = 5
TASK = R + '/modules/task.glon'; TICK = 424242
LEAVE = """[
fs: reduce [ :- 5 ]
take: func [ i ] [ x: block-at fs i ]
sink: func [ n i ] [ either = n 0 [ take i ] [ take-one sink - n 1 i ] ]
take-one: func [ f ] [ 1 ]
nested: func [ n i ] [ either = n 0 [ x: block-at fs i x 9 4 ] [ + n nested - n 1 i ] ]
small: func [ n ] [ n ]
]
"""
CASES = [                                                      # program, what is done between two ticks, how often, what it shows
    ('small', None, 'none', 200, 'nothing: the two tasks and the scheduler alone'),
    ('small', 'leave', 'small 5', 200, 'the least call: in and out'),
    ('prime? 1499', 'primes', 'prime? 1499', 50, 'one short call'),
    ('primes 1500', 'primes', 'primes 1500', 3, 'one long call'),
    ('fib 20', 'fib', 'fib 20', 3, 'one long call, calling itself'),
    ('mandelbrot 24 16 60', 'mandelbrot', 'mandelbrot 24 16 60', 2, 'one long call, with nested loops'),
    ('longest 300', 'collatz', 'longest 300', 2, 'one long call'),
    ('primes 1500, in pieces', 'primes', None, 1498, 'the same work as `primes 1500`, by an evaluated loop that yields after each `prime?`'),
    ('nested 0', 'leave', 'nested 0 0', 100, 'compiled code is left for the evaluator: 1 function waits'),
    ('nested 10', 'leave', 'nested 10 0', 50, 'the same, 11 wait'),
    ('nested 20', 'leave', 'nested 20 0', 50, 'the same, 21 wait'),
    ('nested 20, not left', 'leave', 'nested 20 1', 50, 'the same function with a number in the block')]


def build(b, work, cc=('cc',), exe=''):
    """the three, or those that windows-kit.sh has made in b/timing"""
    if os.path.isdir(b + '/timing'): return {name: '%s/timing/%s/glon' % (b, name) for name in ('count', 'frozen', 'fast')}
    s = open(b + '/profile/s1_profile.c').read(); a = '    case HOST_PRINT:   { '; op = '        cell op = M[IP++];'; assert s.count(a) == 1 and s.count(op) == 1
    note = '#include <stdio.h>\n#include <time.h>\nstatic unsigned long long s1_n; \n#ifdef _WIN32\n__declspec(dllimport) int __stdcall QueryPerformanceCounter(long long *); __declspec(dllimport) int __stdcall QueryPerformanceFrequency(long long *);\nstatic unsigned long long s1_ns(void) { long long t, f; QueryPerformanceCounter(&t); QueryPerformanceFrequency(&f); return t / f * 1000000000ULL + t % f * 1000000000ULL / f; }\n#else\nstatic unsigned long long s1_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ULL + t.tv_nsec; }\n#endif\nstatic void s1_tick(void) { fprintf(stderr, "tick %llu %llu\\n", s1_n, s1_ns()); }\n'
    i = s.index('static void push' if 'static void push' in s else '#include "'); s = s[:i] + note + s[i:]; s = s.replace(a, a + 'if (M[SP] == %d) { s1_tick(); pop(); break; } ' % TICK)
    out = {}
    for name in 'count', 'frozen', 'fast':
        d = '%s/%s' % (work, name); os.makedirs(d + '/glon-lib', exist_ok=True); subprocess.run('cp %s/run/glon-lib/* %s/glon-lib' % (b, d), shell=True, check=True)
        c = d + '/s1.c'; open(c, 'w').write(s.replace(op, op + ' s1_n++;') if name == 'count' else s)
        s1 = ['-DS1_FROZEN_SOURCE="%s"' % c, 'experiments/s1-fast/s1_fast.c'] if name == 'fast' else [c]; out[name] = d + '/glon' + exe
        subprocess.run([*cc, '-std=gnu17', '-fwrapv', '-w', '-I.', '-I' + b + '/profile', '-O2', '-DGLON_MODULE_LOOP', '-include', b + '/profile/glon_profile.h', 'glon.c', 'r0_s1_runtime.c', 'r0_s1_session.c', 'r0_s1_show.c', *s1, '-o', out[name]], cwd=R, check=True)
    return out


def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    b, work = map(os.path.abspath, sys.argv[1:]); os.makedirs(work, exist_ok=True); glon = build(b, work); w = lambda n, t: (open(work + '/' + n, 'w').write(t), work + '/' + n)[1]
    print('| between two ticks | instructions, evaluated | compiled | compiled, usually | longest compiled / longest evaluated | frozen S1, evaluated | compiled | fast, evaluated | compiled |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k, (name, program, call, times, what) in enumerate(CASES):
        src = H + '/programs/%s.glon' % program if program and program != 'leave' else w('leave.glon', LEAVE); m = '%s/%s.masm.glon' % (work, os.path.basename(src)[:-5])
        subprocess.run([sys.executable, H + '/reference.py', src, m, '--partial'], check=True, stdout=subprocess.DEVNULL)
        body = "loop/range 'g-n 2 1500 [ prime? g-n yield ]" if call is None else "loop/repeat %d [ %s yield ]" % (times, call)
        go = w('go%d.glon' % k, "[ g-tick: masm 0 [ LIT %d PRINT ARITY 0 EXIT ] g-on: 1\nspawn [ loop/while [ g-on ] [ g-tick yield ] ] spawn [ yield %s g-on: 0 ] run-tasks none ]\n" % (TICK, body)); row = []; best = {}
        def longest(who, files, i):
            p = subprocess.run([glon[who], TASK, *files, go], capture_output=True, text=True); t = [tuple(map(int, x)) for x in re.findall(r'^tick (\d+) (\d+)$', p.stderr, re.M)]
            assert len(t) > times and p.returncode == 0, p.stderr[-300:] + p.stdout[-300:]
            gaps = [y[i] - x[i] for x, y in zip(t[1:], t[2:])]; return max(gaps), int(statistics.median_low(gaps))
        both = [src], [src, H + '/support.glon', H + '/link.glon', m]
        n = [longest('count', f, 0) for f in both]; t = [min(longest(who, f, 1)[0] for _ in range(ROUNDS)) / 1e6 for who in ('frozen', 'fast') for f in both]
        print('| %s: %s | %s | %s | %s | %.3g | %s |' % ('`%s`' % name, what, format(n[0][0], ','), format(n[1][0], ','), format(n[1][1], ','), n[1][0] / n[0][0], ' | '.join('%.3g ms' % x for x in t)), flush=True)


if __name__ == '__main__': main()
