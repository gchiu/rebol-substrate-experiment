#!/usr/bin/env python3
"""lean_diff.py WORK SEED COUNT [BUILD [FLAGS...]] -- translated programs against the pinned Lean 4 model.

WORK is a directory made by lean-setup.sh.  BUILD:
  64          cells of 64 bits, 65,536 of them (the default)
  32          cells and long of 32 bits (cc -m32)
  windows     cells of 64 bits, long of 32: made by $WINCC (a compiler for x86_64 Windows), run by $WINE
  NAME        a memory profile of profiles/
Programs: every s1_run of the frozen test programs, the curated corpus and the random programs
of the model's own differential test, and diff_driver's two kinds.  What the model gives a
meaning to (HALT, unknown opcode) must leave the same M and output.  It is run twice: as
pinned, and with ExtRunner.lean's two extensions (unknown HOST ids, wrapping overflow).
Frozen S1 goes through the same comparison, as a control."""
import collections, concurrent.futures as cf, os, shlex, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
W, seed, count = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
build = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4][0] != '-' else '64'
flags = sys.argv[4 + (build in sys.argv[4:5]):] or ['-O2']; D = W + '/research/formal-verification/diff'; BATCH = 16
T = '%s/run-%s' % (W, build); os.makedirs(T, exist_ok=True)


def sh(*a, stdin=None, out=None, env=None):
    p = subprocess.run(a, stdin=open(stdin) if stdin else None, stdout=open(out, 'w') if out else subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, env=dict(os.environ, **(env or {})))
    if p.returncode: sys.exit('%s: %d %s' % (' '.join(a)[:300], p.returncode, p.stderr[-1500:]))
    return p.stdout or p.stderr


cells, width, long_, run, s1 = 65536, 64, 64, [], R + '/s1.c'
cc = shlex.split(os.environ.get('CC', 'cc')); target = cc; common = ['-std=gnu17', '-fwrapv', '-w', '-I' + R]
if build == '32': target = cc = cc + ['-m32']; width = long_ = 32
elif build == 'windows':
    target, run, long_ = shlex.split(os.environ.get('WINCC', 'x86_64-w64-mingw32-gcc')), shlex.split(os.environ.get('WINE', 'wine')), 32
elif build != '64':
    sh('sh', R + '/scripts/glon-profile.sh', '%s/profiles/%s.profile' % (R, build), T + '/profile')
    s1 = T + '/profile/s1_profile.c'; common += ['-include', T + '/profile/s1_profile.h']
    cells = next(int(l.split()[2]) for l in open(T + '/profile/s1_profile.h') if l.startswith('#define MEM_CELLS'))
X = '.exe' if build == 'windows' else ''
half = 1 << width - 1
MODELS = {'pinned': [str(cells), str(width), str(long_), '30000', 'pinned'], 'extended': [str(cells), str(width), str(long_), '30000']}


def blocks(name, mark):
    d, cur = collections.OrderedDict(), []
    for l in open(name):
        cur.append(l)
        if l == 'E\n': d[cur[0].split()[1]] = ''.join(cur); cur = []
    return d


def fit(name):
    """Programs written for 64 bits, their cells cut to the width of this build"""
    if width == 64: return
    f = lambda v: str((int(v) + half) % (2 * half) - half)
    text = [l.split() for l in open(name)]
    open(name, 'w').write(''.join((' '.join(w[:-1] + [f(w[-1])]) if len(w) > 1 else w[0]) + '\n' for w in text))


native, host = [*target, *common], ['cc', '-std=gnu17', '-fwrapv', '-w', '-I' + R]
sh(*native, '-O2', '-c', H + '/run_images.c', '-o', T + '/run.o')
sh(*native, '-O2', T + '/run.o', s1, '-o', T + '/frozen' + X)
maker = [*(cc if build == '32' else ['cc']), *(common if build != 'windows' else host[1:])]
sh(*maker, '-O1', H + '/diff_driver.c', '-DS1_FROZEN_SOURCE="%s"' % s1, H + '/../s1-fast/s1_fast.c', '-o', T + '/make')
sh(*host, '-O2', D + '/wrap.c', *[D + '/corpus_main.c', R + '/tests.c', R + '/adversarial.c', R + '/claims.c'], R + '/s1.c', '-Wl,--wrap=s1_run', '-o', T + '/corpus')
sh(T + '/corpus', env={'S1_IMG': T + '/corpus.img'})
sh(sys.executable, D + '/gen_random.py', str(seed), str(count), out=T + '/random.img')
sh(T + '/make', 'make', str(seed + 500), str(count), '0', out=T + '/any.img')
sh(T + '/make', 'make', str(seed + 900), str(count), '1', out=T + '/changing.img')
sh(sys.executable, D + '/regress_corpus.py', T + '/curated.img', T + '/curated.expect')
SETS = ['corpus', 'curated', 'random', 'any', 'changing']
for s in SETS: fit('%s/%s.img' % (T, s))
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    list(ex.map(lambda x: sh(W + '/extended', *MODELS[x[1]], stdin='%s/%s.img' % (T, x[0]), out='%s/%s.%s' % (T, x[0], x[1])),
                [(s, m) for s in SETS for m in MODELS]))
if build == '64':                                       # the runner's own form of the model is the pinned program
    for s in SETS:
        sh(W + '/model', '30000', stdin='%s/%s.img' % (T, s), out='%s/%s.model' % (T, s))
        if open('%s/%s.model' % (T, s)).read() != open('%s/%s.pinned' % (T, s)).read(): sys.exit(s + ': ExtRunner.lean is not the pinned runner')


def one(job):
    name, i, text = job; b = '%s/%s-%d' % (T, name, i)
    open(b + '.img', 'w').write(text)
    sh(sys.executable, H + '/translate.py', b + '.h', '--programs', b + '.img')
    sh(*native, *flags, '-DS1_FROZEN_SOURCE="%s"' % s1, '-DS1_AOT_BLOCKS="%s.h"' % b, H + '/s1_aot.c', T + '/run.o', '-o', b + '.x' + X)
    for k, e in ('native', b + '.x' + X), ('frozen', T + '/frozen' + X): sh(*run, e, '%s.%s' % (b, k), stdin=b + '.img', env={'WINEDEBUG': '-all'})
    r = blocks(b + '.native', 'R'), blocks(b + '.frozen', 'R')
    for e in '.img', '.h', '.x' + X, '.native', '.frozen': os.remove(b + e)
    return name, r


bad = 0
print('%s: %d cells of %d bits, long of %d; %s' % (build, cells, width, long_, ' '.join(flags)))
print('%-9s %9s | %8s %8s | %8s %8s | %s' % ('programs', '', 'as', 'pinned', 'with', 'extensions', 'left without a meaning'))
print('%-9s %9s | %8s %8s | %8s %8s |' % ('', 'all', 'compared', 'differ', 'compared', 'differ'))
strip = lambda t: t.split('\n', 1)[0].split()[2:3] + [t.split('\n', 1)[1]]       # status, output and memory; not the step count
jobs, want = [], {}
for s in SETS:
    img = blocks('%s/%s.img' % (T, s), 'P'); m = [blocks('%s/%s.%s' % (T, s, k), 'R') for k in MODELS]
    use = [k for k in img if m[1][k].split()[2] in ('halt', 'badop')]
    want[s] = (img, m, use)
    size = BATCH if s not in ('corpus',) else 4
    jobs += [(s, i, ''.join(img[k] for k in use[i:i + size])) for i in range(0, len(use), size)]
got = {s: ({}, {}) for s in SETS}
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for name, r in ex.map(one, jobs):
        got[name][0].update(r[0]); got[name][1].update(r[1])
for s in SETS:
    img, m, use = want[s]; n = [0, 0]; d = [0, 0]
    for k in use:
        for j in 0, 1:
            if m[j][k].split()[2] not in ('halt', 'badop'): continue
            n[j] += 1
            for g, who in (got[s][0], 'native'), (got[s][1], 'frozen'):
                if strip(g[k]) != strip(m[j][k]): d[j] += 1; print('DIFFERENT %s %s %s' % (who, s, k)) if d[j] < 5 else 0
    rest = collections.Counter(m[1][k].split()[2].replace('fault:', '') for k in img if k not in set(use))
    print('%-9s %9d | %8d %8d | %8d %8d | %s' % (s, len(img), n[0], d[0], n[1], d[1], ', '.join('%s %d' % x for x in sorted(rest.items()))))
    bad += sum(d)
    if not n[0] or not n[1]: bad += 1; print('NOTHING COMPARED: ' + s)
print('lean_diff:', 'FAIL' if bad else 'PASS'); sys.exit(bad != 0)
