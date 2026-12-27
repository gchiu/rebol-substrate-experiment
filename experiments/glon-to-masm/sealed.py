#!/usr/bin/env python3
"""sealed.py GLON WORK N [SEED] [--compiler CMD] -- sealed units must do what the evaluator does, or say that they cannot; never anything else.
N random programs of fuzz.py, whole ones only: a program is left out if a function of it cannot be compiled.  Each is sealed for its calls, and each call is made
in a Glon of its own, with the evaluated program and with the sealed one.

A sealed function has no body that the evaluator could run.  So a call that gives the same was done by compiled code, and the others must end in `g2m sealed`:
a word had another meaning, a value was not what the code is for, or there was not enough stack.

It fails if a call differs in any other way, if fewer than half of the calls give the same, or if none ends in that error.  For some programs + is then given
another meaning before the unit is loaded, which must be refused; and every function in the source is replaced by one that only raises an error, which
must change nothing: a sealed unit puts its functions in the place of those, whatever they were.  Only a block that a function always hands on as the same one
is taken from the source, and a unit that has such a block is refused then.

Last, thirty functions that call one another while many values wait, with less and less room for the stack: each time the right answer, or `g2m sealed`.
And functions that call themselves, one another, one another through others, or are called from the evaluator while it waits: around the greatest depth that
there is room for, one deeper each time."""
import os, random, re, shlex, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from fuzz import Gen, Leaver, judge, run
H = os.path.dirname(os.path.abspath(__file__)); ERROR = 'g2m sealed'


def one(a):
    glon, work, seed, compiler = a; r = random.Random(seed); g = (Leaver if seed % 4 == 3 else Gen)(r); src, calls = g.short_names(*g.program()); d = '%s/%d' % (work, seed); shutil.rmtree(d, True); os.makedirs(d)
    def w(n, t): open(d + '/' + n, 'w', newline='\n').write(t); return d + '/' + n
    s = w('src.glon', src); users = w('users.glon', '[ %s none ]\n' % '\n'.join(calls)); m = d + '/masm.glon'; count = {}
    p = subprocess.run([*compiler, s, m, '--sealed-for', users], capture_output=True, text=True)
    if p.returncode: shutil.rmtree(d); return seed, {'not whole': 1}, [], None
    before = [s, H + '/support.glon', H + '/link.glon', m]; bad = []
    for i, c in enumerate(calls):
        if '+: func' in c: continue                             # it changes what the test itself needs
        f = w('c%02d.glon' % i, c + '\n'); x, y = run(glon, [s, f], 3), run(glon, [*before, f], 3)
        x, y = (x[0], x[1][1:], *x[2:]), (y[0], y[1][3:], *y[2:]); how = judge(x, y); mine = re.search(r'(?<![\w/:])f\d+(?!\w)', c)
        if how == 'DIFFERENT' and any(ERROR in str(t) for t in (*y[1], *y[2:])): how = 'sealed'
        elif how == 'DIFFERENT': bad.append('call %d: evaluated %.200s, sealed %.200s' % (i, x, y))
        elif not mine: how = 'no call'
        count[how] = count.get(how, 0) + 1
    keep = (src, s, m, users) if not bad else None
    if not bad and seed % 10: shutil.rmtree(d)
    return seed, count, bad, keep


def replaced(glon, d, src, m):
    """Is another meaning of + refused?  And do the calls give the same when the functions of the source are worth nothing?"""
    loaded = [H + '/support.glon', H + '/link.glon', m]; plus = d + '/plus.glon'; open(plus, 'w').write('[ was: :+ +: func [ a b ] [ was a b ] none ]\n')
    q = subprocess.run([glon, d + '/src.glon', plus, *loaded], capture_output=True, encoding='latin-1', timeout=20); refused = q.returncode != 0 and 'g2m redefined +' in q.stdout + q.stderr
    names = re.findall(r'(?m)^(f\d+): func (\[.*?\])', src); gone = d + '/gone.glon'; open(gone, 'w').write('[ %s none ]\n' % ' '.join("%s: func %s [ raise 'evaluated ]" % x for x in names)); same = 0; block = 'g2m/fixed ' in open(m).read(); calls = sorted(x for x in os.listdir(d) if re.fullmatch(r'c\d+\.glon', x))
    for c in calls:
        x, y = (run(glon, [d + '/src.glon', *g, *loaded, d + '/' + c], 3) for g in ([], [gone])); same += 'g2m not-the-block-compiled' in str(y) if block else judge(x, y) != 'DIFFERENT'
    return refused, len(names) > 0 and same == len(calls)


def narrow(glon, work):
    """What came of it with each size: the answer, the error, or anything else"""
    d = work + '/narrow'; shutil.rmtree(d, True); os.makedirs(d); w = lambda n, t: open(d + '/' + n, 'w').write(t) and d + '/' + n
    s = w('src.glon', '[\n%s\nf30: func [ a b c d e g h ] [ a ]\n]\n' % '\n'.join('f%d: func [ a b c d e g h ] [ + b f%d + a 1 c d e g h b ]' % (i, i + 1) for i in range(30))); c = w('call.glon', '[ f0 5 1 2 3 4 5 6 ]\n'); got = []; want = str(35 + 5 * sum(range(1, 7)))
    p = subprocess.run([sys.executable, H + '/reference.py', s, d + '/masm.glon', '--sealed-for', c], capture_output=True, text=True); assert p.returncode == 0, p.stderr
    for size in range(1, 400):                                   # the reader takes 17 cells of the code area for each EXIT; at last there is no room for more code
        f = w('fill.glon', '[ fill: masm 0 [ %s] none ]\n' % ('EXIT ' * size))
        x = run(glon, [s, H + '/support.glon', H + '/link.glon', d + '/masm.glon', f, c], 10)
        if x[0] == 'space': break
        got.append('answer' if want in x[1] else 'sealed' if ERROR in str(x) else str(x)[:300])
    return got


SHAPES = {                                                      # the functions, what is called with n, and the answer
    'itself': ('f: func [ n ] [ either n [ + n f - n 1 ] [ 0 ] ]', '[ f %d ]', lambda n: n * (n + 1) // 2),
    'one another': ('f: func [ n ] [ either n [ + n g - n 1 ] [ 0 ] ]\ng: func [ n ] [ either n [ + 1 h - n 1 n ] [ 0 ] ]\nh: func [ n m ] [ - + m f n m ]', '[ f %d ]', lambda n: sum(n - i if i % 2 == 0 else 1 for i in range(n))),
    'through others': ('f: func [ n ] [ either n [ + n a 1 2 3 - n 1 ] [ 0 ] ]\na: func [ p q r n ] [ - + p b p q r n p ]\nb: func [ p q r n ] [ - + p c p q r n p ]\nc: func [ p q r n ] [ - + + p q + r f n + + p q r ]', '[ f %d ]', lambda n: n * (n + 1) // 2),
    # the evaluator calls compiled code, which it was called from: nothing compiled can call a function that it gets as a value
    'by the evaluator': ('f: func [ n ] [ + n 1 ]', '[ up: func [ n ] [ either n [ f up - n 1 ] [ 0 ] ] up %d ]', lambda n: n),
}


def recursion(glon, work):
    """For each shape, calls deeper and deeper, one more each time: the answer up to some depth, and from the next one on
    the stop that the evaluator comes to as well, when its stacks are full; never another answer"""
    d = work + '/recursion'; shutil.rmtree(d, True); os.makedirs(d); w = lambda n, t: open(d + '/' + n, 'w').write(t) and d + '/' + n; bad = 0
    for name, (src, call, answer) in SHAPES.items():
        k = name.replace(' ', '-'); s = w(k + '.glon', '[\n%s\nnone ]\n' % src); u = w(k + '.for', '[ f none ]\n'); m = d + '/' + k + '.masm'
        p = subprocess.run([sys.executable, H + '/reference.py', s, m, '--sealed-for', u], capture_output=True, text=True); assert p.returncode == 0, p.stderr
        def at(n, loaded=[H + '/support.glon', H + '/link.glon', m]):
            x = run(glon, [s, *loaded, w('%s-%d%s' % (k, n, '' if loaded else '-e'), call % n + '\n')], 20)
            return 'answer' if x[0] == 'end' and str(answer(n)) in x[1][:-1] else 'stop' if x[0] == 'stop' and 'machine-level fail-stop' in x[2] or ERROR in str(x) else str(x)[:300]
        low, high = 1, 1
        while high < 1 << 16 and at(high) == 'answer': low, high = high, high * 2
        while high - low > 1: mid = (low + high) // 2; low, high = (mid, high) if at(mid) == 'answer' else (low, mid)
        with ThreadPoolExecutor(os.cpu_count()) as pool: got = list(pool.map(at, range(max(1, low - 20), low + 60)))
        first = got.index('stop') if 'stop' in got else -1; right = first > 0 and set(got[:first]) == {'answer'} and set(got[first:]) == {'stop'}
        mine = next((n for n in range(1, low + 200) if at(n, []) != 'answer'), 0) - 1; right = right and at(mine + 1, []) == 'stop'; bad += not right      # where the evaluator stops
        print('calls %s: %s' % (name, 'the answer to depth %d, then it stops; evaluated, to depth %d' % (max(1, low - 20) + first - 1, mine) if right else 'WRONG %s' % [x for x in got if x not in ('answer', 'stop')][:2]))
    return bad


def main():
    a = sys.argv[1:]; compiler = [sys.executable, H + '/reference.py']
    if '--compiler' in a: i = a.index('--compiler'); compiler = shlex.split(a[i + 1]); del a[i:i + 2]
    if len(a) not in (3, 4): sys.exit(__doc__)
    glon, work, n = os.path.abspath(a[0]), os.path.abspath(a[1]), int(a[2]); seed = int(a[3]) if len(a) > 3 else 1; total = {}; bad = 0; kept = []
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for s, count, wrong, keep in pool.map(one, [(glon, work, seed + i, compiler) for i in range(n)]):
            for k, v in count.items(): total[k] = total.get(k, 0) + v
            bad += len(wrong)
            for t in wrong[:2]: print(s, 'DIFFERENT', t)
            if keep and not s % 10: kept.append((s, keep))
    print('; '.join('%s %d' % x for x in sorted(total.items(), key=lambda x: -x[1]))); tried = 0
    for s, (src, _, m, users) in kept[:5]:
        refused, same = replaced(glon, '%s/%d' % (work, s), src, m); tried += 1
        if not refused or not same: bad += 1; print(s, 'WRONG: another meaning of + was refused: %s; the same without the functions of the source: %s' % (refused, same))
    print('%d programs: another + was refused, and nothing changed when the functions of the source were gone' % tried if not bad else 'WRONG: %d' % bad)
    got = narrow(glon, work); other = [x for x in got if x not in ('answer', 'sealed')]; print('less and less stack: %d times the answer, %d times the error, %d times something else' % (got.count('answer'), got.count('sealed'), len(other)))
    if other or len(set(got)) < 2: bad += 1; print('WRONG', other[:2])
    bad += recursion(glon, work)
    same, sealed = total.get('same', 0), total.get('sealed', 0)
    if not (tried and sealed and same > sealed): sys.exit('too little was compared')
    sys.exit(bad > 0)


if __name__ == '__main__': main()
