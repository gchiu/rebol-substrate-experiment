#!/usr/bin/env python3
"""g2m.py FILE.glon [--unchecked] -- a sketch of a Glon-to-masm compiler, to measure what one could give.  NOT a compiler to use.

It takes one source of the form  name: func [params] [body] ...  and writes one masm word for each function that can be called from
outside, with all functions of the file inside each (masm cannot call another block).  It knows integers, parameters, locals, + - * / and
comparisons, either, loop/while, calls inside the file.  Everything else is refused, by name.

A variable found to be an integer is not checked again until it may have been given another value.

Kept from Glon: left to right evaluation, tagged values on the data stack (so the collector sees them), the type and range
checks of arithmetic, the truth of none and 0, a check of the return stack at each call.
Not kept: an error does not raise the SIN! it should; it stops the machine.  A function redefined later is not noticed."""
import re, sys
ARITH = {'+': 'ADD', '-': 'SUB', '*': 'MUL', '/': 'DIV'}; COMPARE = {'<': 'LT', '>': 'GT', '<=': 'LE', '>=': 'GE', '=': 'EQ'}
HIGH = 2 ** 59 - 1; LOW = -2 ** 59


def read(text):
    toks = re.findall(r'\[|\]|[^\s\[\]]+', re.sub(r';;.*', '', text)); at = 0
    def block():
        nonlocal at
        b = []
        while at < len(toks):
            t = toks[at]; at += 1
            if t == '[': b.append(block())
            elif t == ']': return b
            else: b.append(int(t) if re.fullmatch(r'-?\d+', t) else t)
        return b
    return block()


class Fn:
    def __init__(self, name, params, body, group, checked):
        self.name, self.group, self.checked, self.out, self.depth = name, group, checked, [], 0
        self.ints, self.int, self.var = set(), False, None     # variables that hold integers; the last value: is it one, which variable
        self.slots = list(params)
        for w in self.sets(body):
            if w not in self.slots: self.slots.append(w)
        self.n = len(params); self.say('%s:' % group.label(name))
        if checked: self.say('LIT REG_RP @ LIT 20900 GT ZBRANCH bad')
        for _ in self.slots[self.n:]: self.say('NONE')
        self.body(body)
        # the result goes to the deepest slot, the others are dropped
        if self.slots:
            self.say('LIT REG_SP @ LIT %d ADD !' % len(self.slots)); self.say('DROP ' * (len(self.slots) - 1))
        self.say('EXIT')

    def sets(self, b):
        for x in b:
            if isinstance(x, list): yield from self.sets(x)
            elif isinstance(x, str) and x.endswith(':'): yield x[:-1]

    def say(self, s): self.out.append(s)

    def body(self, b):
        """Every expression of a block; the value of the last stays"""
        i, first = 0, True
        while i < len(b):
            if not first: self.say('DROP'); self.depth -= 1
            i = self.expr(b, i); first = False
        if first: self.say('NONE'); self.depth += 1

    def slot(self, w): return self.depth + len(self.slots) - 1 - self.slots.index(w)

    def expr(self, b, i):
        x = b[i]; i += 1; self.int, self.var = isinstance(x, int), None
        if isinstance(x, int): self.say('INT %d' % x); self.depth += 1; return i
        if isinstance(x, list): sys.exit('a block as a value')
        if x == 'none': self.say('NONE'); self.depth += 1; return i
        if x.endswith(':'):
            i = self.expr(b, i); (self.ints.add if self.int else self.ints.discard)(x[:-1]); self.say('DUP'); self.depth += 1
            self.say('LIT REG_SP @ LIT %d ADD !' % self.slot(x[:-1])); self.depth -= 1; return i
        if x in self.slots: self.say('LIT REG_SP @ LIT %d ADD @' % self.slot(x)); self.depth += 1; self.int, self.var = x in self.ints, x; return i
        if x in ARITH: i = self.arith(x, b, i); self.int, self.var = True, None; return i
        if x in COMPARE:
            i = self.compare(x, b, i); self.say('LIT 16 MUL'); self.int, self.var = True, None; return i
        if x == 'either':
            i = self.truth(b, i); l = self.group.new(); self.say('ZBRANCH %s-else' % l); self.depth -= 1; d, ints = self.depth, set(self.ints)
            self.body(b[i]); one, k = self.ints, self.int; self.ints = ints; self.say('BRANCH %s-end' % l); self.depth = d
            self.say('%s-else:' % l); self.body(b[i + 1]); self.say('%s-end:' % l); self.ints &= one; self.int, self.var = k and self.int, None; return i + 2
        if x == 'loop/while':
            l = self.group.new(); self.say('%s-top:' % l); self.ints -= set(self.sets(b[i])) | set(self.sets(b[i + 1]))
            if self.truth(b[i], 0) != len(b[i]): sys.exit('a condition of several expressions')
            self.say('ZBRANCH %s-out' % l); self.depth -= 1; ints = set(self.ints)
            self.body(b[i + 1]); self.say('DROP'); self.depth -= 1
            self.say('BRANCH %s-top' % l); self.say('%s-out:' % l); self.say('NONE'); self.depth += 1; self.ints = ints; self.int, self.var = False, None; return i + 2
        if x in self.group.arity:
            for _ in range(self.group.arity[x]): i = self.expr(b, i)
            self.say('CALL %s' % self.group.label(x)); self.depth += 1 - self.group.arity[x]; self.int, self.var = False, None; return i
        sys.exit('%s: not known: %s' % (self.name, x))

    def truth(self, b, i):
        """A condition, as 0 or not 0"""
        if isinstance(b[i], str) and b[i] in COMPARE: return self.compare(b[i], b, i + 1)
        i = self.expr(b, i); self.say('LIT SCRATCH_A ! LIT SCRATCH_A @ LIT 0 NE LIT SCRATCH_A @ NONE NE MUL'); return i

    def integer(self, cell, known):
        i, v = known
        if v: self.ints.add(v)
        if self.checked and not i: self.say('LIT %s @ LIT 16 MOD LIT 0 EQ ZBRANCH bad' % cell)

    def two(self, b, i):
        i = self.expr(b, i); second = b[i]; one = self.int, self.var
        if isinstance(second, int):
            self.say('LIT SCRATCH_A !'); self.depth -= 1; self.integer('SCRATCH_A', one); return i + 1, second
        i = self.expr(b, i); two = self.int, self.var; self.say('LIT SCRATCH_B ! LIT SCRATCH_A !'); self.depth -= 2
        self.integer('SCRATCH_A', one); self.integer('SCRATCH_B', two); return i, None

    def compare(self, op, b, i):
        if op == '=':                                          # identity: no check of types (words apart)
            i = self.expr(b, i); i = self.expr(b, i); self.say('EQ'); self.depth -= 1; return i
        i, k = self.two(b, i); self.say('LIT SCRATCH_A @ %s %s' % ('LIT SCRATCH_B @' if k is None else 'INT %d' % k, COMPARE[op])); self.depth += 1; return i

    def arith(self, op, b, i):
        i, k = self.two(b, i); self.depth += 1
        if k is not None and op in '+-' and abs(k) < 2 ** 40:
            k = k if op == '+' else -k
            if self.checked: self.say('LIT SCRATCH_A @ INT %d %s ZBRANCH bad' % ((HIGH - k, 'LE') if k >= 0 else (LOW - k, 'GE')))
            self.say('LIT SCRATCH_A @ INT %d ADD' % k); return i
        b_ = 'LIT SCRATCH_B @ LIT 16 DIV' if k is None else 'LIT %d' % k
        if op == '/':
            if self.checked and (k is None or k in (0, -1)): self.say('%s LIT 1 ADD LIT 2 DIV ZBRANCH bad' % b_)     # 0 and -1 leave the fast path
            self.say('LIT SCRATCH_A @ LIT 16 DIV %s DIV LIT 16 MUL' % b_); return i
        if op == '*':
            if self.checked:                                   # small factors only on the fast path
                self.say('LIT SCRATCH_A @ DUP MUL LIT %d LT ZBRANCH bad' % 2 ** 58)
                if k is None: self.say('LIT SCRATCH_B @ DUP MUL LIT %d LT ZBRANCH bad' % 2 ** 58)
            self.say('LIT SCRATCH_A @ %s MUL' % b_)
        else: self.say('LIT SCRATCH_A @ LIT 16 DIV %s %s' % (b_, ARITH[op]))
        if self.checked and op != '*': self.say('DUP LIT %d LE ZBRANCH bad DUP LIT %d GE ZBRANCH bad' % (HIGH, LOW))
        if op != '*': self.say('LIT 16 MUL')
        return i


class Group:
    def __init__(self, text, checked):
        b = read(text); self.fns = {}; self.count = 0
        if len(b) == 1: b = b[0]
        for i in range(0, len(b), 4):
            if b[i + 1] != 'func': sys.exit('not a function: %s' % b[i])
            self.fns[b[i][:-1]] = (b[i + 2], b[i + 3])
        self.arity = {n: len(p) for n, (p, _) in self.fns.items()}; self.checked = checked
        self.code = '\n'.join('\n'.join(Fn(n, p, c, self, checked).out) for n, (p, c) in self.fns.items())

    def label(self, n): return 'f-' + re.sub(r'\W', '-', n)
    def new(self): self.count += 1; return 'l%d' % self.count

    def masm(self, name):
        """The entry: call the function, give one result.  `bad` stops the machine: LIT 0 CALL run-block halts."""
        t = 'CALL %s ARITY 1 EXIT\n%s\nbad: LIT 0 CALL run-block BRANCH bad' % (self.label(name), self.code)
        n = len([w for w in t.split()])
        if n > 511: sys.exit('%d tokens; masm takes 511' % n)
        return '%s: masm %d [\n%s\n]' % (name, self.arity[name], t)


if __name__ == '__main__':
    g = Group(open(sys.argv[1]).read(), '--unchecked' not in sys.argv)
    print('\n'.join(['['] + [g.masm(n) for n in list(g.fns)[-1:]] + [']']))
