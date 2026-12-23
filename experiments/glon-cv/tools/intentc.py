#!/usr/bin/env python3
"""intentc.py -- compile Intent algorithm routines (*.intent) to Glon source.

    intentc.py routines.intent > routines.glon
    intentc.py --sizes routines.intent      emitted S1 code cells per routine
    intentc.py --plain=NAME,NAME ...        these routines (or `all`) as
                                            ordinary Glon functions

Intent (view/glon/intent.glon) is a GUI dialect and has no algorithm form.
This experiment gives it one: a REBOL-style block notation for bounded
integer loops over matrices, compiled ahead of time to Glon source: one
`masm` word per routine (fast, but it takes permanent code cells) or, for the
routines named by --plain, an ordinary Glon function (slow, no code cells).
Nothing here touches S1, the runtime or the host, and the compiler is not
needed at run time.

    routine NAME "doc" [ mat [matrix!] w h ] [ statements ]

  statements   x: expr      m/:i: expr      return expr
               while [cond] [..]   if cond [..]   either cond [..] [..]
  expressions  + - * / and the comparisons = <> < > <= >= , `and`, `or`:
               infix, strictly LEFT TO RIGHT with no precedence, as in Red,
               so that RedCV's index arithmetic keeps its meaning; ( ) group.
               m/:i is a matrix cell: i an integer, a variable or ( expr ).
               name a b .. calls an earlier routine (--plain routines only).
  Every routine answers one integer (0 without a `return`).

A string! parameter is a Glon string, read by byte.  A matrix! is a managed STRING! payload of one cell a pixel, with GUARD zero
cells before and after the pixels: neighbour reads just outside the matrix
answer 0.  (RedCV reads whatever memory is there.)  Indexes are NOT checked;
the Glon wrappers check sizes before they call a routine.

Variables live in fixed runtime cells: the four library scratch cells, then
M1_S0..M1_S8, which only modules/task.glon uses, inside its own words.  A
routine never allocates, yields or calls Glon, so nothing can interleave.
"""
import re, sys

GUARD = 1024
REGS = ['SCRATCH_A', 'SCRATCH_B', 'SCRATCH_C', 'SCRATCH_F'] + ['M1_S%d' % i for i in range(9)]
OPS = {'+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV', '=': 'EQ', '<>': 'NE', '<': 'LT', '>': 'GT',
       '<=': 'LE', '>=': 'GE'}
COST = {'LIT': 2, 'ARITY': 2, 'ZBRANCH': 2, 'BRANCH': 5, 'EXIT': 17, 'DUP': 1, 'DROP': 1, '@': 1, '!': 1}
WITH_OPERAND = ('LIT', 'ARITY', 'ZBRANCH', 'BRANCH')


class Bad(Exception):
    pass


class Cell(tuple):                              # m/:i or m/:(expr), read
    pass


class Put(tuple):                               # m/:i: written
    pass


def read(src):
    toks = re.findall(r'"[^"]*"|;[^\n]*|[\[\]()]|[^\s\[\]()";]+', src)
    stack = [[]]
    for t in toks:
        if t[0] == ';':
            continue
        if t in '[(':
            stack.append([t])
        elif t in '])':
            b = stack.pop()
            if not stack or b[0] != {']': '[', ')': '('}[t]:
                raise Bad('unbalanced ' + t)
            b = tuple(b)
            if b[0] == '(' and stack[-1][-1:] and str(stack[-1][-1]).endswith('/:'):
                b = Cell((stack[-1].pop()[:-2], b))
            stack[-1].append(b)
        elif '/:' in t and not t.endswith('/:'):
            m, i = t.split('/:')
            stack[-1].append(Put((m, i[:-1])) if i.endswith(':') else Cell((m, i)))
        else:
            stack[-1].append(t)
    if len(stack) != 1:
        raise Bad('unclosed block')
    return stack[0]


def block(x, what):
    if not (type(x) is tuple and x[0] == '['):
        raise Bad('%s needs a block, got %r' % (what, x))
    return list(x[1:])


def base(name, t):
    """cells before the first element of a parameter of type block t"""
    if t == ('[', 'matrix!'):
        return GUARD
    if t == ('[', 'string!'):
        return 0
    raise Bad('%s: unknown type %r' % (name, t))


class Routine:
    def __init__(self, name, doc, params, body):
        self.name, self.doc, self.code, self.reg, self.n = name, doc, [], {}, 0
        self.matrices, self.params = {}, []
        i = 0
        while i < len(params):
            p = params[i]
            i += 1
            self.params.append(p)
            self.var(p, True)
            if i < len(params) and type(params[i]) is tuple:
                self.matrices[p] = base(name, params[i])
                i += 1
        for p in reversed(self.params):
            if p in self.matrices:
                self.emit('LIT T_STRING SUB LIT %d ADD' % (self.matrices[p] + 1))
            else:
                self.emit('LIT 16 DIV')
            self.store(p)
        self.end = self.label()
        self.stmts(body)
        if not body or len(body) < 2 or body[-2] != 'return':
            self.emit('LIT 0')
        else:                                   # the last return falls through
            assert self.code[-2:] == ['BRANCH', self.end]
            del self.code[-2:]
        if self.end in self.code:
            self.code.append(self.end + ':')
        self.emit('LIT 16 MUL ARITY 1 EXIT')
        # a variable read just after it is set: keep a copy on the stack
        c, i = self.code, 0
        while i + 6 <= len(c):
            if c[i] == 'LIT' and c[i + 2] == '!' and c[i + 3:i + 6] == ['LIT', c[i + 1], '@']:
                c[i:i + 6] = ['DUP'] + c[i:i + 3]
            i += 1

    def emit(self, s):
        self.code += s.split()

    def label(self):
        self.n += 1
        return 'L%d' % self.n

    def var(self, v, new=False):
        if v not in self.reg:
            if not new:
                raise Bad('%s: %s is used before it is set' % (self.name, v))
            if len(self.reg) == len(REGS):
                raise Bad('%s: more than %d variables' % (self.name, len(REGS)))
            self.reg[v] = REGS[len(self.reg)]
        return self.reg[v]

    def load(self, v):
        self.emit('LIT %s @' % self.var(v))

    def store(self, v):
        self.emit('LIT %s !' % self.var(v, True))

    def address(self, path):
        m, i = path
        if m not in self.matrices:
            raise Bad('%s: %s is not a matrix' % (self.name, m))
        self.load(m)
        if i != '0':
            self.operand(i)
            self.emit('ADD')

    def operand(self, t):
        if type(t) is tuple:
            if t[0] != '(':
                raise Bad('%s: a block is not a value' % self.name)
            if self.expr(list(t[1:]), 0) != len(t) - 1:
                raise Bad('%s: junk in %r' % (self.name, t))
        elif isinstance(t, Cell):
            self.address(t)
            self.emit('@')
        elif re.fullmatch(r'-?\d+', t):
            self.emit('LIT ' + t)
        else:
            self.load(t)

    def expr(self, s, i):
        if i >= len(s):
            raise Bad('%s: missing expression' % self.name)
        self.operand(s[i])
        i += 1
        while i < len(s) and isinstance(s[i], str) and (s[i] in OPS or s[i] in ('and', 'or')):
            op = s[i]
            if i + 1 >= len(s):
                raise Bad('%s: %s needs a right side' % (self.name, op))
            self.operand(s[i + 1])
            # and / or take comparison results (0 or 1)
            self.emit(OPS.get(op) or {'and': 'MUL', 'or': 'ADD'}[op])
            i += 2
        return i

    def stmts(self, s):
        i = 0
        while i < len(s):
            t = s[i]
            if t == 'while':
                top, out = self.label(), self.label()
                self.code.append(top + ':')
                c = block(s[i + 1], 'while')
                if self.expr(c, 0) != len(c):
                    raise Bad('%s: junk in a while condition' % self.name)
                self.emit('ZBRANCH ' + out)
                self.stmts(block(s[i + 2], 'while'))
                self.emit('BRANCH ' + top)
                self.code.append(out + ':')
                i += 3
            elif t in ('if', 'either'):
                i = self.expr(s, i + 1)
                no = self.label()
                self.emit('ZBRANCH ' + no)
                self.stmts(block(s[i], t))
                i += 1
                if t == 'either':
                    out = self.label()
                    self.emit('BRANCH ' + out)
                    self.code.append(no + ':')
                    self.stmts(block(s[i], t))
                    i += 1
                    no = out
                self.code.append(no + ':')
            elif t == 'return':
                i = self.expr(s, i + 1)
                self.emit('BRANCH ' + self.end)
            elif isinstance(t, Put):
                i = self.expr(s, i + 1)
                self.address(t)
                self.emit('!')
            elif isinstance(t, str) and t.endswith(':'):
                i = self.expr(s, i + 1)
                self.store(t[:-1])
            else:
                raise Bad('%s: not a statement: %r' % (self.name, t))

    def cells(self):
        n, i = 0, 0
        while i < len(self.code):
            c = self.code[i]
            if not c.endswith(':'):
                n += COST.get(c, 2)
                i += c in WITH_OPERAND
            i += 1
        return n

    def limits(self):
        labels = sum(c.endswith(':') for c in self.code)
        refs = sum(c in ('ZBRANCH', 'BRANCH') for c in self.code)
        if len(self.code) > 511 or labels > 64 or refs > 128:
            raise Bad('%s: too large for one masm block (%d/511 tokens, %d/64 labels, %d/128 references)'
                      % (self.name, len(self.code), labels, refs))

    def glon(self):
        out, line = [], '   '
        i = 0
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
            self.doc, ' '.join(self.params), self.cells(), self.name, len(self.params),
            '\n'.join(l for l in out if l.strip()))


class Plain(Routine):
    """The same routine as ordinary Glon: no code cells, evaluated word by
    word.  A loop is loop/until (demo/shop/list.glon) over a closure."""
    def __init__(self, name, doc, params, body, arity):
        self.name, self.doc, self.arity = name, doc, arity
        self.matrices = {params[i - 1]: base(name, p) for i, p in enumerate(params) if type(p) is tuple}
        self.params = [p for p in params if type(p) is not tuple]
        self.vars = set(self.params)
        self.early = False
        text = self.seq(body, 1)
        head = '    answer~: 0\n' + ('    done~: 0\n' if self.early else '')
        self.text = head + text + '    answer~\n'

    def value(self, t):
        if type(t) is tuple:
            return self.infix(list(t[1:]), 0)[0]
        if isinstance(t, Cell):
            if t[0] not in self.matrices:
                raise Bad('%s: %s is not a matrix' % (self.name, t[0]))
            return 's/raw-at %s %s%s' % (t[0], '+ cv/guard ' if self.matrices[t[0]] else '', self.value(t[1]))
        if not re.fullmatch(r'-?\d+', t) and t not in self.vars:
            raise Bad('%s: %s is used before it is set' % (self.name, t))
        return t

    def operand(self, s, i):
        if isinstance(s[i], str) and s[i] in self.arity:
            f, n = s[i], self.arity[s[i]]
            return ' '.join([f] + [self.value(x) for x in s[i + 1:i + 1 + n]]), i + 1 + n
        return self.value(s[i]), i + 1

    def infix(self, s, i):
        a, i = self.operand(s, i)
        while i < len(s) and isinstance(s[i], str) and (s[i] in OPS or s[i] in ('and', 'or')):
            op = s[i]
            b, i = self.operand(s, i + 1)
            a = {'and': 'either %s [ %s ] [ 0 ]', 'or': 'either %s [ 1 ] [ %s ]'}.get(op, op + ' %s %s') % (a, b) \
                if op != '<>' else '= 0 = %s %s' % (a, b)
        return a, i

    @staticmethod
    def returns(s):
        return any(x == 'return' or (type(x) is tuple and Plain.returns(x)) for x in s)

    def seq(self, s, d):
        pad, out, i = '    ' * d, '', 0
        while i < len(s):
            t, start = s[i], i
            if t == 'while':
                early = self.returns(s[i + 2])
                c = self.infix(block(s[i + 1], 'while'), 0)[0]
                if early:
                    c = 'either done~ [ 0 ] [ %s ]' % c
                out += '%sloop/until func [] [\n%s    either %s [\n%s%s        0\n%s    ] [ 1 ]\n%s]\n' % (
                    pad, pad, c, self.seq(block(s[i + 2], 'while'), d + 2), pad, pad, pad)
                i += 3
            elif t in ('if', 'either'):
                c, i = self.infix(s, i + 1)
                a = self.seq(block(s[i], t), d + 1)
                i += 1
                b = None
                if t == 'either':
                    b = self.seq(block(s[i], t), d + 1)
                    i += 1
                out += '%seither %s [\n%s%s    0\n%s] [%s0 ]\n' % (
                    pad, c, a, pad, pad, ' ' if b is None else '\n%s%s    ' % (b, pad))
            elif t == 'return':
                e, i = self.infix(s, i + 1)
                out += '%sanswer~: %s\n' % (pad, e)
                if d > 1:
                    self.early = True
                    out += pad + 'done~: 1\n'
                return out
            elif isinstance(t, Put):
                e, i = self.infix(s, i + 1)
                out += '%scv/set %s %s %s\n' % (pad, t[0], self.value(t[1]), e)
            else:
                e, i = self.infix(s, i + 1)
                self.vars.add(t[:-1])
                out += '%s%s %s\n' % (pad, t, e)
            if self.returns(s[start:i]) and i < len(s):
                self.early = True
                return out + '%seither done~ [ 0 ] [\n%s%s    0\n%s]\n' % (pad, self.seq(s[i:], d + 1), pad, pad)
        return out

    def cells(self):
        return 0

    def limits(self):
        pass

    def glon(self):
        return ';; %s\n%s: func [%s] [\n%s]\n' % (self.doc, self.name, ' '.join(self.params), self.text)


def compile_source(src, plain=()):
    s, i, out, arity = read(src), 0, [], {}
    while i < len(s):
        if s[i] != 'routine':
            raise Bad('expected routine, got %r' % (s[i],))
        name, doc = s[i + 1], s[i + 2].strip('"')
        params, body = block(s[i + 3], name), block(s[i + 4], name)
        if name in plain or 'all' in plain:
            r = Plain(name, doc, params, body, arity)
        else:
            r = Routine(name, doc, params, body)
        r.limits()
        out.append(r)
        arity[name] = len(r.params)
        i += 5
    return out


def main(a):
    sizes = '--sizes' in a
    plain = [n for x in a if x.startswith('--plain=') for n in x[8:].split(',')]
    path = [x for x in a if not x.startswith('--')][0]
    try:
        rs = compile_source(open(path).read(), plain)
    except Bad as e:
        sys.exit('intentc: ' + str(e))
    if sizes:
        for r in rs:
            print('%5d  %s' % (r.cells(), r.name))
        print('%5d  total' % sum(r.cells() for r in rs))
    else:
        print(';; GENERATED by tools/intentc.py from %s: do not edit\n[' % path.split('/')[-1])
        print('cv/guard: %d\n' % GUARD)
        print('\n'.join(r.glon() for r in rs) + ']')


if __name__ == '__main__':
    main(sys.argv[1:])
