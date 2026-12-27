#!/usr/bin/env python3
"""fuzz.py GLON WORK N [SEED] [--compiler CMD] -- random programs, evaluated and compiled, must do the same: what they print, what
each call answers, which SIN! it raises, and what the globals hold after it.  GLON is a glon with the file and loop modules (frozen S1's is the
one to believe).  Each program has 3 functions and 30 calls, some of them after a function or + has been given a new meaning.

--compiler CMD: compile with CMD FILE OUT --partial instead of reference.py.

A program is run whole first.  If it then does not get to its end, each of its calls is run again alone, so that one call that stops the
machine does not hide the others.  The last lines count every call: what was compared, and what was not and why.  After each call a
probe looks if compiled code was entered at all (a function puts where to go back to into a cell of its own): calls that were evaluated both
times, and lines that call nothing, did the same but say little about compiled code, and are counted apart."""
import glob, hashlib, os, random, re, shlex, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
NUMBERS = [0, 1, -1, 2, 3, 7, -5, 10, 16, 536870911, 536870912, -536870912, -536870913, 2 ** 40, -2 ** 40, 2 ** 58, -2 ** 58, 2 ** 59 - 1, -2 ** 59, 2 ** 59 - 2, 759250124, 759250125]
SMALL = [0, 1, 2, 3, -1, 5]
OTHER = ['none', "'red", "'green", '"text"', ':f0', '[ 1 2 ]', 'mark', ':+', 'block-at [ green: ] 0', 'block-at [ :red ] 0', "judge [ raise create-sin 'a 'b 3 ]", 'cells', 'grid', 'odds', 'block-at nest 1']
GLOBALS = ['count', 'total', 'app/state', 'mark']
BLOCKS = """cells: [ 3 1 4 1 5 ]
grid: [ [ 1 2 ] [ 3 4 5 ] 7 ]
nest: [ [ 6 7 ] [ 8 9 10 ] ]
odds: [ 1 none red 'green "t" [ 7 ] -5 ]
box: 0
made: reduce [ 4 5 ]
put!: masm 3 [ LIT SCRATCH_C ! LIT SCRATCH_B ! DUP LIT 16 MOD SUB LIT SCRATCH_A ! LIT SCRATCH_C @ LIT SCRATCH_A @ LIT 2 ADD LIT SCRATCH_B @ LIT 16 DIV ADD ! ARITY 0 EXIT ]
trade!: masm 3 [
    LIT SCRATCH_F ! LIT 16 DIV ADD LIT 4 SUB LIT SCRATCH_E ! LIT SCRATCH_E @ @ LIT 0 LIT 1 SUB ZBRANCH never
    LIT SCRATCH_F @ LIT SCRATCH_E @ ! ARITY 1 EXIT
  never: ARITY 1 EXIT ]
first-of: masm 1 [ LIT 4 SUB @ ARITY 1 EXIT ]"""
TEXTS = """text-len: masm 1 [ DUP LIT 16 MOD LIT T_STRING EQ ZBRANCH no LIT T_STRING SUB @ LIT 16 MUL ARITY 1 EXIT no: DROP INT -7 ARITY 1 EXIT ]
text-at: masm 2 [
    LIT 16 DIV LIT SCRATCH_B ! LIT SCRATCH_A ! LIT SCRATCH_A @ LIT 16 MOD LIT T_STRING EQ ZBRANCH no
    LIT SCRATCH_B @ LIT 0 GE LIT SCRATCH_B @ LIT SCRATCH_A @ LIT T_STRING SUB @ LT MUL ZBRANCH no
    LIT SCRATCH_A @ LIT T_STRING SUB LIT 1 ADD LIT SCRATCH_B @ ADD @ LIT 16 MUL ARITY 1 EXIT
  no: INT -8 ARITY 1 EXIT ]
text-is: masm 1 [ ARITY 1 EXIT ]
text-put: masm 2 [
    LIT SCRATCH_B ! LIT SCRATCH_A ! LIT SCRATCH_A @ LIT 16 MOD LIT T_STRING EQ ZBRANCH no LIT SCRATCH_A @ LIT T_STRING SUB @ ZBRANCH no
    LIT SCRATCH_A @ LIT T_STRING SUB LIT 1 ADD DUP @ LIT 1 ADD LIT SCRATCH_C ! LIT SCRATCH_C @ LIT SCRATCH_A ! LIT SCRATCH_D ! LIT SCRATCH_A @ LIT SCRATCH_D @ ! LIT SCRATCH_A @ LIT 16 MUL ARITY 1 EXIT
  no: INT -9 ARITY 1 EXIT ]
text-sum: func [ s ] [ n: 0 loop/range 'i 0 text-len s [ n: + n text-at s i ] n ]
text-twice: func [ k s ] [ + k + text-sum s text-sum s ]
text-kept: func [ s ] [ last: s = last s ]
text-back: func [ s ] [ s ]
part: func [ b i ] [ either < i block-len b [ block-at b i ] [ -6 ] ]"""
WRITTEN = ['[ 3 1 4 ]', '[ 1 none "t" red ]', "[ [ 1 2 ] 'green ]", '[ ]', '[ :+ 5 ]', '[ zork: "a b" ]', '[ a 1 ]', '[ [ x ] 2 ]', '[ return 1 ]']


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
        if self.blocks and r.random() < .3: return self.on_blocks(d)
        if self.texts and r.random() < .15: return self.written(d)
        if x < .33 and self.vars:                               # two values that are often no integers, or a large number written out
            v = r.choice(self.vars); w = r.choice(self.vars + ['mark', 'mark', '536870912', '1152921504606847', '576460752303423487', '-576460752303423488'])
            return '%s %s %s' % (r.choice('+ * < = = /'.split()), v, w)
        if x < .62: return '%s %s %s' % (r.choice('+ - * / + - *'.split()), self.expr(d - 1), self.expr(d - 1))
        if x < .74: return '%s %s %s' % (r.choice('< > <= >= = ='.split()), self.expr(d - 1), self.expr(d - 1))
        if x < .82: return 'either %s [ %s ] [ %s ]' % (self.expr(d - 1), self.body(d - 1, 2), self.body(d - 1, 2))
        if x < .87: return self.assign(d)
        if x < .885: return 'print ' + self.expr(d - 1)
        if x < .893: return 'return ' + self.expr(d - 1)
        if x < .90: return 'raise ' + (self.expr(d - 1) if r.random() < .4 else 'create-sin %s %s %s' % (r.choice(["'mine", "'mine", self.expr(d - 1)]), r.choice(["'made", self.expr(0)]), self.expr(d - 1)))
        if x < .93 and self.loops < 2: return self.loop(d)
        return self.call(d)

    def block(self):
        r = self.r; x = r.random()
        if x < .7 or not self.vars: return r.choice(['cells', 'cells', 'cells', 'grid', 'odds', 'box', 'made', 'block-at grid %d' % r.randrange(3), 'block-at nest %d' % r.randrange(2)])
        return r.choice(self.vars)

    def on_blocks(self, d):
        """put! and trade! do not look where they write, so they get only blocks and places that are sure to be there.  No block gets into itself"""
        r = self.r; x = r.random()
        if x < .5: return 'block-at %s %s' % (self.block(), str(r.randrange(-1, 6)) if r.random() < .6 else self.expr(d - 1))
        if x < .6: return 'block-len ' + self.block()
        if x < .65: return 'first-of ' + r.choice(['cells', 'grid', 'odds', 'made', 'block-at nest 1'])
        if x < .78: return r.choice(['box: ', "set 'box ", self.r.choice(self.locals + self.free) + ': ']) + self.block()
        if x < .82: return '= %s %s' % (self.block(), self.block())
        b, n = r.choice([('cells', 5), ('cells', 5), ('odds', 7), ('block-at nest 0', 2), ('block-at nest 1', 3), ('grid', 3), ('made', 2)])
        v = r.choice(['cells', 'odds', 'made', '9']) if b == 'grid' else r.choice([self.num(), "'blue", 'none', '+ 1 ' + self.expr(d - 1), '* 1 ' + self.expr(d - 1)])
        return '%s %s %d %s' % (r.choice(['put!', 'put!', 'trade!']), b, r.randrange(n), v)

    def written(self, d):
        """Strings and blocks that are written out in the function: the first are new each time, the others always the same, also if they are changed"""
        r = self.r; x = r.random(); t = r.choice(['"text"', '"a  b"', '""', '"x"']); b = r.choice(WRITTEN[:6] if r.random() < .93 else WRITTEN)
        if x < .35: return r.choice(['text-len %s', 'text-at %s 1', 'text-sum %s', 'text-twice 3 %s', 'text-twice %s %%s' % self.expr(0)]) % t
        if x < .38: return r.choice(['text-kept %s', 'text-back %s', 'text-is %s', 'text-put %s', '%s', 'x: %s', '= 1 %s', 'print %s']) % t
        if x < .5: return 'block-at %s %s' % (b, self.expr(0))
        if x < .6: return 'part %s %s' % (b, self.expr(d - 1))
        if x < .7: return '%s: %s' % (r.choice(self.locals), b)
        if x < .8: return 'put! [ 1 2 3 ] %d %s' % (r.randrange(3), r.choice(['7', 'none', '+ 1 ' + self.expr(d - 1)]))
        if x < .9: return 'either = 1 %s [ %s ] [ %s ]' % (self.expr(0), b, r.choice(WRITTEN[:6]))
        return b

    def call(self, d):
        r = self.r; own = self.calls < 2 and self.fuel and not self.loops
        if own and self.others and r.random() < .35:             # one that may call this one back
            self.calls += 1; n, p = r.choice(self.others); return ' '.join([n, '- fuel 1'] + [self.expr(d - 1) for _ in range(p - 1)])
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
        r = self.r; self.name = 'f%d' % i; self.fuel, k = self.heads[i]; self.params = (['fuel'] if self.fuel else []) + ['a', 'b', 'c'][:k]
        self.others = [('f%d' % j, 1 + k) for j, (fuel, k) in enumerate(self.heads) if fuel and j != i]
        self.free = [p for p in self.params if p != 'fuel']; self.locals = ['x', 'y'][:r.randrange(1, 3)]; self.vars = self.params + self.locals; self.uses = set(); self.loops = self.calls = 0
        start = ' '.join('%s: %s' % (v, self.expr(0)) for v in self.locals if r.random() < .85); b = self.body(3, 4)
        if self.fuel: b = 'either <= fuel 0 [ %s ] [ %s ]' % (self.expr(1), b)
        for v in self.locals:                                  # never given a value: the reader would not take it for a local
            if v + ':' not in start + ' ' + b: start += ' either 0 [ %s: 1 ] [ ]' % v
        for v in 'i', 'j':                                      # used but never given a value: the reader knows no such word
            if v in self.vars and "'" + v not in b: b = "loop/range '%s 0 0 [ ] %s" % (v, b)
        self.fns.append((self.name, len(self.params), self.fuel)); return '%s: func [ %s ] [ %s %s ]' % (self.name, ' '.join(self.params), start, b)

    def program(self):
        self.blocks = self.r.random() < .75; self.texts = self.r.random() < .4; self.heads = [(self.r.random() < .5, self.r.randrange(4)) for _ in range(3)]
        self.doers = self.blocks and self.r.random() < .5
        src = '[\n%s\n%s\n%s%s\n]\n' % (BLOCKS + '\n' + TEXTS + '\nlast: 0' if self.texts else BLOCKS, '\n'.join('%s: %s' % (g, "'green" if g == 'mark' else i) for i, g in enumerate(GLOBALS)), '\n'.join(self.function(i) for i in range(3)), self.for_blocks() if self.doers else '')
        calls = []; r = self.r
        for k in range(30):
            if self.doers and r.random() < .3: calls.append('[ put! %s %s :%s none ]' % (r.choice(['cells', 'cells', 'odds', 'block-at nest 0', 'made']), r.randrange(4), r.choice(DOERS + ['f0', 'f1', 'f2', '+', '=', 'put!', 'first-of'])))
            n, p, fuel = r.choice(self.fns); a = [r.choice(OTHER) if r.random() < .2 else str(r.choice(NUMBERS if r.random() < .4 else SMALL)) for _ in range(p)]
            if fuel: a[0] = str(r.randrange(4))
            c = ' '.join([n] + a); x = r.random()
            c = 'invoke :%s' % c if x < .1 else '+ 1 ' + c if x < .2 else 'either 1 [ %s ] [ 0 ]' % c if x < .3 else c
            calls.append('[ judge [ %s ] ]' % c if x < .99 else '[ w: func [ ] [ return %s ] judge [ w ] ]' % c)
            if self.blocks and p and not fuel and r.random() < .06: calls.append('[ w: func [ q ] [ judge [ %s ] ] w 3 ]' % ' '.join([n, '[ + q 1 ]'] + a[1:]))       # a block that belongs to a call
            if k == 20: calls.append(r.choice(['[ keep: :f1 f1: func [%s] [ 5 ] none ]' % ' '.join('abc'[:self.fns[1][1]]), '[ old: :+ +: func [ a b ] [ - a b ] none ]', "[ app/state: [ 1 ] none ]", '[ x: 5 i: 7 none ]',
                                                "[ total: :f0 none ]", '[ none ]', '[ put! cells %d :f0 none ]' % r.randrange(5), '[ put! odds %d :+ none ]' % r.randrange(5), '[ box: cells none ]', '[ cells: 5 none ]']))
            if k % 5 == 4: calls += ['[ %s ]' % g for g in GLOBALS if g != 'total'] + ['[ :total ]'] + ['[ %s ]' % g for g in ('cells', 'grid', 'nest', 'odds', 'made', ':box')]
        return src, calls

    def for_blocks(self):
        """Functions to be put into blocks: compiled code that takes one from there is left for the evaluator, which calls it, whatever it does"""
        call = lambda f: ' '.join([f[0]] + (['2'] if f[2] else []) + ['a'] * (f[1] - f[2])); r = self.r
        return '''
do-none: func [ ] [ set 'count + count 1 count ]
do-one: func [ a ] [ print a * 2 a ]
do-three: func [ a b c ] [ + a - b c ]
do-again: func [ a ] [ judge [ %s ] ]
do-within: func [ a ] [ %s ]
do-raise: func [ a ] [ raise create-sin 'do 'raise a ]
do-change: func [ a ] [ %s a ]
do-put: func [ a ] [ put! cells %d %s none ]
do-word: func [ ] [ 'green ]''' % (call(r.choice(self.fns)), call(r.choice(self.fns)), r.choice(["set '+ func [ a b ] [ - a b ]", "set 'f1 func [%s] [ 5 ]" % ' '.join('abcd'[:self.fns[1][1]]), "set 'either func [ a b c ] [ 7 ]", "set 'count :do-one", "set 'loop/repeat func [ a b ] [ 8 ]"]),
            r.randrange(5), r.choice(['a', ':do-one', ':do-none']))

    def short_names(self, src, calls):
        """In one program of three the globals have the short names that everyone uses, the support code and functions too.  Not
        a block, if functions give that name a number: put! would then write anywhere, and the evaluator itself crash"""
        r = random.Random(self.r.random())
        if r.random() < .67: return src, calls
        old = ['count', 'total', 'mark', 'cells', 'grid', 'nest', 'odds', 'box', 'made']; blocks = 'n p s t ok word unit code slot value'.split()
        new = dict(zip(old[3:], r.sample(blocks, 6))); new.update(zip(old, r.sample('a b c i j k x y'.split() + [n for n in blocks if n not in new.values()], 3)))
        f = lambda t: re.sub(r"(?<![^\s\[\]':])(%s)(?![^\s\[\]:])" % '|'.join(old), lambda m: new[m[1]], t); return f(src), [f(c) for c in calls]


class Leaver(Gen):
    """Programs in which compiled code is left all the time: functions that call themselves and each other, also in the arguments of such calls, and at the
    end take a function from a block and put it into a variable.  Whatever waits then must go on with its own values"""
    def expr(self, d):
        r = self.r; x = r.random()
        if d <= 0 or x < .2: return r.choice(self.vars) if r.random() < .75 else str(r.randrange(-3, 8))
        if x < .5 and self.calls < 5:
            self.calls += 1; n, p, _ = r.choice(self.fns) if r.random() < .4 else (self.name, len(self.params), 1); return ' '.join([n, '- fuel 1'] + [self.expr(d - 1) for _ in range(p - 1)])
        if x < .56: return 'take %d' % r.randrange(3)
        if x < .8: return '%s %s %s' % (r.choice('+-+-*<='), self.expr(d - 1), self.expr(d - 1))
        if x < .88: return 'either %s [ %s ] [ %s ]' % (self.expr(d - 1), self.expr(d - 1), self.expr(d - 1))
        if x < .95: return '%s: %s' % (r.choice(self.vars[1:]), self.expr(d - 1))
        return r.choice(['print ', "set 'count ", 'return ']) + self.expr(d - 1)

    def program(self):
        r = self.r; heads = [('f%d' % i, r.randrange(1, 5), 1) for i in range(3)]; self.fns = heads; out = []
        for self.name, p, _ in heads:
            self.params = ['fuel'] + ['a', 'b', 'c'][:p - 1]; self.vars = self.params + ['y']; self.calls = 0
            out.append('%s: func [ %s ] [ y: %d either <= fuel 0 [ %s take %d ] [ %s ] ]' % (self.name, ' '.join(self.params), r.randrange(9), r.choice(['+ y', '- fuel', '', "set 'count + count"]), r.choice([0, 0, 1, 2]), ' '.join(self.expr(4) for _ in range(r.randrange(1, 3)))))
        src = "[\ncount: 0\nadd: func [ p q ] [ set 'count + count 1 + p q ]\nfs: reduce [ :- 5 :add ]\ntake: func [ i ] [ x: block-at fs i x 9 4 ]\n%s\n]\n" % '\n'.join(out); calls = []
        for i in range(20): n, p, _ = r.choice(heads); calls += ['[ judge [ %s ] ]' % ' '.join([n, str(r.randrange(4))] + [str(r.randrange(-3, 12)) for _ in range(p - 1)]), '[ count ]']
        return src, calls


MASM = re.compile(r'^(\S+): (masm \d \[.*?\])$', re.M | re.S)


def with_library(r, src, calls):
    """The program with its masm words in another file, some of them in a vocabulary: that file, the program without them, and its calls"""
    words = MASM.findall(src); inside = {n for n, _ in words if r.random() < .5}; plain = ['%s: %s' % w for w in words if w[0] not in inside]
    src = MASM.sub('', src); again = '%s: masm 0 [ INT 1 ARITY 1 EXIT ]\n' % words[0][0] if words and words[0][0] not in inside and r.random() < .5 else ''       # of two the later counts
    if inside: f = lambda t: re.sub(r"(?<![^\s\[\]':])(%s)(?![^\s\[\]:])" % '|'.join(map(re.escape, inside)), lambda m: 'lib/' + m[1], t); src, calls = f(src), [f(c) for c in calls]
    return ';; masm words\n[\n%s%s\nvocabulary lib [ %s helper: func [ a ] [ a ] ]\nnone ]\n' % (again, '\n'.join(plain), '\n'.join('%s: %s' % w for w in words if w[0] in inside)), src, calls


def libraries(f):
    """The libraries that a case names in its first line: `;; with NAME.glon ...`, beside it"""
    l = open(f).readline().split(); return [os.path.dirname(f) + '/' + n for n in l[2:]] if l[:2] == [';;', 'with'] else []


def cases():
    """What random programs meet too seldom.  Many calls to a run, but one to a run if it may stop the machine"""
    for f in sorted(glob.glob(H + '/cases/*.txt')):
        l = open(f).read().split('\n')[:-1]; n = 1 if 'return' in f else 20 if 'blocks' in f else 40
        for i in range(0, len(l), n): yield f[:-4] + '.glon', l[i:i + n]
    for f in 'add', 'subtract', 'multiply', 'divide': yield H + '/cases/arithmetic.glon', ['[ judge [ %s %d %d ] ]' % (f, a, b) for a in NUMBERS for b in NUMBERS]
    f = H + '/cases/constants.glon'; names = re.findall(r'^(\S+): func', open(f).read(), re.M)
    for i in range(0, len(names), 7): yield f, ['[ judge [ %s %d ] ]' % (n, a) for n in names[i:i + 7] for a in NUMBERS]


def run(glon, files, limit):
    """How it ends (end, stop, space, slow), the lines it printed, and more: where the machine stopped and what its RP was"""
    d = os.path.dirname(files[-1]); files = [f[len(d) + 1:] if d and os.path.dirname(f) == d else os.path.abspath(f) for f in files]      # Windows allows 32,767 characters
    slow = False
    try: q = subprocess.run([glon, *files], capture_output=True, encoding='latin-1', timeout=limit, cwd=d or None); out, err = q.stdout, q.stderr
    except subprocess.TimeoutExpired as e: slow = True; out, err = e.stdout or '', ''; out = out if isinstance(out, str) else out.decode('latin-1')      # text on Windows, bytes elsewhere
    out, err = out.replace('\r\n', '\n'), err.replace('\r\n', '\n')
    out, err = (re.sub(r'(SIN! escape \w+) \d+', r'\1 #', x) for x in (out, err))        # the number of a function's place in all that is loaded
    lines = re.sub(r'#\[word \d+\]|(?<=\[ 1536 )\d+(?= 0 0 0)', '#', out).split('\n')        # the numbers symbols have inside
    if 'bad opcode' in err and 'return-stack overflow' in err: err = 'glon: a masm word ran without its arguments: ** halted IP=0 SP=0 RP=0'      # and wrote anywhere
    if slow: return 'slow', lines[:-1], ''
    if q.returncode < 0 or q.returncode > 255: return 'crash', [], '', 0                # the program itself crashed: a function took more arguments than its block has
    if 'code space exhausted' in err: return 'space', lines, ''
    if 'halted' in err:
        m = re.search(r'IP=(\d+) SP=(\d+) RP=(\d+)', err)
        if not m: return 'stop', lines, err, 0
        ip, sp, rp = map(int, m.groups())
        return 'stop', lines, 'IP=%d %s' % (ip, err.split('glon: ')[-1]), rp
    return 'end', lines + [str(q.returncode)], re.sub(r'.*?glon: ', '', err, flags=re.S) if q.returncode else ''


def low(line):
    """S1's PRINT gives a C long, which has 32 bits on Windows: there only the low half of a number is printed"""
    return str((int(line) + 2 ** 31) % 2 ** 32 - 2 ** 31) if re.fullmatch(r'-?\d+', line) else line


def keep_sum(name, *runs):
    """For comparing machines: with SUMS=DIR, a file for each program says what both its runs did, as a hash, or that one took too long"""
    if os.environ.get('SUMS'): open('%s/%s' % (os.environ['SUMS'], name), 'w').write('slow' if any(r[0] == 'slow' for r in runs) else hashlib.sha256(repr([(r[0], [low(l) for l in r[1]], re.sub(r'\S+[/\\](?=\w+\.glon)', '', r[2])) for r in runs]).encode()).hexdigest())


def judge(a, b):
    """What two runs say together.  How deep endless recursion gets, and how far an endless loop, may differ"""
    if b[0] == 'space': return 'space'
    if 'slow' in (a[0], b[0]):
        n = min(len(a[1]), len(b[1])); short = a[1] if len(a[1]) <= len(b[1]) else b[1]
        if a[1][:n] != b[1][:n]: return 'DIFFERENT'
        return 'neither ends' if a[0] == b[0] else 'one too slow'
    if a[0] == b[0] == 'stop' and a[2] == b[2] and min(a[3], b[3]) < 20600: return 'both out of stack'      # stopped by the same check
    if a[:3] == b[:3]: return 'same' if a[0] == 'end' else 'both crash' if a[0] == 'crash' else 'both stop'
    return 'DIFFERENT'


DOERS = ['do-none', 'do-one', 'do-three', 'do-again', 'do-within', 'do-raise', 'do-change', 'do-put', 'do-word']
RAN, NOT = 'compiled-code-ran', 'it-did-not'


def probe(masm):
    """Was a compiled function entered since it last looked?  It must do without +, which may have another meaning"""
    at = [(n, 5 + len(k.split()) + int(size) - 1) for n, size, k in re.findall(r'^(\S+)\.entry: g2m/entry \S+ (\d+) \[(.*?)\]', masm, re.M)]
    return '[ %s probe: func [ ] [ probe-n: 0 %s either probe-n [ \'%s ] [ \'%s ] ] none ]\n' % (' '.join('probe/%d: + %d g2m/at %s.entry' % (i, k, n) for i, (n, k) in enumerate(at)),
        ' '.join('either g2m/number-at probe/%d [ probe-n: 1 ] [ none ] g2m/put-number probe/%d 0' % (i, i) for i in range(len(at))), RAN, NOT)


# with this loaded, memory is collected at every moment when compiled code has given over to the evaluator: while an error is made, and when code is left.  What the
# stacks then hold must be values
COLLECT = '''[ collect/now: masm 0 [ CALL collect ARITY 0 EXIT ]
collect/and: func [ collect/x ] [ collect/now :collect/x ]
g2m/put-block :g2m/raise 20 [ raise create-sin collect/and g2m/sin-type collect/and g2m/sin-id collect/and g2m/sin-arg ]
g2m/put-block :g2m/throw 43 [ g2m/w.raise g2m/w.create-sin collect/and g2m/arg 3 collect/and g2m/arg 3 collect/and g2m/arg 3 ]
g2m/put-block :g2m/throw 50 [ g2m/w.raise collect/and g2m/arg 3 ]
g2m/put-block :g2m/leave 241 [ collect/now g2m/up g2m/left ]
none ]
'''


def one(a):
    """The program's own verdict, and one for each call"""
    glon, work, seed, compiler, only, k = a; r = random.Random(seed); g = (Leaver if seed % 4 == 3 else Gen)(r); src, calls = g.short_names(*g.program()) if seed else (open(only[0]).read(), only[1]); d = '%s/%d%s' % (work, seed, '' if seed else '-%d' % k); os.makedirs(d, exist_ok=True)
    def w(n, t): open(d + '/' + n, 'w', newline='\n').write(t); return d + '/' + n
    libs = [] if seed else libraries(only[0])
    if seed and seed % 5 == 0: t, src, calls = with_library(r, src, calls); libs = [w('lib.glon', t)]
    texts = calls; s = w('src.glon', src); c = [w('c%02d.glon' % i, x + '\n') for i, x in enumerate(calls)]
    p = subprocess.run([*compiler, s, d + '/masm.glon', '--partial', *(x for l in libs for x in ('--with', l))], capture_output=True, text=True); n = re.search(r'(\d+) of (\d+) functions compiled', p.stdout)
    if not n: return seed, 'refused' if p.returncode == 1 else 'DIFFERENT', {'refused': len(c)}, p.stdout[-300:] + p.stderr[-300:], (0, 3)
    more = [w('collect.glon', COLLECT)] if seed % 3 == 1 or not seed else []; before = [*libs, s, H + '/support.glon', H + '/link.glon', *more, d + '/masm.glon']; n = int(n[1]), int(n[2]); own = 1 + len(libs); skip = own + 2
    before.append(w('probe.glon', probe(open(d + '/masm.glon').read()))); look = w('look.glon', '[ probe ]\n')

    def both(cs, limit):
        x, y = run(glon, [*libs, s, *cs], limit), run(glon, [*before, *(f for c in cs for f in (c, look))], limit)
        ran = [l == RAN for l in y[1] if l in (RAN, NOT)]; y = (y[0], [l for l in y[1] if l not in (RAN, NOT)], *y[2:])
        return (x[0], x[1][own:], *x[2:]), (y[0], y[1][skip:], *y[2:]), ran
    x, y, ran = both(c, 5 if seed else 20); how = judge(x, y); keep_sum('%d-%d' % (seed, k), x, y)
    if 'parse error' in x[2] and x[2] == y[2]: shutil.rmtree(d); return seed, 'the reader refuses it', {'the reader refuses the program': len(c)}, '', n
    if how == 'DIFFERENT':
        k = next((i for i, (u, v) in enumerate(zip(x[1], y[1])) if u != v), -1)
        return seed, how, {how: 1}, 'line %d: evaluated %s %s, compiled %s %s' % (k, (x[0], *x[2:]), x[1][k:k + 2], (y[0], *y[2:]), y[1][k:k + 2]), n
    why = ''

    def kind(i, v, ran): return v if v != 'same' else 'same, compiled' if ran else 'same, evaluated both times' if re.search(r'(?<![\w/:])f\d+(?!\w)', texts[i]) or not seed else 'same, no call'
    calls = {}
    for i in range(len(c)): v = kind(i, how, i < len(ran) and ran[i]); calls[v] = calls.get(v, 0) + 1
    if how not in ('same', 'space') and len(c) > 1:
        calls = {}
        for i, f in enumerate(c):
            x, y, ran = both([f], 2); v = judge(x, y); z = kind(i, v, ran[:1] == [True]); calls[z] = calls.get(z, 0) + 1
            if v == 'DIFFERENT': how = v; why = 'call %d alone: evaluated %s %s, compiled %s %s' % (i, (x[0], *x[2:]), x[1][-3:], (y[0], *y[2:]), y[1][-3:])
    if how != 'DIFFERENT': shutil.rmtree(d)
    return seed, how, calls, why, n


def main():
    a = sys.argv[1:]; compiler = [sys.executable, H + '/reference.py']
    if '--compiler' in a: i = a.index('--compiler'); compiler = shlex.split(a[i + 1]); del a[i:i + 2]
    if len(a) not in (3, 4): sys.exit(__doc__)
    glon, work, n = os.path.abspath(a[0]), os.path.abspath(a[1]), int(a[2]); seed = int(a[3]) if len(a) > 3 else 1; count, calls = {}, {}; shown = done = of = 0
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for s, how, c, more, (x, y) in pool.map(one, [(glon, work, 0, compiler, c, k) for k, c in enumerate(cases())] + [(glon, work, seed + i, compiler, None, 0) for i in range(n)]):
            count[how] = count.get(how, 0) + 1; done += x; of += y
            for k in c: calls[k] = calls.get(k, 0) + c[k]
            if how == 'DIFFERENT':
                shown += 1
                if shown <= 5: print(s, how, more, flush=True)
    say = lambda c: '; '.join('%s %d' % x for x in sorted(c.items(), key=lambda x: -x[1]))
    print('functions compiled: %d of %d' % (done, of)); print('calls: ' + say(calls)); print('programs: ' + say(count))
    # two programs that both do nothing are the same too
    if 'DIFFERENT' not in count and (not done or not calls.get('same, compiled')): sys.exit('nothing was compared: no compiled function was compiled and called')
    sys.exit('DIFFERENT' in count)


if __name__ == '__main__': main()
