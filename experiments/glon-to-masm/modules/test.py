#!/usr/bin/env python3
"""test.py GLON WORK N [SEED] -- compiled modules in one running Glon: loaded, replaced, stopped by a guard, taken out.  It must do what the evaluator does.
GLON: run/glon of build.sh.

First the cases below, each written out.  Then N times: ten random programs of ../fuzz.py, one after another in the same Glon, all with the same names, so that
each module takes the place of the one before; after each, its calls.  Some give one of its functions, or a global, a new meaning, which stops a module.
After each program a probe looks if compiled code was entered at all.  If not, the loading must have said why it refused the module, or the program has no
call that compiled code is for: then it is not entered either when that module is loaded alone.  Any other loading is a failure."""
import os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); sys.path.insert(0, UP)
from fuzz import Gen, probe, RAN, NOT, BLOCKS, TEXTS
NEEDS = [UP + '/support.glon', UP + '/link.glon', H + '/arena.glon', H + '/modules.glon']
# room that is given back is filled with a number that is no instruction: were anything still to go there, the machine would stop
POISON = '''[ g2m/forget-only: :g2m/forget
g2m/forget: func [from to] [ g2m/forget-only from to  i: from  g2m/w.loop/while [ g2m/w.< i to ] [ g2m/put-number i 99  i: g2m/w.+ i 1 ] ] none ]'''
# in place of the module words, where nothing is compiled
NONE = '[ g2m/unload: func [ name ] [ none ] g2m/sweep: func [ ] [ none ] ]\n'
V1 = '[ scale: 3 pick-from: reduce [ :- 5 ] area: func [ w h ] [ * scale * w h ] sum: func [ n ] [ either < n 1 [ 0 ] [ + area n n sum - n 1 ] ] odd: func [ i ] [ + 1 deep 3 i ] deep: func [ n i ] [ either = n 0 [ x: block-at pick-from i x 9 4 ] [ + n deep - n 1 i ] ] ]'
V2 = V1.replace('[ * scale * w h ]', '[ + scale * w h ]').replace('+ n deep', '* 2 + n deep')
OTHER = '[ other: func [ a ] [ * a a ] ]'
# more than the whole heap (1.5 million cells) is made and thrown away, so garbage is collected
CHURN = '[ n: 40000 loop/while [ > n 0 ] [ n: - n 1 reduce [ %s ] ] none ]' % ' '.join(['1'] * 60)
# small blocks that are kept lie where others were collected; then: are they as they were made?
KEEP = '[ n: 3000 all: none loop/while [ > n 0 ] [ n: - n 1 all: reduce [ all 7 7 7 7 ] ] none ]'
LOOK = '[ n: all bad: 0 loop/while [ either = n none [ 0 ] [ 1 ] ] [ i: 1 loop/while [ < i 5 ] [ bad: + bad either = 7 block-at n i [ 0 ] [ 1 ]  i: + i 1 ]  n: block-at n 0 ] bad ]'
CASES = [                                                        # name, and what happens: a source is loaded, a module (M and its source) after it, and the rest is said
    ('one is loaded', [V1, 'M', '[ sum 5 ]', '[ odd 0 ]', '[ odd 1 ]']),
    ('one takes the place of another', [V1, 'M', '[ sum 5 ]', V2, 'M', '[ sum 5 ]', '[ odd 0 ]', V1, 'M', '[ sum 5 ]', '[ odd 0 ]']),
    ('a function of the old one is still held', [V1, 'M', '[ old: :sum old-odd: :odd none ]', V2, 'M', '[ old 5 ]', '[ sum 5 ]', '[ old-odd 0 ]', '[ odd 0 ]', '[ old-odd 1 ]']),
    ('new source without a module', [V1, 'M', '[ sum 5 ]', V2, '[ sum 5 ]', '[ odd 0 ]']),
    ('one function gets a new meaning', [V1, 'M', '[ sum 5 ]', '[ area: func [ w h ] [ + w h ] none ]', '[ sum 5 ]', '[ odd 0 ]']),
    ('a word of Glon gets a new meaning', [V1, 'M', '[ sum 5 ]', '[ was: :- -: func [ a b ] [ was a + b 1 ] none ]', '[ sum 5 ]', '[ odd 0 ]', '[ -: :was none ]', '[ sum 5 ]', V2, 'M', '[ sum 5 ]']),
    ('taken out by name', [V1, 'M', OTHER, 'M', '[ sum 5 ]', "[ g2m/unload 'area ]", '[ sum 5 ]', '[ other 7 ]', '[ odd 0 ]']),
    ('loading stops half way', [V1, 'HALF', '[ sum 5 ]', '[ odd 0 ]', V2, 'M', '[ sum 5 ]', '[ odd 0 ]']),
    ('taken out while its code is being left', ["[ times: 0 out: func [ a ] [ either times [ none ] [ times: 1 g2m/unload 'area ] + a 100 ] none ]", V1.replace(':- 5', ':out 5').replace('x 9 4', '+ x 9 4'), 'M', '[ odd 0 ]', '[ odd 0 ]', '[ sum 5 ]']),
    ('garbage is collected all the time', [V1, 'M', CHURN, '[ sum 5 ]', '[ odd 0 ]', V2, CHURN, 'M', CHURN, '[ sum 5 ]', "[ g2m/unload 'area ]", CHURN, '[ sum 5 ]', '[ odd 0 ]']),
    ('a compiled file without a module: a function gets a new meaning, and its old one is collected', [V1, 'PLAIN', '[ sum 5 ]', '[ area: func [ w h ] [ + w h ] none ]', CHURN, KEEP, '[ sum 5 ]', LOOK, CHURN, '[ sum 5 ]']),
    ('two compiled files without modules, in turn', [V1, 'PLAIN', '[ sum 5 ]', '[ old: :sum none ]', V2, 'PLAIN', CHURN, '[ old 5 ]', '[ sum 5 ]', V1, 'PLAIN', CHURN, '[ sum 5 ]', '[ odd 0 ]', 'PLAIN', '[ sum 5 ]']),
    ('the source is not the one compiled', [V2, 'WRONG', '[ sum 5 ]', '[ odd 0 ]', 'M', '[ sum 5 ]'])]


def run(glon, files, most=600):
    d = os.path.dirname(files[-1]); files = [os.path.basename(f) if os.path.dirname(f) == d else f for f in files]      # Windows allows only so long a command
    return subprocess.run([glon, *files], cwd=d, capture_output=True, text=True, errors='replace', timeout=most)


class Maker:
    def __init__(self, glon, d): self.glon, self.d, self.n = glon, d, 0; shutil.rmtree(d, True); os.makedirs(d)
    def file(self, text): self.n += 1; f = '%s/%03d.glon' % (self.d, self.n); open(f, 'w', newline='\n').write(text + '\n'); return f
    def module(self, src):
        """The module of a source file, and its probe; None if nothing in it is compiled"""
        m = src[:-5] + '.masm'; p = subprocess.run([sys.executable, UP + '/reference.py', src, m, '--partial'], capture_output=True, text=True)
        if p.returncode: return None
        subprocess.run([sys.executable, H + '/image.py', self.glon, m, src[:-5] + '.module'], check=True, stdout=subprocess.DEVNULL); return src[:-5] + '.module', self.file(probe(open(m).read())), m


def blocks(text): return re.findall(r'^do \[\n.*?\n\]$', text, re.M | re.S)


def case(glon, work, i):
    name, steps = CASES[i]; k = Maker(glon, '%s/case%d' % (work, i)); a, b = [k.file(NONE)], NEEDS[:2] if 'PLAIN' in steps else NEEDS + [k.file(POISON)]; shown = []; src = None; look = []
    for s in steps:
        if s == 'PLAIN': b.append(k.module(src)[2])
        elif s in ('M', 'HALF', 'WRONG'):
            if s == 'WRONG': m = k.module(k.file(V1))
            else: m = k.module(src)
            if s != 'M':                                         # judged, so that the run goes on, as a session does
                parts = blocks(open(m[0]).read()); parts = parts[:len(parts) // 2] if s == 'HALF' else parts
                b.append(k.file('[ judge [ %s none ] none ]' % '\n'.join(parts)))
            else: b.append(m[0]); b.append(m[1])
        else:
            f = k.file(s); a.append(f); b.append(f)
            if 'func [ n ]' in s or 'other:' in s: src = f
            elif s not in ("[ g2m/unload 'area ]", CHURN, KEEP): shown.append(s)
    x, y = run(glon, a), run(glon, b); why = y.stderr[-300:]; x, y = tell(x, a, shown, k), tell(y, b, shown, k); return name, x == y, x, y + ([why] if x != y else [])


def tell(p, files, shown, k):
    """What each shown block gave: a file shows its last value only, so those are found by their place"""
    return [p.returncode] + [l for l in p.stdout.splitlines() if not re.match(r'#\[|none$|%s$|%s$' % (RAN, NOT), l) or 'SIN' in l]


WORDS = BLOCKS + '\n' + TEXTS
MASM = re.compile(r'^\S+: masm \d \[.*?\]$', re.M | re.S)                 # the masm words of the programs, the same in all: they are loaded once, as they take room for good
# A call that lacks arguments at the end of a block takes what lies in memory after the block: the evaluator does that.  Then its own answer changes when
# something else was made before.  Such a sequence says nothing, and is counted apart
PADS = ['[ pad: func [ q ] [ q q ] none ]', '[ pad: reduce [ 1 2 3 4 5 6 7 ] none ]', '[ pad: [ 1 [ 2 ] [ 3 4 ] ] none ]', '[ pad: func [ q ] [ [ q ] ] pad2: "text" none ]']
def tasks(glon, work):
    """Three tasks wait in the middle of leaving compiled code, while their module is taken out and another is loaded.  Beside the task module there is little
    room for code, so the arena is small"""
    k = Maker(glon, work + '/tasks'); small = open(H + '/arena.glon').read(); small = k.file(small.replace(' '.join(['EXIT'] * 120), ' '.join(['EXIT'] * 26)).replace('arena-size: 2040', 'arena-size: 442'))
    v1 = k.file("[ slow: func [ a ] [ yield * a 10 ] from: reduce [ :slow ] ask: func [ n ] [ + 1 inner n ] inner: func [ n ] [ x: block-at from 0 + n x n ] ]")
    v2 = k.file("[ ask: func [ n ] [ + 2 inner n ] inner: func [ n ] [ x: block-at from 0 - x n n ] ]"); m1 = k.module(v1)[0]; all2 = k.file(open(v1).read()[:open(v1).read().index('ask:')] + open(v2).read()[2:]); m2 = k.module(all2)[0]
    keep = k.file("[ keep!: masm 3 [ LIT SCRATCH_C ! LIT SCRATCH_B ! DUP LIT 16 MOD SUB LIT SCRATCH_A ! LIT SCRATCH_C @ LIT SCRATCH_A @ LIT 2 ADD LIT SCRATCH_B @ LIT 16 DIV ADD ! ARITY 0 EXIT ] answers: [ 0 0 0 0 0 0 ] ]")
    # a module is ordinary Glon, so its text can be read at one time and done at another: here inside a task
    new = open(all2).read().strip()[1:-1]; later = k.file('[ staged: [ %s ] none ]' % new); both = k.file('[ staged: [ %s\n%s none ] none ]' % (new, '\n'.join(blocks(open(m2).read()))))
    swap = "[ answers: reduce [ 0 0 0 0 0 0 0 0 ] tasks/error: none spawn [ keep! answers 0 ask 1 keep! answers 1 ask 5 ] spawn [ keep! answers 2 ask 2 keep! answers 3 ask 6 ] spawn [ %s do staged %s keep! answers 6 ask 3 keep! answers 7 ask 4 ] run-tasks answers ]"
    look = "keep! seen 0 g2m/leaving keep! seen 1 g2m/w.block-at g2m/modules 2 g2m/unload 'ask keep! seen 2 g2m/w.= none g2m/modules"
    end = k.file('[ tasks/error ]'); again = k.file("[ keep! seen 4 g2m/leaving g2m/sweep keep! seen 5 g2m/w.= none g2m/w.block-at g2m/modules 0 seen ]"); seen = k.file("[ seen: reduce [ 0 0 0 0 0 0 ] none ]");
    task = os.environ.get('GLON_TASK') or UP + '/../../modules/task.glon'; x = run(glon, [task, keep, v1, later, k.file(swap % ('', '')), end])
    return x, run(glon, [task, *NEEDS[:2], small, NEEDS[3], k.file(POISON), keep, seen, v1, m1, both, k.file(swap % (look, 'keep! seen 3 g2m/w.block-at g2m/modules 2')), end, again])


def tidy(p): return re.sub(r'^#\[(func|raw)\]\n|^none\n', '', re.sub(r'(SIN! escape \w+) \d+', r'\1 #', p.stdout), flags=re.M)


def missed(said):
    """The numbers of the loadings after which no compiled code was entered: those that said why they refused the module, and the others"""
    parts = re.split(r'(?m)^(%s|%s)$' % (RAN, NOT), said); told, untold = [], []
    for i, (text, what) in enumerate(zip(parts[::2], parts[1::2])):
        if what == NOT: (told if re.search(r'(?m)^#\[SIN! g2m ', text) else untold).append(i)
    return told, untold


TRIES = 200                                                      # far more than a Glon that works needs for ten


def sequence(a):
    glon, work, seed = a; k = Maker(glon, '%s/%d' % (work, seed)); r0 = random.Random(seed).random() < 0.2
    # some give x and y a value outside: from then on, those in new functions are the same words, and modules are refused
    words = k.file('[ %s none ]' % '\n'.join(MASM.findall(WORDS))); evaluated, compiled, n = [words], NEEDS + [k.file(POISON), words], 0
    first = seed; each = []
    while n < 10:
        if seed > first + TRIES * 1000003: return first, False, 0, [0, 0, 0], '%s: %d programs in a row cannot be used: each stops, never ends or is refused' % (k.d, TRIES)
        seed += 1000003; g = Gen(random.Random(seed)); src, calls = g.program(); calls = [c for c in calls if '+: func' not in c and (r0 or not re.match(r'\[ (x|y): ', c))]; whole = k.file(src); s = k.file(MASM.sub('', src)); fs = [k.file(c) for c in calls]
        try: p = run(glon, [words, s, *fs], 10)
        except subprocess.TimeoutExpired: continue
        if p.returncode: continue                                # it stops the machine, or never ends
        m = k.module(whole)
        if not m: continue
        evaluated += [s, *fs]; each.append([s, k.file('[ judge [ %s none ] ]' % '\n'.join(blocks(open(m[0]).read()))), m[1], *fs, k.file('[ probe ]')]); compiled += each[-1]; n += 1
    x, y = run(glon, evaluated), run(glon, compiled); drop = r'(%s|%s|#\[(func|raw)\]|none|#\[SIN! g2m .*)$' % (RAN, NOT); ran = y.stdout.split('\n').count(RAN)
    told, untold = missed(y.stdout)
    # the others must be programs that no call gives anything their code is for: then it is not entered in a Glon that has loaded nothing else either
    for i in untold:
        if NOT not in run(glon, NEEDS + [k.file(POISON), words] + each[i]).stdout.split('\n'): return seed, False, 0, [ran, 0, 0], 'no compiled code was entered after loading %d, which said nothing, and by itself it is' % i
    ran = [ran, len(told), len(untold)]
    # apart from that, what loading says is not looked at
    x.stdout, y.stdout = tidy(x), tidy(y)
    u, v = ([l for l in p.stdout.splitlines() if not re.match(drop, l)] for p in (x, y)); same = (x.returncode, u) == (y.returncode, v); why = ''
    if not same and any(tidy(run(glon, evaluated[:1] + [k.file(p)] + evaluated[1:])) != tidy(x) for p in PADS): return seed, True, 0, ran, 'stray'
    if not same: i = next((i for i, (p, q) in enumerate(zip(u, v)) if p != q), min(len(u), len(v))); why = '%s: line %d\n  %s\n  %s\n  %s' % (k.d, i, u[i:i + 3], v[i:i + 3], y.stderr[-300:])
    if same: shutil.rmtree(k.d)
    return seed, same, len(u), ran, why


def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    glon, work, n = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]); seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1; bad = 0
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for name, same, x, y in pool.map(lambda i: case(glon, work, i), range(len(CASES))): same = same and len(x) > 1; bad += not same; print('%s: %s' % (name, 'the same %s' % x[1:] if same else 'DIFFERENT\n  evaluated %s\n  compiled  %s' % (x, y)))
        x, y = tasks(glon, work); want = r'\[ 2 (\d+) 0 (?!\1 )\d+ 0 1 \]'         # two were leaving; the old one kept its room; the new one got other room; later it was given back
        a, b = (['', '', *p.stdout.split('\n')][-n - 1:-1] for p, n in ((x, 1), (y, 2))); a = a[0]; same = bool(a) and x.returncode == y.returncode == 0 and b[0] == a and bool(re.fullmatch(want, b[1])); bad += not same
        print('replaced while two tasks wait in the middle of leaving it: %s' % ('the same %s' % a if same else 'DIFFERENT %s %s %s' % (a, b, y.stderr[-300:])))
        lines = stray = 0; ran = [0, 0, 0]
        for s, same, u, c, why in pool.map(sequence, [(glon, work, seed + i) for i in range(n)]):
            lines += u; ran = [p + q for p, q in zip(ran, c)]; stray += why == 'stray'
            if not same: bad += 1; print(s, 'DIFFERENT', why)
    print('%d times ten programs in one Glon: %d values compared, compiled code was entered after %d of %d loadings, %d said why they refused the module, and %d have no call that their code is for, tried alone; %d differ; in %d the evaluator read stray memory' % (n, lines, ran[0], 10 * n, *ran[1:], bad, stray))
    if n and not bad and sum(ran) != 10 * n: sys.exit('%d loadings are not accounted for' % (10 * n - sum(ran)))
    if n and not bad and not (lines and ran[0]): sys.exit('nothing was compared: no value, or no compiled code was entered')        # two programs that both do nothing are the same too
    sys.exit(bad > 0)


if __name__ == '__main__': main()
