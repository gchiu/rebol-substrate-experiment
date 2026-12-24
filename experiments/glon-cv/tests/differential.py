#!/usr/bin/env python3
"""differential.py KERNEL_TEST ROOT [PROGRAMS [SEED]] -- interpreted and
compiled execution, compared.

Random programs in the notation, and the applications' own routines on random
matrices, are run four ways:

  interp   tests/interp.py, NOTATION.md executed directly
  masm     compiled to a masm word        (interpreted by nothing: S1 code)
  plain    compiled to a Glon function    (interpreted by Glon's evaluator)
  checked  the same with every index checked

The answer and every element of every matrix must be equal.  A program that
does what the notation forbids (interp raises Fault) is counted, and only the
checked target is asked to report it."""
import os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'tools')]
import methodc  # noqa: E402
from interp import Fault, Interp, Matrix  # noqa: E402

LIBS = ['jupyter/prelude.glon', 'demo/shop/strings.glon', 'demo/shop/strings-ext.glon', 'demo/shop/list.glon']


class Gen:
    """one random routine: ints a b, matrices m (read) and n (written)"""
    def __init__(self, rnd, name):
        self.r, self.vars, self.loops = rnd, ['a', 'b'], 0
        body = self.block(3, ['a', 'b'])
        self.src = 'routine %s "random" [ m [matrix!] n [matrix!] t [string!] a b ] [\n%s    return %s\n]\n' % (
            name, body, self.expr(2, ['a', 'b']))

    def atom(self, known):
        k = self.r.random()
        if k < .3:
            return str(self.r.choice([0, 1, 2, 3, 7, 16, -1, -5, 100]))
        if k < .75:
            return self.r.choice(known)
        if k < .95:
            v = self.r.choice(known)            # v's remainder by 7, -6 to 6
            return '%s/:(%s)' % (self.r.choice('mn'), self.r.choice(['%s / 7 * -7 + %s' % (v, v), self.inside(known)]))
        return 't/:%s' % self.inside(known)

    def inside(self, known):
        return self.r.choice([str(self.r.randint(0, 8))] + [v for v in known if v[0] == 'i'] * 3)

    def expr(self, d, known):
        s = self.operand(d, known)
        for _ in range(self.r.choice([0, 1, 1, 2, 3])):
            op = self.r.choice(['+', '+', '-', '-', '*', '/', '//'])
            if self.r.random() < .02:           # now and then, one that may fail
                s += self.r.choice([' / %s' % self.operand(d, known), ' * 576460752303423487', ' + m/:%s' % self.r.choice(known)])
            s += ' %s %s' % (op, self.r.choice(['2', '3', '-4', '9']) if op in ('*', '/', '//') else self.operand(d, known))
        return s

    def operand(self, d, known):
        if d and self.r.random() < .3:
            return '(%s)' % (self.logic(d - 1, known) if self.r.random() < .3 else self.expr(d - 1, known))
        return self.atom(known)

    def logic(self, d, known):
        c = lambda: '(%s %s %s)' % (self.expr(0, known), self.r.choice(list(methodc.COMPARE)), self.operand(0, known))
        s = c()
        for _ in range(self.r.choice([0, 0, 1, 2]) if d else 0):
            s += ' %s %s' % (self.r.choice(['and', 'or']), c())
        return s

    def block(self, d, known, loop=False):
        """known is extended by what this block surely sets"""
        out = ''
        for _ in range(self.r.randint(1, 4)):
            k = self.r.random()
            if k < .4 or not d:
                v = self.r.choice(['a', 'b', 'x', 'y', 'z'])
                out += '%s: %s\n' % (v, self.expr(2, known))
                if v not in known:
                    known.append(v)
            elif k < .6:
                out += 'n/:%s: %s\n' % (self.inside(known), self.expr(1, known))
            elif k < .75:
                out += 'if %s [\n%s]\n' % (self.logic(1, known), self.block(d - 1, list(known)))
            elif k < .85:
                a, b = list(known), list(known)
                out += 'either %s [\n%s] [\n%s]\n' % (self.logic(1, known), self.block(d - 1, a), self.block(d - 1, b))
                known += [v for v in a if v in b and v not in known]
            elif k < .9:
                out += 'if %s [ return %s ]\n' % (self.logic(1, known), self.expr(1, known))
            elif self.loops < 2:
                self.loops += 1
                i = 'i%d' % self.loops
                out += '%s: 0\nwhile [%s < %d] [\n%s%s: %s + 1\n]\n' % (
                    i, i, self.r.randint(1, 5), self.block(d - 1, known + [i]), i, i)
                known.append(i)
        return out


def program(rnd, name):
    """one that fits: three masm words share a session's code space"""
    while True:
        src = Gen(rnd, name).src
        try:
            if glon(src)[1] <= 700:
                return src
        except methodc.Bad:
            pass


def session(kt, root, libs, sources, lines):
    """load Glon sources and run lines: one answer each"""
    with tempfile.TemporaryDirectory() as d:
        files = []
        for i, s in enumerate(sources):
            files.append(os.path.join(d, 's%d.glon' % i))
            open(files[-1], 'w').write(s)
        cases = os.path.join(d, 'cases')
        open(cases, 'w').write('\n'.join(lines) + '\n')
        r = subprocess.run([kt] + libs + files + ['-f', cases], cwd=root, capture_output=True, text=True, timeout=170)
        got = [l[1:].strip() for l in r.stdout.splitlines() if l.startswith('=')]
        return got, r.stdout[-300:] + r.stderr[-300:] if len(got) != len(lines) else ''


def glon(src, *opt):
    plain = 'all' if 'plain' in opt or 'checked' in opt else ''
    out, helpers = methodc.compile_source(src, [plain] if plain else [], 'checked' in opt)
    return '\n'.join(c.glon() for c in out), sum(c.cells() for c in out), helpers


def fill(name, cells):
    p = ['matrix/poke %s %d %d' % (name, i, v) for i, v in enumerate(cells)]
    return [' '.join(p[i:i + 60]) for i in range(0, len(p), 60)]


PIECE = 24                                      # Glon prints at most 32 items of a list


def show(name, n):
    return [(i, 'reduce [ %s ]' % ' '.join('s/raw-at %s %d' % (name, methodc.GUARD + j) for j in range(i, min(n, i + PIECE))))
            for i in range(0, n, PIECE)]


SETUP = '[ fuzz/zeros: func [n] [ either < n 2 [ mk-string [ 0 ] ] [ h: fuzz/zeros / + n 1 2 either = n * 2 s/length h ' \
        '[ s/+ h h ] [ s/span s/+ h h 0 n ] ] ] ]'


def batch(kt, root, sources, calls):
    """calls: (routine, [Matrix | bytes | int]); yields (call, interp, {target: answer})"""
    src = ''.join(sources)
    it, lines, meta = Interp(src), [], []
    poke = '[ ' + methodc.POKE % (methodc.POKE_CELLS, methodc.GUARD + 1 - methodc.T_STRING) + ' ' + methodc.CHECKED + ' ]'
    text, cells = [SETUP, poke], 0
    for t, p in (('masm', 'k/'), ('plain', 'p/'), ('checked', 'c/')):
        g, c, _ = glon(src.replace('f/', p), t)
        text.append('[ ' + g + ' ]')
        cells += c
    sizes = sorted({(i, a.n) for _, args in calls for i, a in enumerate(args) if isinstance(a, Matrix)})
    for i, n in sizes:
        lines.append('z%dn%d: fuzz/zeros %d 0' % (i, n, n + 2 * methodc.GUARD))
        meta.append(None)
    for f, args in calls:
        mine = [Matrix(a.cells()) if isinstance(a, Matrix) else a for a in args]
        try:
            want = ('ok', it.call(f, mine))
        except Fault as e:
            want = ('fault', e.args[0])
        words, setup, shows = [], [], []
        for i, a in enumerate(args):
            if isinstance(a, Matrix):
                w = 'z%dn%d' % (i, a.n)
                setup += fill(w, a.cells())
                shows.append(show(w, a.n))
                words.append(w)
            else:
                words.append('"%s"' % a.decode() if isinstance(a, bytes) else str(a))
        for p in ('k/', 'p/', 'c/'):
            if want[0] == 'fault' and p != 'c/':
                continue
            for s in setup:
                lines.append(s + ' 0')
                meta.append(None)
            body = '%s %s' % (f.replace('f/', p), ' '.join(words))
            if want[0] == 'fault':
                body = 'e: judge [ %s ] either sin? e [ sin-type e ] [ -999 ]' % body
                shows = []
            lines.append(body)
            meta.append((f, args, want, p, None))
            for k, pieces in enumerate(shows):
                m = [m for m in mine if isinstance(m, Matrix)][k].cells()
                for i, x in pieces:
                    lines.append(x)
                    meta.append((f, args, want, p, m[i:i + PIECE]))
    got, why = session(kt, root, LIBS, text, lines)
    bad, n = [], {'k/': 0, 'p/': 0, 'c/': 0, 'fault': 0}
    if why:
        return n, ['session stopped after %d of %d: %s\n%s' % (len(got), len(lines), why, src)], cells
    for g, m in zip(got, meta):
        if m is None:
            continue
        f, args, want, p, matrix = m
        if want[0] == 'fault':
            n['fault'] += 1
            exp = {'range': 'range', 'overflow': 'math', 'divide': 'math'}[want[1]]
        elif matrix is None:
            n[p] += 1
            exp = str(want[1])
        else:
            exp = '[ %s ]' % ' '.join(map(str, matrix))
        if g != exp:
            bad.append('%s%s %s: wanted %s, got %s\n%s' % (p, f[2:], [a if isinstance(a, int) else '..' for a in args], exp, g,
                                                           src if len(sources) == 1 else ''))
    return n, bad, cells


def contour_calls(rnd):
    calls = []
    for _ in range(12):
        w, h = rnd.randint(2, 7), rnd.randint(2, 7)
        n = w * h
        q = rnd.random()
        bits = lambda: Matrix([int(rnd.random() < q) for _ in range(n)])
        any_ = lambda: Matrix([rnd.randint(0, 255) for _ in range(n)])
        v = rnd.randint(0, 1)
        calls += [('f/threshold', [any_(), any_(), n, rnd.choice([0, 127, 200]), 255, 0]),
                  ('f/scan', [bits(), 0, n, h, w, 1, v, v]), ('f/scan', [bits(), n - 1, n, w, -1, -w, v, v]),
                  ('f/scan', [any_(), rnd.randint(0, n - 1), rnd.randint(0, n), w, 1, w, rnd.randint(0, 40), rnd.randint(200, 255)]),
                  ('f/border', [bits(), w, h, v, Matrix([0] * n)]), ('f/chain-code', [bits(), w, rnd.randint(0, n - 1), 1]),
                  ('f/next', [w, rnd.randint(0, n), rnd.randint(-1, 8)]),
                  ('f/pgm-row', [' '.join(str(rnd.randint(0, 255)) for _ in range(w)).encode(), 0, 0, any_(), rnd.randint(0, 3), n, rnd.choice([255, 15])])]
        calls[-1][1][2] = len(calls[-1][1][0])
        marks = sorted(rnd.sample(range(n), rnd.randint(1, n)))
        calls.append(('f/mark', [any_(), Matrix(marks + [0] * (n - len(marks))), len(marks), 255]))
    return calls


def hough_calls(rnd):
    calls = []
    for _ in range(8):
        w, h = rnd.randint(2, 6), rnd.randint(2, 6)
        n = w * h
        some = lambda k, lo=0, hi=255: Matrix([rnd.randint(lo, hi) for _ in range(k)])
        text = ' '.join(str(rnd.randint(0, 255)) for _ in range(w)).encode() + b' '
        k = rnd.choice([1, 3])
        calls += [('f/pgm-row', [text, 0, len(text), some(n), rnd.randint(0, 3), n]),
                  ('f/convolve', [some(n), some(n), w, h, some(k * k, -4, 8), k, rnd.choice([1, 1, 7]), rnd.choice([0, 0, 255, -90])]),
                  ('f/hough', [some(6, -99, 99), 6, 3, rnd.randint(0, 1), some(5 * w + 4, 0, 3), 5 * w, some(3 * w, -2 ** 40, 2 ** 40), w, rnd.randint(w, w + 4)]),
                  ('f/above', [some(n, 0, 9), rnd.randint(0, n - 1), rnd.randint(0, n), rnd.randint(1, w), w, rnd.randint(0, 9)]),
                  ('f/cross', [rnd.randint(-128, 128), rnd.randint(-2 ** 40, 2 ** 40), rnd.randint(1, 2 ** 40), w, rnd.randint(-2 ** 47, 2 ** 47)])]
    return calls


def main(a):
    kt, root = os.path.abspath(a[0]), os.path.abspath(a[1])
    count, seed = int(a[2]) if len(a) > 2 else 300, int(a[3]) if len(a) > 3 else 1
    jobs = []
    for k in range(count // 3):
        rnd = random.Random(seed * 100003 + k)
        srcs = [program(rnd, 'f/r%d' % i) for i in range(3)]
        calls = [('f/r%d' % i, [Matrix([rnd.randint(-20, 255) for _ in range(9)]), Matrix([rnd.randint(-20, 255) for _ in range(9)]),
                                b'Glon CV!!', rnd.randint(-30, 300), rnd.randint(-9, 9)]) for i in range(3) for _ in range(4)]
        jobs.append((srcs, calls))
    read = lambda f: [('routine ' + x + '\n') for x in open(os.path.join(HERE, '..', f)).read().replace('cv/', 'f/').split('\nroutine ')[1:]]
    calling = ('trace', 'peak')     # these call others: Glon only
    for app, calls in (('contour.method', contour_calls), ('hough.method', hough_calls)):
        keep = [x for x in read(app) if x.split()[1][2:] not in calling]
        for k in range(10):
            jobs.append((keep, calls(random.Random(seed * 77 + k))))
    total, bad = {'k/': 0, 'p/': 0, 'c/': 0, 'fault': 0}, []
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        for n, b, _ in ex.map(lambda j: batch(kt, root, *j), jobs):
            for k in n:
                total[k] += n[k]
            bad += b
    print('%d random programs and the routines of the applications, seed %d' % (count // 3 * 3, seed))
    print('calls equal to the notation executed directly: masm %(k/)d, plain Glon %(p/)d, checked Glon %(c/)d' % total)
    print('forbidden by the notation, reported by checked Glon: %d' % total['fault'])
    print('%d differences' % len(bad))
    print('\n'.join(bad[:4]))
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
