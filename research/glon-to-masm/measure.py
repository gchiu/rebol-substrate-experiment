#!/usr/bin/env python3
"""measure.py BOOT WORK -- what compiled Glon could give.  BOOT is made by ../../experiments/s1-aot-glon/bootstrap.sh.
1. Three small programs, evaluated and compiled by g2m.py (with and without checks), on frozen S1 and as native code, all of it.
2. Where the S1 instructions of a run of the Glon translator go: the evaluator, or masm."""
import os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..'); E = R + '/experiments/s1-aot-glon'; A = R + '/experiments/s1-aot'
B, W = (os.path.abspath(a) for a in sys.argv[1:3]); os.makedirs(W, exist_ok=True)
P = B + '/profile/s1_profile.c'
F = ['cc', '-std=gnu17', '-fwrapv', '-w', '-I.', '-O2', '-DGLON_MODULE_FILE', '-DGLON_MODULE_LOOP', '-pthread', '-include', B + '/profile/glon_profile.h',
     'glon.c', 'r0_s1_runtime.c', 'r0_s1_session.c', 'r0_s1_show.c', 'glon_io_file.c', 'glon_io_file_posix.c', 'glon_io_file_cli.c']
if not os.path.exists(W + '/glon-lib'): os.symlink(B + '/glon-lib', W + '/glon-lib')


def cc(out, *more): subprocess.run([*F, *more, '-o', W + '/' + out], cwd=R, check=True); return W + '/' + out


def timed(cmd, n):
    best = 9e9
    for _ in range(n):
        p = subprocess.run([B + '/start', *cmd], capture_output=True, text=True); s = p.stdout.split()
        if s[0] != '0': sys.exit('%s: %s' % (cmd, p.stderr))
        best = min(best, float(s[1]))
    return best


def native(name, sources):
    env = dict(os.environ, S1_DUMP=W + '/image.txt'); subprocess.run([B + '/frozen-dump', *sources], env=env, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([E + '/translate-glon', W + '/b.h', '--evaluator', B + '/evaluator.txt', 'x=' + W + '/image.txt'], env=dict(os.environ, GLON=B + '/translate-glon'), check=True, stdout=subprocess.DEVNULL)
    return cc(name, '-DS1_FROZEN_SOURCE="%s"' % P, '-DS1_AOT_BLOCKS="%s/b.h"' % W, A + '/s1_aot.c')


def cells(sources):
    subprocess.run([B + '/frozen-dump', *sources], env=dict(os.environ, S1_DUMP=W + '/image.txt'), check=True, stdout=subprocess.DEVNULL)
    return int(open(W + '/image.txt').readline())


def write(name, text): open(W + '/' + name, 'w').write(text); return W + '/' + name


frozen = B + '/translate-frozen'; nothing = write('nothing.glon', 'none\n'); empty = cells([nothing]); start = timed([frozen, nothing], 5)
print('%-22s %8s %7s %12s %12s' % ('', 'cells', 'words', 'frozen S1, s', 'native, s'))
for name, call in ('fib', 'fib 25'), ('gcd', 'sum-gcd 12000'), ('collatz', 'longest 4000'):
    src = H + '/' + name + '.glon'; run = write('run.glon', call + '\n'); words = len(re.findall(r'[^\s\[\]]+', open(src).read())); said = set()
    for how in 'evaluated', 'compiled', 'compiled, no checks':
        s = src
        if how != 'evaluated':
            s = write(name + '.c.glon', subprocess.run([sys.executable, H + '/g2m.py', src, *(['--unchecked'] if 'no' in how else [])], capture_output=True, text=True, check=True).stdout)
        said.add(subprocess.run([frozen, s, run], capture_output=True, text=True).stdout.split('\n')[1])
        x = native('n', [s]); said.add(subprocess.run([x, s, run], capture_output=True, text=True).stdout.split('\n')[1])
        print('%-22s %8d %7s %12.4f %12.4f' % ('%s, %s' % (call.split()[0], how), cells([s]) - empty, words, timed([frozen, s, run], 3) - start, timed([x, s, run], 7) - start), flush=True)
    if len(said) != 1: sys.exit('not the same answer: %s' % said)

text = open(P).read(); old = 'cell op = M[IP++];'; assert text.count(old) == 1
write('s1_count.c', text.replace(old, 'tally[IP < 65536 && IP >= 0 ? IP : 0]++; ' + old).replace('cell M[MEM_CELLS];', 'cell M[MEM_CELLS]; static unsigned long long tally[65536];', 1) + '''
#include <stdlib.h>
__attribute__((destructor)) static void show(void) {
    FILE *f = fopen(getenv("TALLY"), "w"); for (int i = 0; i < 65536; i++) if (tally[i]) fprintf(f, "%d %llu\\n", i, tally[i]); fclose(f); }
''')
count = cc('count', '-I' + B + '/profile', W + '/s1_count.c')
d = W + '/job'; os.makedirs(d, exist_ok=True)
for i, f in enumerate(['evaluator', 'translator']): open('%s/%d.txt' % (d, i), 'w').write(open('%s/%s.txt' % (B, f)).read())
job = write('job/job.glon', 'aot/translate "out.h" reduce [ "evaluator" "translator" ] reduce [ "0.txt" "1.txt" ]\n')
subprocess.run([count, '--io-root', d, '--allow-file-read', '--allow-file-write', *('%s/%s.glon' % (E, x) for x in ('cells', 'text', 'blocks', 'write', 'translate')), job],
               check=True, env=dict(os.environ, TALLY=W + '/tally'), stdout=subprocess.DEVNULL)
tally = [tuple(map(int, l.split())) for l in open(W + '/tally')]; end = int(open(B + '/evaluator.txt').readline()); total = sum(n for _, n in tally); masm = sum(n for a, n in tally if a >= end)
print('\nthe Glon translator on itself: %.0f million S1 instructions, %.1f%% of them in the evaluator, %.1f%% in masm' % (total / 1e6, 100 * (total - masm) / total, 100 * masm / total))
