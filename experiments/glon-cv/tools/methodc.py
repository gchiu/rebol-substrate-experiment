#!/usr/bin/env python3
"""methodc.py -- compile algorithm routines in the notation (*.method) to Glon source.

    methodc.py FILE.method... > FILE.glon    (read as one file)
    --plain=NAME,NAME|all   these routines as ordinary Glon functions, the
                            rest as masm words
    --checked               plain routines check every index (for testing)
    --as=OLD:NEW            rename the prefix of every routine
    --sizes                 print what each routine takes, not Glon

Intent (view/glon/intent.glon) is a GUI dialect and has no algorithm form.
This experiment gives it one: a REBOL-style block notation for integer loops
over matrices, compiled ahead of time to Glon source: a `masm` word (fast,
takes permanent code cells) or a Glon function (slow, takes none).  NOTATION.md
is the definition: grammar, meaning, and what each target may do differently.
Nothing here touches S1, the runtime or the host, and the compiler is not
needed at run time.
"""
import re, sys

T_STRING = 12           # a string's tag (r0_s1.h; contract_test.c checks it)
GUARD = 1024            # zero cells before and after a matrix's elements
INT_MAX = 2 ** 59 - 1   # Glon's native INT range (GLON-ALPHA-LAWS.md 1)
INT_MIN = -2 ** 59
CTX_CAP = 16            # bindings a Glon function's context holds
MAX_TOKENS, MAX_LABELS, MAX_REFS = 511, 64, 128     # one masm block
# Variables of a masm word live in fixed cells: the library scratch cells
# A/B/C/F (never D/E), then the M1 library's S0..S8, which it uses only inside
# its own words.  A routine never allocates, yields or calls Glon, so nothing
# else runs while they are in use.
REGS = ['SCRATCH_A', 'SCRATCH_B', 'SCRATCH_C', 'SCRATCH_F'] + ['M1_S%d' % i for i in range(9)]
COMPARE = {'=': 'EQ', '<>': 'NE', '<': 'LT', '>': 'GT', '<=': 'LE', '>=': 'GE'}
INVERSE = {'=': 'NE', '<>': 'EQ', '<': 'GE', '>': 'LE', '<=': 'GT', '>=': 'LT'}
OPS = dict(COMPARE, **{'+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV', '//': 'MOD'})
LOGIC = ('and', 'or')
COST = {'DUP': 1, 'DROP': 1, '@': 1, '!': 1}         # cells; every other instruction takes 2
WITH_OPERAND = ('LIT', 'ARITY', 'ZBRANCH')
# masm's BRANCH is 5 cells and 3 steps; a branch on a 0 is 4 and 2.  Its EXIT is
# 17 cells; the same return written out is 15 (M[RP] is the return address).
JUMP = 'LIT 0 ZBRANCH '
EXIT = 'LIT REG_RP @ DUP LIT 1 ADD LIT REG_RP ! @ LIT REG_IP !'
KEYWORDS = {'routine', 'while', 'if', 'either', 'return', 'and', 'or'}
NAME = re.compile(r"[A-Za-z][A-Za-z0-9?!-]*\Z")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9?!/-]*\Z")


class Bad(Exception):
    pass


# ---- the reader and the grammar ----------------------------------------------
def tokens(src):
    out, end = [], 0
    for m in re.finditer(r'\s+|;[^\n]*|"[^"]*"|[\[\]()]|[^\s\[\]()";]+', src):
        if m.start() != end:
            raise Bad('unreadable text at %r' % src[end:end + 20])
        end = m.end()
        t = m.group()
        if t[0] != ';' and not t.isspace():
            out.append(t)
    if end != len(src):
        raise Bad('unreadable text at %r' % src[end:end + 20])
    return out


class Reader:
    """One source file to a list of routines.  An expression is a tuple:
    int N | var NAME | cell M INDEX | op SYMBOL A B | and A B | or A B |
    call NAME ARGS; a statement: set NAME E | put M INDEX E | while C BODY |
    if C THEN ELSE | return E."""
    def __init__(self, src):
        self.t, self.i, self.routines, self.name = tokens(src), 0, {}, '(top level)'

    def bad(self, why):
        raise Bad('%s: %s' % (self.name, why))

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def next(self, want=None):
        t = self.peek()
        if t is None or (want and t != want):
            self.bad('expected %s, got %s' % (want or 'more', t or 'the end'))
        self.i += 1
        return t

    def program(self):
        while self.peek():
            self.next('routine')
            self.name = self.next()
            if not WORD.match(self.name) or self.name in self.routines:
                self.bad('not a new routine name')
            doc = self.next()
            if doc[0] != '"':
                self.bad('needs a description string')
            self.params, self.kind = [], {}
            self.next('[')
            while self.peek() != ']':
                p = self.next()
                if not NAME.match(p) or p in KEYWORDS or p in self.kind:
                    self.bad('%s is not a new parameter name' % p)
                self.params.append(p)
                self.kind[p] = 'int'
                if self.peek() == '[':
                    self.next()
                    self.kind[p] = self.next()
                    self.next(']')
                    if self.kind[p] not in ('matrix!', 'string!'):
                        self.bad('%s: unknown type %s' % (p, self.kind[p]))
            self.next(']')
            self.vars = []
            body = self.block()
            r = Routine(self.name, doc[1:-1], self.params, self.kind, self.vars, body)
            Flow(r)
            self.routines[self.name] = r
        return list(self.routines.values())

    def block(self):
        self.next('[')
        out = []
        while self.peek() != ']':
            out.append(self.statement())
        self.next()
        return out

    def cell(self, t):
        """m/:i  m/:i:  m/:( expr ), after its first token; (matrix, index)"""
        m, i = t.split('/:', 1)
        if self.kind.get(m) not in ('matrix!', 'string!'):
            self.bad('%s is not a matrix or string parameter' % m)
        if i:
            return m, self.atom(i)
        self.next('(')
        e = self.expression(')')
        return m, e

    def statement(self):
        t = self.next()
        if t == 'while':
            self.next('[')
            c = self.expression(']')
            return 'while', c, self.block()
        if t in ('if', 'either'):
            c = self.expression('[')
            self.i -= 1
            a = self.block()
            return 'if', c, a, self.block() if t == 'either' else None
        if t == 'return':
            return 'return', self.expression()
        if '/:' in t and t.endswith(':'):       # m/:i: e   m/:( e ): e
            m, i = self.cell(t if t.endswith('/:') else t[:-1])
            if t.endswith('/:'):
                self.next(':')
            if self.kind[m] == 'string!':
                self.bad('%s is a string: it cannot be written' % m)
            return 'put', m, i, self.expression()
        if t.endswith(':') and NAME.match(t[:-1]) and t[:-1] not in KEYWORDS:
            v = t[:-1]
            if self.kind.get(v, 'int') != 'int':
                self.bad('%s is a %s: it cannot be set' % (v, self.kind[v]))
            e = self.expression()
            if v not in self.kind and v not in self.vars:
                self.vars.append(v)
            return 'set', v, e
        self.bad('not a statement: %s' % t)

    def atom(self, t):
        if re.fullmatch(r'-?\d+', t):
            if not INT_MIN <= int(t) <= INT_MAX:
                self.bad('%s is outside the integer range' % t)
            return 'int', int(t)
        if not NAME.match(t) or t in KEYWORDS:
            self.bad('not a value: %s' % t)
        if self.kind.get(t, 'int') != 'int':
            self.bad('%s is a %s, not an integer' % (t, self.kind[t]))
        return 'var', t

    def operand(self):
        t = self.next()
        if t == '(':
            return self.expression(')')
        if '/:' in t:
            return ('cell',) + self.cell(t)
        if t in self.routines:
            f, args = self.routines[t], []
            for p in f.params:
                if f.kind[p] == 'int':
                    args.append(self.operand())
                else:
                    a = self.next()
                    if self.kind.get(a) != f.kind[p]:
                        self.bad('%s: %s must be a %s parameter' % (t, a, f.kind[p]))
                    args.append(('var', a))
            return 'call', t, tuple(args)
        return self.atom(t)

    def expression(self, close=None):
        a = self.operand()
        while self.peek() in OPS or self.peek() in LOGIC:
            op = self.next()
            b = self.operand()
            if op in LOGIC:
                for x in (a, b):
                    if not logical(x):
                        self.bad('%s takes comparisons, not integers' % op)
                a = (op, a, b)
            else:
                a = ('op', op, a, b)
        if close:
            self.next(close)
        return a


def logical(e):
    return e[0] in LOGIC or (e[0] == 'op' and e[1] in COMPARE)


class Routine:
    def __init__(self, name, doc, params, kind, vars, body):
        self.name, self.doc, self.params, self.kind, self.vars, self.body = name, doc, params, kind, vars, body


class Flow:
    """Every variable is set on every path before it is read, and no statement
    follows a return: the two targets differ on anything else."""
    def __init__(self, r):
        self.r = r
        self.block(r.body, frozenset(p for p in r.params))

    def bad(self, why):
        raise Bad('%s: %s' % (self.r.name, why))

    def block(self, body, known):
        for s in body:
            if known is None:
                self.bad('a statement follows a return')
            if s[0] == 'set':
                self.expr(s[2], known)
                known |= {s[1]}
            elif s[0] == 'put':
                self.expr(s[2], known)
                self.expr(s[3], known)
            elif s[0] == 'return':
                self.expr(s[1], known)
                known = None
            elif s[0] == 'while':
                self.expr(s[1], known)
                self.block(s[2], known)
            else:
                self.expr(s[1], known)
                a = self.block(s[2], known)
                b = self.block(s[3], known) if s[3] is not None else known
                known = b if a is None else a if b is None else a & b
        return known

    def expr(self, e, known):
        if e[0] == 'var' and e[1] not in known:
            self.bad('%s may be read before it is set' % e[1])
        for x in e[1:]:
            if type(x) is tuple:
                for y in (x if e[0] == 'call' else (x,)):
                    self.expr(y, known)


def falls_through(body):
    if not body:
        return True
    s = body[-1]
    return not (s[0] == 'return' or
                (s[0] == 'if' and s[3] is not None and not falls_through(s[2]) and not falls_through(s[3])))


# ---- target 1: a masm word -----------------------------------------------------
class Masm:
    def __init__(self, r):
        self.r, self.code, self.n, self.depth, self.deepest = r, [], 0, len(r.params), 0
        names = r.params + r.vars
        if len(names) > len(REGS):
            raise Bad('%s: %d variables, and a masm word has room for %d' % (r.name, len(names), len(REGS)))
        self.reg = dict(zip(names, REGS))
        for p in reversed(r.params):
            if r.kind[p] == 'int':
                self.emit('LIT 16 DIV')
            else:
                self.emit('LIT %d ADD' % (1 + (GUARD if r.kind[p] == 'matrix!' else 0) - T_STRING))
            self.emit('LIT %s !' % self.reg[p])
        self.end = self.label()
        self.stmts(r.body)
        if falls_through(r.body):
            self.emit('LIT 0')
        elif self.code[-4:] == (JUMP + self.end).split():
            del self.code[-4:]                  # the last return falls through
        if self.end in self.code:
            self.mark(self.end)
        self.depth = 1
        if self.code[-2:] == ['LIT', '0']:      # only 0 is ever answered
            self.emit('ARITY 1 ' + EXIT)
        else:
            self.emit('LIT 16 MUL ARITY 1 ' + EXIT)
        self.peephole()
        labels = sum(x.endswith(':') for x in self.code)
        refs = self.code.count('ZBRANCH')
        if len(self.code) > MAX_TOKENS or labels > MAX_LABELS or refs > MAX_REFS:
            raise Bad('%s: too large for one masm block (%d/%d tokens, %d/%d labels, %d/%d references)'
                      % (r.name, len(self.code), MAX_TOKENS, labels, MAX_LABELS, refs, MAX_REFS))

    def peephole(self):
        used = {self.code[k + 1] for k, x in enumerate(self.code) if x == 'ZBRANCH'}
        self.code = [x for x in self.code if not x.endswith(':') or x[:-1] in used]
        c, i = self.code, 0
        while i + 6 <= len(c):                  # read just after set: keep a copy
            if c[i:i + 3] == ['LIT', '2', 'MUL']:
                c[i:i + 3] = ['DUP', 'ADD']
            if c[i] == 'LIT' and c[i + 2] == '!' and c[i + 3:i + 6] == ['LIT', c[i + 1], '@']:
                c[i:i + 6] = ['DUP'] + c[i:i + 3]
            i += 1

    def emit(self, s):
        """instructions, following the data stack's depth"""
        t = s.split()
        i = 0
        while i < len(t):
            op = t[i]
            self.depth += {'LIT': 1, 'ARITY': 1, 'DUP': 1, '@': 0, '!': -2}.get(op, -1)
            self.deepest = max(self.deepest, self.depth)
            i += 2 if op in WITH_OPERAND else 1
        self.code += t

    def label(self):
        self.n += 1
        return 'L%d' % self.n

    def mark(self, l):
        self.code.append(l + ':')

    def address(self, m, i):
        # the index first: it is often a variable just set, a copy of which is
        # still on the stack (peephole)
        if i != ('int', 0):
            self.expr(i)
        self.emit('LIT %s @' % self.reg[m])
        if i != ('int', 0):
            self.emit('ADD')

    def expr(self, e):
        k = e[0]
        if k == 'int':
            self.emit('LIT %d' % e[1])
        elif k == 'var':
            self.emit('LIT %s @' % self.reg[e[1]])
        elif k == 'cell':
            self.address(e[1], e[2])
            self.emit('@')
        elif k == 'op':
            self.expr(e[2])
            self.expr(e[3])
            self.emit(OPS[e[1]])
        elif k == 'call':
            raise Bad('%s: calls %s, and a masm word cannot call another: use --plain' % (self.r.name, e[1]))
        else:                                   # both sides are comparisons, 0 or 1
            self.expr(e[1])
            self.expr(e[2])
            self.emit({'and': 'MUL', 'or': 'ADD'}[k])
            if k == 'or':
                self.emit('LIT 0 NE')

    def test(self, e, to, when):
        """jump to a label when e is false (when = False) or true.  The right
        side of `and` and `or` is not worked out when the left one decides."""
        if e[0] in LOGIC:
            if (e[0] == 'or') == when:          # either side alone decides
                self.test(e[1], to, when)
                self.test(e[2], to, when)
            else:
                past = self.label()
                self.test(e[1], past, not when)
                self.test(e[2], to, when)
                self.mark(past)
        elif when and e[0] == 'op' and e[1] in COMPARE:
            self.expr(e[2])
            self.expr(e[3])
            self.emit(INVERSE[e[1]] + ' ZBRANCH ' + to)
        else:
            self.expr(e)
            self.emit('LIT 0 EQ ZBRANCH ' + to if when else 'ZBRANCH ' + to)

    @staticmethod
    def starts(before, c):
        """does the loop's first test hold, by the constants set just before it?"""
        known = {}
        for s in reversed(before):
            if s[0] != 'set' or s[1] in known:
                break
            if s[2][0] == 'int':
                known[s[1]] = s[2][1]
            else:
                known[s[1]] = None
        value = lambda e: e[1] if e[0] == 'int' else known.get(e[1]) if e[0] == 'var' else None
        if c[0] != 'op' or c[1] not in COMPARE:
            return False
        a, b = value(c[2]), value(c[3])
        return a is not None and b is not None and {
            '=': a == b, '<>': a != b, '<': a < b, '>': a > b, '<=': a <= b, '>=': a >= b}[c[1]]

    def stmts(self, body):
        for n, s in enumerate(body):
            if s[0] == 'set':
                self.expr(s[2])
                self.emit('LIT %s !' % self.reg[s[1]])
            elif s[0] == 'put':
                self.expr(s[3])
                self.address(s[1], s[2])
                self.emit('!')
            elif s[0] == 'return':
                self.expr(s[1])
                self.emit(JUMP + self.end)
                self.depth -= 1
            elif s[0] == 'while':               # the test is at the bottom: one jump a round
                top, test = self.label(), self.label()
                if not self.starts(body[:n], s[1]):
                    self.emit(JUMP + test)
                self.mark(top)
                self.stmts(s[2])
                self.mark(test)
                self.test(s[1], top, True)
            else:
                no = self.label()
                self.test(s[1], no, False)
                self.stmts(s[2])
                if s[3] is not None:
                    out = self.label()
                    if falls_through(s[2]):
                        self.emit(JUMP + out)
                    self.mark(no)
                    self.stmts(s[3])
                    no = out
                self.mark(no)

    def cells(self):
        n, i = 0, 0
        while i < len(self.code):
            c = self.code[i]
            if not c.endswith(':'):
                n += COST.get(c, 2)
                i += c in WITH_OPERAND
            i += 1
        return n

    def glon(self):
        out, line, i = [], '   ', 0
        while i < len(self.code):
            c = self.code[i]
            if c.endswith(':'):
                out += [line, '  ' + c]
                line = '   '
                i += 1
                continue
            k = 2 if c in WITH_OPERAND else 1
            w = ' '.join(self.code[i:i + k])
            if len(line) + len(w) > 90:
                out.append(line)
                line = '   '
            line += ' ' + w
            i += k
        out.append(line)
        return ';; %s\n;; ( %s ), %d code cells\n%s: masm %d [\n%s\n]\n' % (
            self.r.doc, ' '.join(self.r.params), self.cells(), self.r.name, len(self.r.params),
            '\n'.join(l for l in out if l.strip()))


# ---- target 2: a Glon function ---------------------------------------------------
class Plain:
    """A loop is loop/until (demo/shop/list.glon) over a closure.  A variable x
    is the local x~, made at the top of the function: a set-word would assign a
    global of the same name, or make a new local each time round a loop."""
    def __init__(self, r, checked=False):
        self.r, self.checked, self.early, self.code = r, checked, False, []
        text = self.seq(r.body, 1)
        fixed = ['answer~'] + ['done~'] * self.early
        if len(r.params + r.vars + fixed) > CTX_CAP:
            raise Bad('%s: %d names, and a Glon function has room for %d'
                      % (r.name, len(r.params + r.vars + fixed), CTX_CAP))
        self.text = ''.join('    %s: 0\n' % v for v in fixed + [v + '~' for v in r.vars]) + text + '    answer~\n'

    def var(self, v):
        return v if v in self.r.params else v + '~'

    def expr(self, e):
        k = e[0]
        if k == 'int':
            return str(e[1])
        if k == 'var':
            return self.var(e[1])
        if k == 'cell':
            guard = self.r.kind[e[1]] == 'matrix!'
            if self.checked:
                return 'matrix/at? %s %d %s' % (e[1], GUARD if guard else 0, self.expr(e[2]))
            return 's/raw-at %s %s%s' % (e[1], '+ %d ' % GUARD if guard else '', self.expr(e[2]))
        if k == 'call':
            return ' '.join([e[1]] + [self.expr(a) for a in e[2]])
        if k == 'op':
            a, b = self.expr(e[2]), self.expr(e[3])
            if e[1] == '//':                    # Glon has no remainder word
                if "'call'" in repr(e[2:]):     # it would be called twice
                    raise Bad('%s: a call beside //: set a variable to it first' % self.r.name)
                return '- %s * / %s %s %s' % (a, a, b, b)
            return '= 0 = %s %s' % (a, b) if e[1] == '<>' else '%s %s %s' % (e[1], a, b)
        a, b = self.expr(e[1]), self.expr(e[2])
        return '* %s %s' % (a, b) if k == 'and' else '> + %s %s 0' % (a, b)

    @staticmethod
    def returns(x):
        return isinstance(x, (tuple, list)) and ((len(x) > 0 and x[0] == 'return') or any(Plain.returns(y) for y in x))

    def seq(self, body, d):
        pad, out = '    ' * d, ''
        for n, s in enumerate(body):
            if s[0] == 'set':
                out += '%s%s: %s\n' % (pad, self.var(s[1]), self.expr(s[2]))
            elif s[0] == 'put':
                out += '%s%s %s %s %s\n' % (pad, 'matrix/set?' if self.checked else 'matrix/poke', s[1],
                                            self.expr(s[2]), self.expr(s[3]))
            elif s[0] == 'return':
                out += '%sanswer~: %s\n' % (pad, self.expr(s[1]))
                if d > 1:
                    self.early = True
                    out += pad + 'done~: 1\n'
            elif s[0] == 'while':
                c = self.expr(s[1])
                if self.returns(s[2]):
                    c = 'either done~ [ 0 ] [ %s ]' % c
                out += '%sloop/until func [] [\n%s    either %s [\n%s%s        0\n%s    ] [ 1 ]\n%s]\n' % (
                    pad, pad, c, self.seq(s[2], d + 2), pad, pad, pad)
            else:
                a = self.seq(s[2], d + 1)
                b = ' ' if s[3] is None else '\n%s%s    ' % (self.seq(s[3], d + 1), pad)
                out += '%seither %s [\n%s%s    0\n%s] [%s0 ]\n' % (pad, self.expr(s[1]), a, pad, pad, b)
            if s[0] != 'return' and self.returns(s) and n + 1 < len(body):
                self.early = True
                return out + '%seither done~ [ 0 ] [\n%s%s    0\n%s]\n' % (pad, self.seq(body[n + 1:], d + 1), pad, pad)
        return out

    def cells(self):
        return 0

    def glon(self):
        return ';; %s\n%s: func [%s] [\n%s]\n' % (self.r.doc, self.r.name, ' '.join(self.r.params), self.text)


# the one store a Glon function needs: ( matrix i v -- ), unchecked
POKE = """;; matrix/poke m i v: element i of matrix m is v; unchecked.  %d code cells
matrix/poke: masm 3 [
    LIT 16 DIV LIT SCRATCH_A ! LIT 16 DIV ADD LIT %d ADD LIT SCRATCH_B !
    LIT SCRATCH_A @ LIT SCRATCH_B @ ! ARITY 0 EXIT
]
"""
POKE_CELLS = 46
CHECKED = """;; checked reads and stores: base is the element 0's place in the string; an
;; index may reach into the zero cells around a matrix, but not past them, and a
;; store must be inside the matrix
matrix/at?: func [m base i] [
    either either >= + base i 0 [ < + base i s/length m ] [ 0 ] [ s/raw-at m + base i ] [
        raise create-sin 'range 'matrix/at? i
    ]
]
matrix/set?: func [m i v] [
    either either >= i 0 [ < i - s/length m %d ] [ 0 ] [ matrix/poke m i v ] [
        raise create-sin 'range 'matrix/set? i
    ]
]
""" % (2 * GUARD)


def writes(r):
    def look(x):
        return isinstance(x, (tuple, list)) and ((len(x) > 0 and x[0] == 'put') or any(look(y) for y in x))
    return look(r.body)


def compile_source(src, plain=(), checked=False):
    """the routines, compiled, and the helpers they need as (name, cells, Glon)"""
    routines, out = Reader(src).program(), []
    for p in plain:
        if p != 'all' and p not in [r.name for r in routines]:
            raise Bad('--plain: no routine %s' % p)
    for r in routines:
        out.append(Plain(r, checked) if r.name in plain or 'all' in plain else Masm(r))
    helpers = []
    if checked or any(isinstance(c, Plain) and writes(c.r) for c in out):
        helpers.append(('matrix/poke', POKE_CELLS, POKE % (POKE_CELLS, GUARD + 1 - T_STRING)))
    if checked:
        helpers.append(('matrix/at?, matrix/set?', 0, CHECKED))
    return out, helpers


def main(a):
    opt = lambda k: [n for x in a if x.startswith('--%s=' % k) for n in x.split('=', 1)[1].split(',')]
    paths = [x for x in a if not x.startswith('--')]
    if not paths:
        sys.exit(__doc__)
    src = '\n'.join(open(p).read() for p in paths)
    for r in opt('as'):
        old, new = r.split(':')
        src = re.sub(r'(?<![\w/"-])%s(?=[\w-])' % re.escape(old), new, src)
    try:
        out, helpers = compile_source(src, opt('plain'), '--checked' in a)
    except Bad as e:
        sys.exit('methodc: ' + str(e))
    if '--sizes' in a:
        for c in out:
            print('%5d  %-16s %s' % (c.cells(), c.r.name, 'masm, %d tokens, data stack at most %d'
                                     % (len(c.code), c.deepest) if isinstance(c, Masm) else 'Glon'))
        for n, k, _ in helpers:
            print('%5d  %-16s helper' % (k, n))
        print('%5d  total' % (sum(c.cells() for c in out) + sum(k for _, k, _ in helpers)))
    else:
        print(';; GENERATED by tools/methodc.py from %s: do not edit\n[' % ' and '.join(p.split('/')[-1] for p in paths))
        print('cv/guard: %d\n' % GUARD)
        print('\n'.join([h for _, _, h in helpers] + [c.glon() for c in out]) + ']')


if __name__ == '__main__':
    main(sys.argv[1:])
