#!/usr/bin/env python3
"""survey.py -- what the Glon in this repository asks of a compiler.  Reads the libraries, modules, demos and larger programs, finds every
function made at the top of a source or a vocabulary, and puts it in the first class that has all it uses:
  A  numbers, text, words, variables, either, loops with literal blocks, calls of functions and masm words known by name
  B  also blocks: reduce, block literals as data, do and judge of a literal block
  C  also makes closures: func, does, lambda with a literal body
  D  also needs what only the evaluator has: do or invoke of a computed block, a computed body, a loop over a computed block
A word that is no known function counts as a variable.  Whether one of those holds a closure when it runs cannot be seen here;
`passed` counts the functions some call gives a closure to (func, does or :word as an argument)."""
import glob, os, re, sys
R = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + '/../..'); os.chdir(R)
GROUPS = [('the Glon translator', ['experiments/s1-aot-glon/*.glon']), ('libraries', ['jupyter/prelude.glon', 'demo/shop/*.glon', 'modules/*.glon']),
          ('view', ['view/glon/*.glon', 'desktop/*.glon']), ('LaTeX, DEFLATE', ['experiments/glon-latex/*.glon', 'experiments/glon-deflate/*.glon']),
          ('games, traffic', ['demos/*/*.glon', 'demo/shop/demos/*.glon'])]
NATIVE = {**dict.fromkeys(['+', '-', '*', '/', '=', '<', '>', '<=', '>=', 'block-at', 'judge*'], 2), 'print': 1, 'values': 1, 'either': 3, 'do': 1, 'invoke': 0, 'reduce': 1,
          'create-sin': 3, 'sin?': 1, 'sin-type': 1, 'sin-id': 1, 'sin-arg': 1, 'raise': 1, 'judge': 1, 'block-len': 1, 'func': 2, 'does': 1, 'lambda': 2, 'set': 2, 'return': 1}


def read(text):
    toks = re.findall(r'"[^"]*"|\[|\]|[^\s\[\]"]+', re.sub(r';;.*', '', text)); at = 0
    def block():
        nonlocal at
        b = []
        while at < len(toks):
            t = toks[at]; at += 1
            if t == '[': b.append(block())
            elif t == ']': return b
            else: b.append(t)
        return b
    return block()


def tops(b, prefix=''):
    """name, parameters, body of each function; masm words with their arity"""
    i = 0
    while i < len(b):
        x = b[i]
        if x == 'vocabulary' and i + 2 < len(b) and isinstance(b[i + 2], list): yield from tops(b[i + 2], prefix + b[i + 1] + '/'); i += 3; continue
        if x == 'do' and i + 1 < len(b) and isinstance(b[i + 1], list): yield from tops(b[i + 1], prefix); i += 2; continue
        if isinstance(x, list) and len(b) == 1: yield from tops(x, prefix)
        if isinstance(x, str) and x.endswith(':') and i + 2 < len(b):
            n = prefix + x[:-1]
            if b[i + 1] == 'func' and isinstance(b[i + 2], list) and i + 3 < len(b) and isinstance(b[i + 3], list): yield n, b[i + 2], b[i + 3]; i += 4; continue
            if b[i + 1] in ('masm', 'raw'): yield n, (0 if isinstance(b[i + 2], list) else int(b[i + 2])), None; i += 3 if isinstance(b[i + 2], list) else 4; continue
            if b[i + 1] == 'does': yield n, [], b[i + 2]; i += 3; continue
        i += 1


def count(b): return sum(count(x) if isinstance(x, list) else 1 for x in b)
LOOPS = {'loop/while': (0, 1), 'loop/repeat': (1,), 'loop/range': (3,)}


class Look:
    def __init__(self, name, params, body, known, passed):
        self.known, self.passed, self.need, self.why, self.params = known, passed, 0, set(), set(params); self.prefix = name.rsplit('/', 1)[0] + '/' if '/' in name else ''
        self.block(body)

    def is_(self, n, why):
        self.need = max(self.need, n)
        self.why.add(why)

    def block(self, b):
        i = 0
        while i < len(b): i = self.expr(b, i)

    def code(self, b, i, what):
        """An argument that is run: a literal block, or not"""
        if i < len(b) and isinstance(b[i], list): self.block(b[i]); return i + 1
        self.is_(3, what + ' of a computed block'); return self.expr(b, i)

    def expr(self, b, i):
        if i >= len(b): return i
        x = b[i]; i += 1
        if isinstance(x, list): self.is_(1, 'a block as data'); return i
        if re.fullmatch(r'-?\d+|".*"|\'.*|none', x, re.S) or x.startswith(':'): return i
        if x.endswith(':'): return self.expr(b, i)
        if x in ('func', 'lambda', 'does'):
            self.is_(2, 'makes a closure')
            if x != 'does': i += 1
            return self.code(b, i, 'a function')
        if x == 'either':
            i = self.expr(b, i); return self.code(b, self.code(b, i, 'either'), 'either')
        if x in ('do', 'judge'): self.is_(1, x); return self.code(b, i, x)
        if x == 'invoke': self.is_(3, 'invoke'); return self.expr(b, i)
        if x == 'case':
            self.is_(1, 'case')
            if i < len(b) and isinstance(b[i], list):
                for y in b[i]: self.block(y) if isinstance(y, list) else None
                return i + 1
            self.is_(3, 'case of a computed block'); return self.expr(b, i)
        if x == 'reduce':
            self.is_(1, 'reduce'); return self.code(b, i, 'reduce')
        if x in LOOPS:
            for k in range({'loop/while': 2, 'loop/repeat': 2, 'loop/range': 4}[x]):
                i = self.code(b, i, 'a loop') if k in ({'loop/while': (0, 1), 'loop/repeat': (1,), 'loop/range': (3,)}[x]) else self.expr(b, i)
            return i
        if x in self.params: return i
        n = self.known.get(self.prefix + x, NATIVE.get(x, self.known.get(x)))
        if n is None: return i
        for k in range(n):
            if i < len(b) and isinstance(b[i], str) and (b[i].startswith(':') or b[i] in ('func', 'does', 'lambda')): self.passed.add(self.prefix + x if self.prefix + x in self.known else x)
            i = self.expr(b, i)
        return i


files = {g: sorted({f for p in ps for f in glob.glob(p) if not re.search(r'test|vectors', f)}) for g, ps in GROUPS}
all_ = {f: list(tops(read(open(f, encoding='utf-8', errors='replace').read()))) for fs in files.values() for f in fs}
known = {n: (p if b is None else len(p)) for fs in all_.values() for n, p, b in fs}; passed = set(); why = {}
print('%-20s %5s %9s %7s   %-31s  %s' % ('', 'files', 'functions', 'words', 'functions in class A B C D', 'words in class, %'))
total = [[0, 0] for _ in 'ABCD']; results = []
for g, fs in files.items():
    n = [[0, 0] for _ in 'ABCD']
    for f in fs:
        for name, p, b in all_[f]:
            if b is None: continue
            b = b if isinstance(b, list) else [b]
            l = Look(name, p, b, known, passed); w = count(b); n[l.need][0] += 1; n[l.need][1] += w; results.append((name, l))
            for y in l.why: why[y] = why.get(y, 0) + 1
    fns, words = (sum(x[k] for x in n) for k in (0, 1)); total = [[a + c for a, c in zip(t, x)] for t, x in zip(total, n)]
    print('%-20s %5d %9d %7d   %s   %s' % (g, len(fs), fns, words, ' '.join('%6d' % x[0] for x in n), ' '.join('%4.0f' % (100 * x[1] / max(1, words)) for x in n)))
fns, words = (sum(x[k] for x in total) for k in (0, 1))
print('%-20s %5d %9d %7d   %s   %s' % ('all', len(all_), fns, words, ' '.join('%6d' % x[0] for x in total), ' '.join('%4.0f' % (100 * x[1] / words) for x in total)))
print('\npassed: %d of the functions are given a closure by some call' % len({n for n, _ in results} & passed))
for y, n in sorted(why.items(), key=lambda t: -t[1]): print('%5d  %s' % (n, y))
