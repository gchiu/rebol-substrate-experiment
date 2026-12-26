#!/usr/bin/env python3
"""runtime_diff.py WORK SEED COUNT [FLAGS...] -- is lean/Runtime.lean what s1_aot.c does?

RuntimeProof.lean proves the rules of Runtime.lean right.  This compares them with the C text, turn
by turn, on COUNT random programs of each of diff_driver's two kinds: where s1_run is, IP and SP; after every
frozen turn which blocks are live and how many cover each cell; at the end all of M and what was
printed.  A copy of s1_aot.c is made to say these things (said.py).  Each program runs twice in a row, then once
with its stack at the end of the code, give or take 3 cells; the tables stay from one run to the next.  WORK is a directory made by lean-setup.sh, in which
prove-blocks.sh has run."""
import collections, concurrent.futures as cf, os, re, shlex, subprocess, sys
import said
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
W, seed, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
flags = sys.argv[4:] or ['-O1']; BATCH = 16
cc = [*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu17', '-fwrapv', '-w', '-I' + R, '-I' + H]
width = 32 if '-m32' in cc + flags else 64
T = '%s/run-runtime-%d' % (W, width); L = W + '/research/formal-verification/lean'; os.makedirs(T, exist_ok=True)

SAID = r'''
static FILE *say; static int runs;
static void said(char at, int n, cell ip, cell sp) {
    if (at == 'G') fprintf(say, "G %d %lld %lld\n", n, (long long)ip, (long long)sp);
    else if (at == 'E') fprintf(say, "E %lld %lld %llu\n", (long long)ip, (long long)sp, (unsigned long long)tables());
    else fprintf(say, "%c %lld %lld\n", at, (long long)ip, (long long)sp);
}
static void begins(cell start) {
    if (!say) say = fopen(getenv("SAY_TO"), "w");
    fprintf(say, "P %d\n", runs++);
}
static void ends(void) {
    fprintf(say, "X %lld %lld %llu %llu\n", (long long)IP, (long long)SP, (unsigned long long)tables(), (unsigned long long)memory());
}
'''


def sh(*a, stdin=None, out=None, env=None, cwd=None):
    p = subprocess.run(a, stdin=open(stdin) if stdin else None, stdout=open(out, 'w') if out else subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, cwd=cwd, env=dict(os.environ, **(env or {})))
    if p.returncode: sys.exit('%s: %d %s' % (' '.join(a)[:300], p.returncode, p.stderr[-1500:]))
    return p.stdout


open(T + '/said.c', 'w').write(said.text(SAID))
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
    sh('lean', '--run', H + '/lean/TraceRuntime.lean', '65536', str(width), str(width), b + '.h', stdin=b + '.img', out=b + '.lean.txt', cwd=L,
       env={'LEAN_PATH': '%s/blocks:%s/.lake/build/lib/lean' % (W, L)})
    # what was printed: `O` standard output, `X` the dumps, without s1.c's two messages, which the model leaves out
    res = [(l[2:], '\n'.join(d for d in bytes.fromhex(x[2:]).decode().split('\n') if d[:4] != 's1: ')) for l, x in re.findall(r'^(O .*)\n(X .*)$', open(b + '.res').read(), re.M)]
    split = lambda t: [x.splitlines()[1:] for x in ('\n' + t).split('\nP ')[1:]]
    x, y = split(open(b + '.c.txt').read()), split(open(b + '.lean.txt').read())
    if len(x) != len(images) or len(y) != len(x): sys.exit(b + ': runs are missing')
    bad = []
    for n, (p, q, (o, e)) in enumerate(zip(x, y, res)):
        p += ['O ' + o, 'D ' + e.encode().hex()]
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
if not runs or not turns['E']: sys.exit('nothing was compared: no run entered a block')
sys.exit(bool(bad))
