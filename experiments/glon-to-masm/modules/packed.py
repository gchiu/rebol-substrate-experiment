#!/usr/bin/env python3
"""packed.py GLON WORK N [SEED] -- packed modules (pack.py, unpack.glon) must do what the evaluator does with their source.  N times: eight random programs of
../fuzz.py, all with the same names, one after another in one Glon.  To each are added functions with functions in them, some made to be kept and called when
two later versions have been loaded, and functions that return from inside a loop.  Every other version is loaded in steps, and between them the old version
is asked and must answer as before.  When one more version is loaded half way and given up, nothing changes."""
import os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import test
from fuzz import Gen, NOT, RAN
H, UP, NEEDS = test.H, test.UP, test.NEEDS; EACH = 8


def nested(r):
    a, b, c = (r.randrange(-3, 9) for _ in range(3)); op = r.choice('+-*')
    return '''adder: func [ a ] [ func [ b ] [ %s + a b %d ] ]
early: func [ n ] [ loop/while [ 1 ] [ either > n %d [ return * n %d ] [ n: + n 1 ] ] 77 ]
inner: func [ a b ] [ x: func [ c ] [ either > c a [ return + %d c ] [ c: + c b ] %s c a ] y: x 1 + y x 9 ]
counter: func [ a ] [ do-it: func [ ] [ a: + a %d  a ] reduce [ :do-it func [ q ] [ either q [ return a ] [ none ] func [ ] [ + a %d ] ] ] ]
takes: func [ q ] [ either go [ set 'go 0 target [ + q 1 ] ] [ 5 ] ]
outer: func [ a ] [ b: [ + a 1 ] in: func [ ] [ b ] in 6 ]''' % (op, a, b, c, a, op, c or 1, b)


SHOW = ['[ kept-3 5 ]', '[ block-at pair-3 0 ]', '[ kept-1 4 ]', '[ kept-2 4 ]', '[ early 0 ]', '[ inner 3 2 ]', '[ invoke block-at pair-1 0 ]', '[ invoke block-at pair-2 1 1 ]', '[ last: invoke block-at pair-1 1 0 last ]', '[ early 50 ]',
        # a block that belongs to a call may go to a function of another version, but not to the same function; and not out through a function in it
        '[ go: 1 target: :takes judge [ takes-2 3 ] ]', '[ go: 1 target: :takes judge [ takes 3 ] ]', '[ go: 1 target: :takes-2 judge [ takes 3 ] ]', '[ judge [ outer 4 ] ]']
KEEP = '[ kept-3: :kept-2 pair-3: pair-2 kept-2: :kept-1 pair-2: pair-1 kept-1: adder 10 pair-1: counter 20 takes-2: :takes-1 takes-1: :takes none ]'
START = '[ kept-1: kept-2: kept-3: func [ q ] [ q ] pair-1: pair-2: pair-3: reduce [ func [ ] [ 0 ] func [ q ] [ 0 ] ] none ]'.replace('kept-1: kept-2: kept-3: func [ q ] [ q ]', ' '.join('kept-%d: func [ q ] [ q ]' % i for i in (1, 2, 3))).replace('pair-1: pair-2: pair-3: reduce [ func [ ] [ 0 ] func [ q ] [ 0 ] ]', ' '.join('pair-%d: reduce [ func [ ] [ 0 ] func [ q ] [ :last ] ]' % i for i in (1, 2, 3)) + ' last: func [ ] [ 0 ] go: 0 target: 0 takes-1: func [ q ] [ 5 ] takes-2: func [ q ] [ 5 ]')
CHECK = '[ asked: func [ ] [ reduce [ early 0 inner 3 2 ] ]  same: func [ p q ] [ = + * 31 block-at p 0 block-at p 1 + * 31 block-at q 0 block-at q 1 ] none ]'


def sequence(a):
    glon, work, seed = a; k = test.Maker(glon, '%s/%d' % (work, seed)); texts = seed % 3 == 0; words = k.file('[ %s none ]' % '\n'.join(test.MASM.findall(test.WORDS if texts else test.BLOCKS)))
    made = []; at = seed; start = k.file(START)
    ROWS = 83 if texts else 106; most = 17 * ROWS // 3          # rows of 17 cells that there is room for beside the programs' masm words; one version stays while the next is loaded, and wherever it lies there must be room for a third
    while len(made) < EACH:
        if at > seed + test.TRIES * 1000003: return seed, False, 0, 0, '%s: %d programs in a row cannot be used: each stops, never ends or is refused' % (k.d, test.TRIES)
        at += 1000003; r = random.Random(at); g = Gen(r); src, calls = g.program(); calls = [c for c in calls if '+: func' not in c and not re.match(r'\[ (x|y): ', c)]
        src = src.rstrip()[:-1] + nested(r) + '\n]\n'; whole = k.file(src); s = k.file(test.MASM.sub('', src)); fs = [k.file(c) for c in calls[:12] + [KEEP] + SHOW + calls[12:]]
        if g.texts and not texts: continue
        try: p = test.run(glon, [words, start, s, *fs], 10)
        except subprocess.TimeoutExpired: continue
        m = k.module(whole) if not p.returncode else None
        if m and int(re.search(r"g2m/module '\S+ (\d+)", open(m[0]).read())[1]) <= most: made.append((s, m, fs))
    # packed with what a program has read before each: the source of the one before
    pk = k.d + '/packed'; q = subprocess.run([sys.executable, H + '/pack.py', glon, pk, '--before', words, '--before', start] + [f for s, m, _ in made for f in (s, m[2], m[0])], capture_output=True, text=True, env=dict(os.environ, SLOTS='9'))
    if q.returncode: return seed, False, 0, 0, 'not packed: ' + q.stderr[-600:]
    evaluated = [words, start, k.file(CHECK)]; compiled = NEEDS[:2] + [k.file(open(NEEDS[2]).read().replace(' '.join(['EXIT'] * 120), ' '.join(['EXIT'] * ROWS)).replace('arena-size: 2040', 'arena-size: %d' % (17 * ROWS))), NEEDS[3]] + [k.file(test.POISON), pk + '/words.glon', H + '/unpack.glon', *evaluated, k.file('[ g2m/slots 9 12288 ]')]; most = 0
    for i, (s, m, fs) in enumerate(made):
        t = open('%s/%s.packed' % (pk, os.path.basename(m[0])[:-7])).read().replace('\n', ' '); text = k.file('[\nnew: ""\n%s\nnone\n]' % '\n'.join('set \'new s/+ new "%s"' % t[j:j + 480] for j in range(0, len(t), 480)))
        # the other globals are the program's; here they begin anew each time, before the module that needs them
        state = k.file(re.sub(r'^\S+: func \[.*\]$', '', open(s).read(), flags=re.M).rstrip()[:-1] + 'none\n]'); evaluated += [s, *fs]
        if i % 2: how = "[ was: asked  g2m/load-begin new  loop/while [ g2m/load-step ] [ either same was asked [ none ] [ print 'mixed ] ] none ]"
        else: how = '[ g2m/load new none ]'
        compiled += [state, text, k.file('[ g2m/load-begin new loop/repeat %d [ g2m/load-step ] g2m/load-cancel none ]' % random.Random(at + i).randrange(1, 14)), k.file(how), m[1], *fs, k.file('[ probe ]')]
    x, y = test.run(glon, evaluated), test.run(glon, compiled); drop = r'(%s|%s|#\[(func|raw)\]|none)$' % (RAN, NOT); ran = y.stdout.split('\n').count(RAN)
    x.stdout, y.stdout = test.tidy(x), test.tidy(y); u, v = ([l for l in p.stdout.splitlines() if not re.match(drop, l)] for p in (x, y)); same = (x.returncode, u) == (y.returncode, v); why = ''
    if not same and any(test.tidy(test.run(glon, evaluated[:1] + [k.file(p)] + evaluated[1:])) != test.tidy(x) for p in test.PADS): return seed, True, 0, ran, 'stray'
    if not same: i = next((i for i, (p, q) in enumerate(zip(u, v)) if p != q), min(len(u), len(v))); why = '%s: line %d\n  %s\n  %s\n  %s' % (k.d, i, u[i:i + 3], v[i:i + 3], ' '.join(l for l in y.stderr.splitlines() if not l.startswith('s1-aot'))[-300:])
    if same: shutil.rmtree(k.d)
    return seed, same, len(u), ran, why


def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    glon, work, n = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]); seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1; bad = lines = ran = stray = 0
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for s, same, u, c, why in pool.map(sequence, [(glon, work, seed + i) for i in range(n)]):
            lines += u; ran += c; stray += why == 'stray'
            if not same: bad += 1; print(s, 'DIFFERENT', why)
    print('%d times %d versions in one Glon: %d values compared, compiled code was entered after %d of %d loadings; %d differ; in %d the evaluator read stray memory' % (n, EACH, lines, ran, EACH * n, bad, stray))
    if n and ran * 5 < EACH * n * 4: sys.exit('compiled code was entered after too few loadings: a loading that leaves all to the evaluator is right too, and shows nothing')
    if not (lines and ran): sys.exit('nothing was compared: no value, or no compiled code was entered')        # two programs that both do nothing are the same too
    sys.exit(bad > 0)


if __name__ == '__main__': main()
