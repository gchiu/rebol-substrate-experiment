#!/usr/bin/env python3
"""runtime_diff.py WORK SEED COUNT [FLAGS...] -- is lean/Runtime.lean what s1_aot.c does?

RuntimeProof.lean proves the rules of Runtime.lean right.  This compares them with the C text, turn
by turn, on COUNT random programs of each of diff_driver's two kinds: where s1_run is, IP, SP, which
blocks are live and what covers each cell, and at the end all of M.  A copy of s1_aot.c is made to say
these things; no line of it is changed otherwise.  Each program runs twice in a row, then once
with its stack at the end of the code, give or take 3 cells; the tables stay from one run to the next.  WORK is a directory made by lean-setup.sh, in which
prove-blocks.sh has run."""
import collections, concurrent.futures as cf, os, re, shlex, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
W, seed, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
flags = sys.argv[4:] or ['-O1']; BATCH = 16
cc = [*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu17', '-fwrapv', '-w', '-I' + R, '-I' + H]
width = 32 if '-m32' in cc + flags else 64
T = '%s/run-runtime-%d' % (W, width); L = W + '/research/formal-verification/lean'; os.makedirs(T, exist_ok=True)

SAY = r'''
#include <stdint.h>
#include <stdlib.h>
static FILE *say; static int quiet, runs;
static uint64_t mix(uint64_t h, cell v) { return h * 1099511628211u + (uint64_t)(int64_t)v; }
static uint64_t tables(void) { uint64_t h = 0; for (int i = 0; i < CODE_END; i++) h = mix(mix(h, native[i]), covered[i]); return h; }
#define SAID(...) do { if (quiet) quiet = 0; else fprintf(say, __VA_ARGS__); } while (0)
'''
# what is said, and where: each text is in s1_aot.c exactly so many times
PLACES = [
    (1, '/* One frozen turn from', SAY + '/* One frozen turn from'),
    (1, 'while (!CLEAR(IP)', r'while (({ SAID("E %lld %lld %llu\n", (long long)IP, (long long)SP, (unsigned long long)tables()); 0; }) || !CLEAR(IP)'),
    (3, 'goto jump;', r'do { SAID("J %lld %lld\n", (long long)ip, (long long)sp); goto jump; } while (0);'),
    (1, 'do { if (native[a] == (n))', r'do { SAID("G %d %lld %lld\n", n, (long long)(a), (long long)sp); if (native[a] == (n))'),
    (1, '#define NEXT do { cell op_;', r'#define NEXT do { SAID("N %lld %lld\n", (long long)ip, (long long)sp); cell op_;'),
    (1, '#define NEXT goto next', r'#define NEXT do { SAID("N %lld %lld\n", (long long)ip, (long long)sp); goto next; } while (0)'),
    (1, 'enter_synced:\n', 'enter_synced:\n    quiet = 1;\n'),       # the turn has been told of
    (1, 'void s1_run(cell start) {', 'static void quiet_run(cell start) {'),
]
END = r'''
void s1_run(cell start) {
    if (!say) say = fopen(getenv("SAY_TO"), "w");
    fprintf(say, "P %d\n", runs++);
    quiet_run(start);
    uint64_t h = 0;
    for (int i = 0; i < MEM_CELLS; i++) h = mix(h, M[i]);
    fprintf(say, "X %lld %lld %llu %llu\n", (long long)IP, (long long)SP, (unsigned long long)tables(), (unsigned long long)h);
}
'''


def sh(*a, stdin=None, out=None, env=None, cwd=None):
    p = subprocess.run(a, stdin=open(stdin) if stdin else None, stdout=open(out, 'w') if out else subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, cwd=cwd, env=dict(os.environ, **(env or {})))
    if p.returncode: sys.exit('%s: %d %s' % (' '.join(a)[:300], p.returncode, p.stderr[-1500:]))
    return p.stdout


text = open(H + '/s1_aot.c').read()
for n, old, new in PLACES:
    if text.count(old) != n: sys.exit('s1_aot.c has %r %d times, not %d' % (old, text.count(old), n))
    text = text.replace(old, new)
text = text.replace('"../s1-fast/s1_fast.c"', '"%s/../s1-fast/s1_fast.c"' % H) + END
open(T + '/said.c', 'w').write(text)
sh(*cc, '-O1', H + '/diff_driver.c', H + '/../s1-fast/s1_fast.c', '-o', T + '/make')
sh(*cc, '-O2', '-c', H + '/run_images.c', '-o', T + '/run.o')


def programs(name):
    cur, r = [], []
    for l in open(name):
        cur.append(l)
        if l == 'E\n': r.append(''.join(cur)); cur = []
    return r


def meaning(name):
    """Which programs of a file end in a way that the model gives a meaning to?"""
    m = sh(W + '/extended', '65536', str(width), str(width), '3000', stdin=name)
    return [l.split()[2] in ('halt', 'badop') for l in m.splitlines() if l[0] == 'R']


jobs = []
for kind in 0, 1:
    f = '%s/%d.img' % (T, kind)
    sh(T + '/make', 'make', str(seed + kind), str(count), str(kind), out=f)
    use = [p for p, good in zip(programs(f), meaning(f)) if good]
    jobs += [(kind, i, use[i:i + BATCH]) for i in range(0, len(use), BATCH)]


def one(job):
    kind, i, ps = job; b = '%s/%d-%d' % (T, kind, i)
    open(b + '.once', 'w').write(''.join(ps))
    sh(sys.executable, H + '/translate.py', b + '.h', '--programs', b + '.once')
    end = int(re.search(r'CODE_END = (\d+)', open(b + '.h').read())[1])
    low = [''.join('1 %d\n' % (end + (i + n) % 7 - 3) if l[:2] == '1 ' else l for l in p.splitlines(True)) for n, p in enumerate(ps)]
    open(b + '.low', 'w').write(''.join(low))
    images = [q for p, l, good in zip(ps, low, meaning(b + '.low')) for q in ([p, p, l] if good else [p, p])]
    open(b + '.img', 'w').write(''.join(images))
    sh(*cc, *flags, '-DS1_AOT_BLOCKS="%s.h"' % b, T + '/said.c', T + '/run.o', '-o', b + '.x')
    sh(b + '.x', b + '.res', stdin=b + '.img', env={'SAY_TO': b + '.c.txt'})
    sh('lean', '--run', H + '/lean/TraceRuntime.lean', '65536', str(width), b + '.h', stdin=b + '.img', out=b + '.lean.txt', cwd=L,
       env={'LEAN_PATH': '%s/blocks:%s/.lake/build/lib/lean' % (W, L)})
    split = lambda t: [x.splitlines()[1:] for x in ('\n' + t).split('\nP ')[1:]]
    x, y = split(open(b + '.c.txt').read()), split(open(b + '.lean.txt').read())
    if len(x) != len(images) or len(y) != len(x): sys.exit(b + ': runs are missing')
    bad = []
    for n, (p, q) in enumerate(zip(x, y)):
        if p != q:
            k = next((k for k, (u, v) in enumerate(zip(p, q)) if u != v), min(len(p), len(q)))
            bad.append('%s run %d turn %d: C %s, Lean %s' % (b, n, k, p[k:k + 1], q[k:k + 1]))
    if not bad:
        for e in '.once', '.low', '.img', '.h', '.x', '.res', '.c.txt', '.lean.txt': os.remove(b + e)
    changes = sum(len({l.split()[3] for l in p if l[0] == 'E'}) - 1 for p in x)
    return len(x), collections.Counter(l[0] for p in x for l in p), changes, bad


runs, turns, changes, bad = 0, collections.Counter(), 0, []
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for n, t, ch, b in ex.map(one, jobs): runs += n; turns += t; changes += ch; bad += b
for l in bad[:8]: print('DIFFERENT ' + l)
print('%d runs, %d turns (at enter %d, jump %d, GO %d, in the interpreter %d); the live blocks changed inside a run %d times; %d DIFFERENT'
      % (runs, sum(turns[k] for k in 'EJGN'), turns['E'], turns['J'], turns['G'], turns['N'], changes, len(bad)))
sys.exit(bool(bad))
