#!/usr/bin/env python3
"""compare.py GLON WORK [PART ...] -- the translator in Glon against translate.py: the same bytes and the same line said,
and by itself each file must be whole (reference.py).
GLON is a program for translate-glon to use.  PARTS (all if none is given):
  recipes     every recipe of ../s1-aot and the translator itself
  profiles    Glon's evaluator for every profile
  programs    the test harness's random programs, 40 batches of 16
  strange     600 images of random cells, many of them no code at all, with constants of every size, 1 to 4 to a file
  refused     what translate.py refuses, and that nothing is written then
Only in the part "refused" may a file be missing: everywhere else both must make one, whole, with the name its content gives, and each part
must have as many things in it as it says beforehand.
KEEP=DIR in the environment keeps every input there, with the SHA-256 of what must come out, for replay.py.
SEED in the environment gives other random ones, and FEW a tenth as many."""
import concurrent.futures as cf, hashlib, json, os, random, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); A = H + '/../s1-aot'; R = os.path.abspath(H + '/../..')
sys.path.insert(0, A); import aot
from reference import fault
glon, W, parts = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3:]
seed = int(os.environ.get('SEED', '1')); few = 10 if os.environ.get('FEW') else 1; os.makedirs(W, exist_ok=True)


def keep(name, args, text, said):
    d = os.environ['KEEP']; os.makedirs(d, exist_ok=True); put = []
    for i, a in enumerate(args):
        left, eq, f = a.partition('=') if '=' in a else ('', '', a)
        if i and os.path.isfile(f): shutil.copy(f, '%s/%s.%d' % (d, name, i)); a = [left + eq, '%s.%d' % (name, i)]
        put.append(a)
    with open('%s/%s.json' % (d, name), 'w') as o: json.dump([put, hashlib.sha256(text).hexdigest() if text else None, said], o)


def both(name, args, may_refuse=False, may_be_empty=False):
    """The two results for one command line: '' if they are the same, and right by themselves"""
    p, g = '%s/%s.py.h' % (W, name), '%s/%s.glon.h' % (W, name)
    for f in p, g:
        if os.path.exists(f): os.remove(f)
    a = subprocess.run([sys.executable, H + '/reference.py', p, *args], capture_output=True, text=True)
    b = subprocess.run([H + '/translate-glon', g, *args], capture_output=True, text=True, env=dict(os.environ, GLON=glon))
    pt, gt = (open(f, 'rb').read() if os.path.exists(f) else None for f in (p, g))
    if os.environ.get('KEEP'): keep(name, args, pt, a.stdout)
    if a.returncode and not may_refuse: return 'translate.py makes no file: ' + (a.stdout + a.stderr)[-300:]
    if a.returncode:
        if 'Traceback' in b.stderr or not b.stderr.strip() + b.stdout.strip(): return 'the Glon one gives no reason'
        return '' if b.returncode and gt is None and pt is None else 'translate.py refuses it, the other does not'
    if b.returncode: return 'the Glon one stopped: ' + b.stderr[-300:]
    if pt == gt and fault(pt, may_be_empty): return '%s: %s' % (p, fault(pt, may_be_empty))
    if pt != gt: return 'files differ: %s %s' % (p, g)
    if a.stdout != b.stdout: return 'they say different things: %r %r' % (a.stdout, b.stdout)
    os.remove(p); os.remove(g)
    return ''


def image(name, cells):
    with open('%s/%s.txt' % (W, name), 'w') as f: f.write('\n'.join(map(str, [256 + len(cells), *cells])) + '\n')
    return '%s/%s.txt' % (W, name)


def recipes():
    subprocess.run(['make', '-s', *('glon-lib/%s.glon' % n for n in ('file', 'file-stream', 'loop'))], cwd=R, check=True)
    def one(path):
        name = os.path.basename(path)[:-4]; d = '%s/%s' % (W, name); os.makedirs(d, exist_ok=True)
        r = aot.recipe(path); aot.translation(r, d)
        return both(name, ['--evaluator', d + '/evaluator.txt', *('%s=%s/%s.txt' % (n, d, n) for n, _ in r['app'])])
    return [(p, lambda p=p: one(p)) for p in [A + '/recipes/' + f for f in sorted(os.listdir(A + '/recipes'))] + [H + '/translator.aot']]


def profiles():
    subprocess.run([A + '/evaluators.sh', W + '/ev'], check=True, stdout=subprocess.DEVNULL)
    names = sorted(f[:-4] for f in os.listdir(W + '/ev/work') if f.endswith('.txt'))
    return [(n, lambda n=n: both('ev-' + n, ['--evaluator', '%s/ev/work/%s.txt' % (W, n)])) for n in names]


def programs():
    cc = ['cc', '-std=gnu17', '-w', '-O1', '-I' + R]; make = W + '/make'
    open(W + '/none.h', 'w').close()
    subprocess.run([*cc, A + '/diff_driver.c', A + '/../s1-fast/s1_fast.c', '-o', make], check=True)
    def one(i):
        f = '%s/p%d.p' % (W, i)
        with open(f, 'w') as o: subprocess.run([make, 'make', str(seed * 1000003 + i), '16', str(i & 1)], stdout=o, check=True)
        r = both('p%d' % i, ['--programs', f])
        if not r: os.remove(f)
        return r
    return [('batch %d' % i, lambda i=i: one(i)) for i in range(40 // few)]


SIZES = [0, 1, 2, 3, -1, -2, 255, 256, 257, 2**31 - 1, 2**31, -2**31, -2**31 + 1, -2**31 - 1, 2**32, 2**40 - 1, 2**40, 2**40 + 1,
         -2**40, -2**40 - 1, 2**59, 2**60, -2**60, 2**63 - 1, -2**63, -2**63 + 1]


def cells(r, n, how):
    """Random cells: opcodes and operands that fit them, with something else now and then"""
    c = []
    while len(c) < n:
        x = r.random()
        if x < how: c.append(r.choice(SIZES) if r.random() < .7 else r.randint(-2**63, 2**63 - 1)); continue
        if x > .97: c += [0, r.choice([0, -1, 1, -2]), 6, r.choice([3, 4])]; continue      # division by a constant
        op = r.choices(range(8), [40, 6, 6, 14, 12, 6, 24, 2])[0]; c.append(op)
        if op == 0: c.append(r.choice([r.choice(SIZES), r.randint(0, 9), r.randint(250, 260 + n), r.randint(-99, 400)]))
        if op == 5: c.append(r.choice([r.randint(250, 260 + n), r.randint(256, 255 + n), r.choice(SIZES)]))
        if op == 6: c.append(r.choice([r.randint(0, 11)] * 9 + [r.randint(-2, 20), r.choice(SIZES)]))
    return c[:n]


def strange():
    def one(i):
        r = random.Random(seed * 7919 + i); how = r.choice([0, .01, .1, .5]); first = cells(r, r.randint(1, 60) if i % 3 else r.randint(60, 900), how)
        args = ['--evaluator', image('s%d-0' % i, first)]
        for k in range(r.randint(0, 3)):
            args.append('n-%d_%d=%s' % (i, k, image('s%d-%d' % (i, k + 1), first + cells(r, r.randint(0, 80), how))))
        e = both('s%d' % i, args, may_be_empty=True)
        if not e:
            for k in range(len(args) - 1): os.remove('%s/s%d-%d.txt' % (W, i, k))
        return e
    def many(j):
        for i in range(j, j + 10):
            e = one(i)
            if e: return 'image %d: %s' % (i, e)
        return ''
    return [('images %d..%d' % (j, j + 9), lambda j=j: many(j)) for j in range(0, 600 // few, 10)]


def refused():
    ok = image('ok', [0, 5, 7]); more = image('more', [0, 5, 7, 7]); other = image('other', [0, 6, 7, 7]); short = image('short', [0])
    def text(name, s):
        open('%s/%s.txt' % (W, name), 'w').write(s); return '%s/%s.txt' % (W, name)
    cases = {'accepted, so that the others mean something': ['--evaluator', ok, 'a=' + more],
             'the number before the cells is wrong': ['--evaluator', text('wrong', '260 0 5 7')], 'an empty file': ['--evaluator', text('empty', '')],
             'not numbers': ['--evaluator', text('letters', '259 0 x 7')], 'half a number': ['--evaluator', text('half', '259 0 5! 7')],
             'another evaluator': ['--evaluator', ok, 'a=' + other], 'an application shorter than the evaluator': ['--evaluator', ok, 'a=' + short],
             'a name with a dot': ['--evaluator', ok, 'a.b=' + more], 'no name': ['--evaluator', ok, '=' + more], 'no =': ['--evaluator', ok, more],
             'a name of dashes only': ['--evaluator', ok, '--=' + more], '32 images': ['--evaluator', ok, *('a%d=%s' % (i, more) for i in range(31))],
             '33 images': ['--evaluator', ok, *('a%d=%s' % (i, more) for i in range(32))], 'a file that is not there': ['--evaluator', W + '/none.txt']}
    return [(k, lambda k=k, i=i: both('r%d' % i, cases[k], i > 0)) for i, k in enumerate(cases)]


WANT = {'recipes': len([f for f in os.listdir(A + '/recipes') if f.endswith('.aot')]) + 1, 'profiles': len([f for f in os.listdir(R + '/profiles') if f.endswith('.profile')]) + 1, 'programs': 40 // few,
        'strange': 60 // few, 'refused': 14}
bad = 0
if os.environ.get('KEEP'): os.makedirs(os.environ['KEEP'], exist_ok=True)
for part in parts or ['recipes', 'profiles', 'programs', 'strange', 'refused']:
    todo = globals()[part]()
    with cf.ThreadPoolExecutor(int(os.environ.get('JOBS', os.cpu_count()))) as ex:
        said = [(n, f.result()) for n, f in [(n, ex.submit(f)) for n, f in todo]]
    for n, e in said:
        if e: bad += 1; print('%s, %s: %s' % (part, n, e))
    if len(said) != WANT[part] or len(said) < 2: bad += 1; print('%s: %d things to compare, not %d' % (part, len(said), WANT[part]))
    print('%-9s %d compared, %d different' % (part, len(said), sum(1 for _, e in said if e)), flush=True)
if os.environ.get('KEEP'):                              # how many there must be, for replay.py
    names = sorted(f for f in os.listdir(os.environ['KEEP']) if f.endswith('.json')); open(os.environ['KEEP'] + '/all.txt', 'w').write('\n'.join(names) + '\n')
sys.exit(bad != 0)
