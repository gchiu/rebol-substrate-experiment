"""interp.py -- NOTATION.md's meaning, executed directly: the reference both
compiled targets are compared with.  It shares the reader with the compiler
and nothing else.  Every index and every result is checked."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from methodc import Reader, GUARD, INT_MIN, INT_MAX  # noqa: E402


class Fault(Exception):
    """what a program must not do: 'range', 'overflow', 'divide'"""


class Matrix:
    def __init__(self, cells):
        self.n, self.a = len(cells), [0] * GUARD + list(cells) + [0] * GUARD

    def cells(self):
        return self.a[GUARD:GUARD + self.n]


class Return(Exception):
    pass


def whole(n):
    if not INT_MIN <= n <= INT_MAX:
        raise Fault('overflow')
    return n


def divide(a, b):
    if b == 0:
        raise Fault('divide')
    q = abs(a) // abs(b)                        # truncates toward zero
    return q if (a < 0) == (b < 0) else -q


OP = {'+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b, '/': divide,
      '//': lambda a, b: a - divide(a, b) * b,
      '=': lambda a, b: a == b, '<>': lambda a, b: a != b, '<': lambda a, b: a < b,
      '>': lambda a, b: a > b, '<=': lambda a, b: a <= b, '>=': lambda a, b: a >= b}


class Interp:
    def __init__(self, src):
        self.r = {r.name: r for r in Reader(src).program()}
        self.steps = 0

    def call(self, name, args):
        r = self.r[name]
        env = dict(zip(r.params, args))
        try:
            self.block(r.body, env)
        except Return as e:
            return e.args[0]
        return 0

    def index(self, m, i, store):
        if isinstance(m, bytes):
            if not 0 <= i < len(m):
                raise Fault('range')
            return m[i]
        low, high = (0, m.n) if store else (-GUARD, m.n + GUARD)
        if not low <= i < high:
            raise Fault('range')
        return m.a[GUARD + i]

    def value(self, e, env):
        k = e[0]
        if k == 'int':
            return e[1]
        if k == 'var':
            return env[e[1]]
        if k == 'cell':
            return self.index(env[e[1]], self.value(e[2], env), False)
        if k == 'call':
            return self.call(e[1], [self.value(a, env) for a in e[2]])
        if k == 'op':
            a = self.value(e[2], env)
            return whole(int(OP[e[1]](a, self.value(e[3], env))))
        a, b = self.value(e[1], env), self.value(e[2], env)     # both, always
        return int(bool(a) and bool(b)) if k == 'and' else int(bool(a) or bool(b))

    def block(self, body, env):
        for s in body:
            self.steps += 1
            if s[0] == 'set':
                env[s[1]] = self.value(s[2], env)
            elif s[0] == 'put':
                # the index first, then the value; only a called routine that
                # writes could tell
                i, v = self.value(s[2], env), self.value(s[3], env)
                self.index(env[s[1]], i, True)
                env[s[1]].a[GUARD + i] = v
            elif s[0] == 'return':
                raise Return(self.value(s[1], env))
            elif s[0] == 'while':
                while self.value(s[1], env):
                    self.block(s[2], env)
            else:
                b = s[2] if self.value(s[1], env) else s[3]
                if b:
                    self.block(b, env)
