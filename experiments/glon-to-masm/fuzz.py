#!/usr/bin/env python3
"""fuzz.py GLON WORK N [SEED] [--compiler CMD] -- random programs, evaluated and compiled, must do the same: what they print, what
each call answers, which SIN! it raises, and what the globals hold after it.  GLON is a glon with the file and loop modules (frozen S1's is the
one to believe).  Each program has 3 functions and 30 calls, some of them after a function or + has been given a new meaning.

--compiler CMD: compile with CMD FILE OUT instead of reference.py."""
import glob, os, random, re, shlex, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
NUMBERS = [0, 1, -1, 2, 3, 7, -5, 10, 16, 536870911, 536870912, -536870912, -536870913, 2 ** 40, -2 ** 40, 2 ** 58, -2 ** 58, 2 ** 59 - 1, -2 ** 59, 2 ** 59 - 2, 759250124, 759250125]
SMALL = [0, 1, 2, 3, -1, 5]
OTHER = ['none', "'red", "'green", '"text"', ':f0', '[ 1 2 ]', 'mark', ':+', 'block-at [ green: ] 0', 'block-at [ :red ] 0', "judge [ raise create-sin 'a 'b 3 ]"]
GLOBALS = ['count', 'total', 'app/state', 'mark']


class Gen:
    def __init__(self, r): self.r = r; self.fns = []

    def num(self): return str(self.r.choice(NUMBERS if self.r.random() < .3 else SMALL))

    def expr(self, d):
        r = self.r; x = r.random()
        if d <= 0 or x < .3:
            y = r.random()
            if y < .55 and self.vars: return r.choice(self.vars)
            if y < .65: return r.choice(GLOBALS)
            if y < .68: return ':' + r.choice(self.vars) if self.vars else '1'
            if y < .71: return 'none'
            return self.num()
        if x < .33 and self.vars:                               # two values that are often no integers, or a large number written out
            v = r.choice(self.vars); w = r.choice(self.vars + ['mark', 'mark', '536870912', '1152921504606847', '576460752303423487', '-576460752303423488'])
            return '%s %s %s' % (r.choice('+ * < = = /'.split()), v, w)
        if x < .62: return '%s %s %s' % (r.choice('+ - * / + - *'.split()), self.expr(d - 1), self.expr(d - 1))
        if x < .74: return '%s %s %s' % (r.choice('< > <= >= = ='.split()), self.expr(d - 1), self.expr(d - 1))
        if x < .82: return 'either %s [ %s ] [ %s ]' % (self.expr(d - 1), self.body(d - 1, 2), self.body(d - 1, 2))
        if x < .87: return self.assign(d)
        if x < .885: return 'print ' + self.expr(d - 1)
        if x < .90: return 'return ' + self.expr(d - 1)
        if x < .93 and self.loops < 2: return self.loop(d)
        return self.call(d)

    def call(self, d):
        r = self.r; own = self.calls < 2 and self.fuel and not self.loops
        if own and r.random() < .5:
            self.calls += 1; n, p = self.name, len(self.params); return ' '.join([n, '- fuel 1'] + [self.expr(d - 1) for _ in range(p - 1)])
        if not self.fns or self.loops: return self.num()
        n, p, fuel = r.choice(self.fns); a = [self.expr(d - 1) for _ in range(p)]
        if fuel: a[0] = str(r.randrange(4))
        return ' '.join([n] + a)

    def assign(self, d):
        r = self.r; x = r.random()
        if x < .2: g = r.choice(GLOBALS); return ("set '%s %s" if r.random() < .3 or '/' not in g and r.random() < .3 else '%s: %s') % (g, self.expr(d - 1))
        v = r.choice(self.locals + self.free)
        if x < .5: return 'either %s [ %s: %s %s ] [ %s ]' % (self.expr(0), v, r.choice(['mark', 'none', ':a' if 'a' in self.vars else 'none']), self.num(), self.num())
        return '%s: %s' % (v, self.expr(d - 1))

    def loop(self, d):
        r = self.r; self.loops += 1; x = r.random(); k = 'k%d' % self.loops
        if x < .35: s = 'loop/repeat %s [ %s ]' % (r.choice(['0', '1', '3', '-2', '4', 'none'] + self.locals[:1] * 0), self.body(d - 1, 2))
        elif x < .7:
            w = r.choice(['i', 'j'] + self.free); s = "loop/range '%s %s %s [ %s ]" % (w, r.choice(['0', '-1', '2', 'none'][:3 if r.random() < .9 else 4]), r.choice(['3', '0', '4']), self.body(d - 1, 2))
            if w not in self.vars: self.vars.append(w)
        else:
            self.uses.add(k); s = 'either 1 [ %s: 0 loop/while [ %s< %s %d ] [ %s: + %s 1 %s ] ] [ 0 ]' % (k, r.choice(['', '', self.expr(0) + ' ']), k, r.randrange(4), k, k, self.body(d - 1, 2))
        self.loops -= 1; return s

    def body(self, d, n):
        return ' '.join(self.expr(d) for _ in range(self.r.randrange(0 if self.r.random() < .1 else 1, n + 1)))

    def function(self, i):
        r = self.r; self.name = 'f%d' % i; self.fuel = r.random() < .4; self.params = (['fuel'] if self.fuel else []) + ['a', 'b', 'c'][:r.randrange(4)]
        self.free = [p for p in self.params if p != 'fuel']; self.locals = ['x', 'y'][:r.randrange(1, 3)]; self.vars = self.params + self.locals; self.uses = set(); self.loops = self.calls = 0
        start = ' '.join('%s: %s' % (v, self.expr(0)) for v in self.locals if r.random() < .85); b = self.body(3, 4)
        if self.fuel: b = 'either <= fuel 0 [ %s ] [ %s ]' % (self.expr(1), b)
        for v in self.locals:                                  # never given a value: the reader would not take it for a local
            if v + ':' not in start + ' ' + b: start += ' either 0 [ %s: 1 ] [ ]' % v
        for v in 'i', 'j':                                      # used but never given a value: the reader knows no such word
            if v in self.vars and "'" + v not in b: b = "loop/range '%s 0 0 [ ] %s" % (v, b)
        self.fns.append((self.name, len(self.params), self.fuel)); return '%s: func [ %s ] [ %s %s ]' % (self.name, ' '.join(self.params), start, b)

    def program(self):
        src = '[\n%s\n%s\n]\n' % ('\n'.join('%s: %s' % (g, "'green" if g == 'mark' else i) for i, g in enumerate(GLOBALS)), '\n'.join(self.function(i) for i in range(3)))
        calls = []; r = self.r
        for k in range(30):
            n, p, fuel = r.choice(self.fns); a = [r.choice(OTHER) if r.random() < .2 else str(r.choice(NUMBERS if r.random() < .4 else SMALL)) for _ in range(p)]
            if fuel: a[0] = str(r.randrange(4))
            c = ' '.join([n] + a); x = r.random()
            c = 'invoke :%s' % c if x < .1 else '+ 1 ' + c if x < .2 else 'either 1 [ %s ] [ 0 ]' % c if x < .3 else c
            calls.append('[ judge [ %s ] ]' % c if x < .99 else '[ w: func [ ] [ return %s ] judge [ w ] ]' % c)
            if k == 20: calls.append(r.choice(['[ keep: :f1 f1: func [%s] [ 5 ] none ]' % ' '.join('abc'[:self.fns[1][1]]), '[ old: :+ +: func [ a b ] [ - a b ] none ]', "[ app/state: [ 1 ] none ]", '[ x: 5 i: 7 none ]',
                                                "[ total: :f0 none ]", '[ none ]']))
            if k % 5 == 4: calls += ['[ %s ]' % g for g in GLOBALS if g != 'total'] + ['[ :total ]']
        return src, calls


def cases():
    """What random programs meet too seldom.  Many calls to a run, but one to a run if it may stop the machine"""
    for f in sorted(glob.glob(H + '/cases/*.txt')):
        l = open(f).read().split('\n')[:-1]; n = 1 if 'return' in f else 40
        for i in range(0, len(l), n): yield f[:-4] + '.glon', l[i:i + n]


# with this loaded, memory is collected at every moment when compiled code has given over to the evaluator, while an error is made.
# What the stacks then hold must be values
COLLECT = '''[ collect/now: masm 0 [ CALL collect ARITY 0 EXIT ]
collect/and: func [ collect/x ] [ collect/now :collect/x ]
g2m/put-block :g2m/raise 1 [ raise create-sin collect/and g2m/sin-type collect/and g2m/sin-id collect/and g2m/sin-arg ]
none ]
'''


def one(a):
    glon, work, seed, compiler, only, k = a; r = random.Random(seed); src, calls = Gen(r).program() if seed else (open(only[0]).read(), only[1]); d = '%s/%d%s' % (work, seed, '' if seed else '-%d' % k); os.makedirs(d, exist_ok=True)
    def w(n, t): open(d + '/' + n, 'w').write(t); return d + '/' + n
    s = w('src.glon', src); c = [w('c%02d.glon' % i, x + '\n') for i, x in enumerate(calls)]
    p = subprocess.run([*compiler, s, d + '/masm.glon'], capture_output=True, text=True)
    if p.returncode: return seed, 'refused', p.stdout[-300:] + p.stderr[-300:]
    said = []
    more = [w('collect.glon', COLLECT)] if seed % 3 == 1 or not seed else []
    for extra in [], [H + '/support.glon', H + '/link.glon', *more, d + '/masm.glon']:
        try: q = subprocess.run([glon, s, *extra, *c], capture_output=True, encoding='latin-1', timeout=5)
        except subprocess.TimeoutExpired: return seed, 'slow', ''
        said.append((q.returncode, re.sub(r'#\[word \d+\]', '#[word]', q.stdout).split('\n')[3 if extra else 1:], q.stderr if q.returncode else ''))
    if 'code space exhausted' in said[1][2]: return seed, 'too large', ''
    if 'halted' in said[0][2]:                              # the machine stops: at the same place, after the same output?
        at = [x[2].split('glon: ')[-1] for x in said]
        rp = [int((re.search(r'RP=(\d+)', x[2]) or [0, 0])[1]) for x in said]
        if all(20480 <= x < 20600 for x in rp): return seed, 'both out of stack', ''       # endless recursion: how deep it gets may differ
        if at[0] == at[1] and said[0][:2] == said[1][:2]: subprocess.run(['rm', '-r', d]); return seed, 'both stop', ''
        return seed, 'DIFFERENT', 'stops: %s %s' % tuple(at)
    if said[0][:2] == said[1][:2]: subprocess.run(['rm', '-r', d]); return seed, 'same', len(said[0][1])
    k = next((i for i, (x, y) in enumerate(zip(said[0][1], said[1][1])) if x != y), -1)
    return seed, 'DIFFERENT', 'line %d: evaluated %s, compiled %s %s' % (k, said[0][1][k:k + 2], said[1][1][k:k + 2], said[1][2][-200:])


def main():
    a = sys.argv[1:]; compiler = [sys.executable, H + '/reference.py']
    if '--compiler' in a: i = a.index('--compiler'); compiler = shlex.split(a[i + 1]); del a[i:i + 2]
    if len(a) not in (3, 4): sys.exit(__doc__)
    glon, work, n = os.path.abspath(a[0]), os.path.abspath(a[1]), int(a[2]); seed = int(a[3]) if len(a) > 3 else 1; count = {}; shown = 0
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for s, how, more in pool.map(one, [(glon, work, 0, compiler, c, k) for k, c in enumerate(cases())] + [(glon, work, seed + i, compiler, None, 0) for i in range(n)]):
            count[how] = count.get(how, 0) + 1
            if how == 'same': count['lines'] = count.get('lines', 0) + more
            elif how not in ("both stop", "both out of stack", "too large", "slow"):
                shown += 1
                if shown <= 12: print(s or 'a case:', how, more)
    print(', '.join('%s %d' % x for x in sorted(count.items()))); sys.exit(any(x in count for x in ('DIFFERENT', 'refused')))


if __name__ == '__main__': main()
