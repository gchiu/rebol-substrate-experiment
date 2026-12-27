#!/usr/bin/env python3
"""reference.py FILE.glon OUT.glon [--partial] [--with LIBRARY.glon]... -- the Glon-to-masm compiler in Python.  compile.glon is the same compiler in Glon;
both must write the same file (compare.py).  README.md says what is compiled and what stays with the evaluator.

A function is compiled to masm.  A value takes one cell of the data stack; parameters, locals and the counters of loops are on the
return stack, below the return address.  Checks that cannot fail are left out: `kind` says what is known of a value,
  0 an integer   1 a value that a variable can hold   + 2 or NOTHING (-1): no result, as print gives   + 4 or anything a block can hold
and is worked out for every parameter, variable and function by going over the source until nothing changes."""
import hashlib, re, sys
HIGH = 2 ** 59 - 1; NOTHING = -1; UNSET = -2
ARITH = ['+', '-', '*', '/']; COMPARE = {'<': 'LT', '>': 'GT', '<=': 'LE', '>=': 'GE'}
WORDS = ['+', '-', '*', '/', '<', '>', '<=', '>=', 'print', 'loop/repeat', 'loop/range', 'block-at', 'block-len']      # as in link.glon
NATIVE = ARITH + list(COMPARE) + ['=', 'print', 'either', 'block-at', 'block-len']; LOOP = ['loop/while', 'loop/repeat', 'loop/range']
KEYWORD = ['func', 'return', 'raw', 'masm', 'vocabulary', 'set', 'none']
OTHERS = ['values', 'do', 'invoke', 'reduce', 'create-sin', 'sin?', 'sin-type', 'sin-id', 'sin-arg', 'raise', 'judge', 'does', 'lambda',
          'case', 'get', 'layout', 'panel', 'form', 'tabs']
SIZE = {'LIT': 2, 'INT': 2, 'ARITY': 2, 'ZBRANCH': 2, 'BRANCH': 5, 'CALL': 21, 'DUP': 1, 'DROP': 1, '@': 1, '!': 1, 'EXIT': 17, 'JSR': 7, 'GO': 3}
PLAIN = ['DUP', 'DROP', 'ADD', 'SUB', 'MUL', 'DIV', 'MOD', 'EQ', 'NE', 'LT', 'GT', 'LE', 'GE']      # what a masm word may use, with some of the others
OPERAND = {'LIT': 1, 'ZBRANCH': 1, 'BRANCH': 1, 'CALL': 17, 'JSR': 3}


if hasattr(sys, 'set_int_max_str_digits'): sys.set_int_max_str_digits(0)      # a source may have a number of any length
class No(Exception): pass


class Block(list): pass


def read(text):
    """The source as the reader sees it: words and numbers as text, strings with their quote, blocks as lists"""
    text = re.sub(r';;[^\n]*', '', text); at = 0; stack = [Block()]
    while True:
        while at < len(text) and text[at] in ' \t\n\v\f\r': at += 1
        if at >= len(text): break
        c = text[at]
        if c == '[': stack.append(Block()); at += 1; continue
        if c == ']':
            at += 1
            if len(stack) == 1: raise No('] without [')
            b = stack.pop(); stack[-1].append(b); continue
        start = at
        if c == '"':
            at = text.find('"', at + 1) + 1
            if not at: raise No('a string without its end')
        elif digit(c) or c == '-' and digit(text[at + 1:at + 2]):
            at += 1
            while at < len(text) and digit(text[at]): at += 1
        else:
            while at < len(text) and text[at] not in ' \t\n\v\f\r[]': at += 1
            if at - start > 60: raise No('a word of more than 60 letters: ' + text[start:at][:200])
        stack[-1].append(text[start:at])
    if len(stack) > 1: raise No('[ without ]')
    return stack[0]


def digit(c): return '0' <= c <= '9'
def number(t): return digit(t[0]) or t[0] == '-' and digit(t[1:2])


def kind(x):
    """What the reader makes of it"""
    if isinstance(x, Block): return 'block'
    if number(x): return 'number'
    if x[0] == '"': return 'string'
    if x[0] == "'": return 'lit'
    if x[0] == ':' and len(x) > 1: return 'get'
    return 'set' if x[-1] == ':' and len(x) > 1 else 'word'


def bare(x): return x[1:] if kind(x) in ('lit', 'get') else x[:-1] if kind(x) == 'set' else x
def is_lit(b, i): return i < len(b) and kind(b[i]) == 'lit'


def every_word(b):
    """The names in a text that has been read"""
    for x in b:
        if isinstance(x, Block): yield from every_word(x)
        elif kind(x) not in ('number', 'string'): yield bare(x)


class Source:
    """The top level: the functions, and the other names it defines"""
    def __init__(self, text, libraries=()):
        known = {}
        for t in libraries: library(read(t), '', known)
        b = read(text)
        if len(b) != 1 or not isinstance(b[0], Block): raise No('a source must be one block: [ ... ]')   # outside one, the reader binds no parameters
        b = b[0]; self.functions, self.data, self.odd, self.masm, self.code = {}, [], [], {}, {}; self.top(b)
        for n, (how, code) in known.items():                             # what the source defines itself is its own
            if n not in self.functions and n not in self.data: self.data.append(n); self.masm[n], self.code[n] = how, code

    def top(self, b):
        i = 0
        while i < len(b):
            x = b[i]
            if x == 'vocabulary': raise No('vocabulary is not supported')
            if x == 'do' and i + 1 < len(b) and isinstance(b[i + 1], Block): self.top(b[i + 1]); i += 2; continue
            if kind(x) == 'set':
                n = x[:-1]
                if n in self.functions or n in self.data: raise No(n + ' is defined twice')
                if b[i + 1:i + 2] == ['func'] and i + 3 < len(b) and isinstance(b[i + 2], Block) and isinstance(b[i + 3], Block):
                    self.functions[n] = (b[i + 2], b[i + 3]); i += 4; continue
                self.data.append(n)
                if b[i + 1:i + 2] == ['func']: self.odd.append(n)        # code: g2m/enter would send every call back
                if b[i + 1:i + 2] in (['masm'], ['raw']):                # one word, new and old
                    self.masm[n] = masm_word(b, i + 2); self.code[n] = next((x for x in b[i + 2:i + 4] if isinstance(x, Block)), None)
            i += 1


def library(b, before, known):
    """The masm words that a library defines: at its top, in a block that is alone or done there, and in `vocabulary v [ ... ]`, where NAME: is v/NAME.  Of two with
    one name the later counts.  Nothing else of a library is known"""
    i = 0
    while i < len(b):
        x = b[i]
        if isinstance(x, Block): library(x, before, known) if len(b) == 1 or i and b[i - 1] == 'do' else None
        elif x == 'vocabulary' and i + 2 < len(b) and not isinstance(b[i + 1], Block) and kind(b[i + 1]) == 'word' and isinstance(b[i + 2], Block): library(b[i + 2], b[i + 1] + '/', known); i += 2
        elif kind(x) == 'set' and b[i + 1:i + 2] in (['masm'], ['raw']): known[before + x[:-1]] = masm_word(b, i + 2), next((x for x in b[i + 2:i + 4] if isinstance(x, Block)), None)
        elif kind(x) == 'set': known.pop(before + x[:-1], None)
        i += 1


STACK = (1, 2, 24630, 24634)            # how far the data and the return stack go, and may go: a masm word may read these cells, to see what is left
VISUAL = range(29458, 32018)                                             # the numbers of G1_VIS_DATA's cells: masm words may keep things there, as in the other G1_ buffers


def masm_word(b, i):
    """A masm word that compiled code can call: (arguments, results), or why not.  It may use the data stack, SCRATCH_A to SCRATCH_F and
    memory, and nothing that calls, allocates, switches tasks or leaves elsewhere; and the stack must come out right on every way through it"""
    n = 0
    if i < len(b) and not isinstance(b[i], Block) and kind(b[i]) == 'number': n = int(b[i]); i += 1
    if i >= len(b) or not isinstance(b[i], Block): return 'is not written out'
    if not 0 <= n <= 16: return 'has too many arguments'
    code = b[i]; at = {}; here = set(); depth = n; results = None; i = 0; back = ''
    while i < len(code):
        w = code[i]; i += 1
        if isinstance(w, Block): return 'has a block'
        if kind(w) == 'set':
            w = w[:-1]; here.add(w)
            if depth is None: depth = at.get(w)
            if depth is None or at.setdefault(w, depth) != depth: return 'has a stack that is not clear'
            back = ''; continue
        if depth is None: return 'has code that is not reached'
        now = ''
        if depth > 30: return 'has a stack that is too deep'
        if depth < NEEDS.get(w, 2 if w in PLAIN else 0): return 'takes more than its arguments'
        if w in ('LIT', 'INT', 'ARITY', 'ZBRANCH', 'BRANCH'):
            if i >= len(code): return 'ends too early'
            a = code[i]; i += 1
            if isinstance(a, Block): return 'has a block'
            if w in ('ZBRANCH', 'BRANCH'):
                if kind(a) != 'word': return 'has a jump to no label'
                depth -= w == 'ZBRANCH'
                if at.setdefault(a, depth) != depth: return 'has a stack that is not clear'
                if w == 'BRANCH': depth = None
            else:
                scratch = kind(a) == 'word' and (a in SCRATCH or a[:3] == 'G1_') or w == 'LIT' and kind(a) == 'number' and int(a) in VISUAL
                if kind(a) != 'number' and not (w == 'LIT' and (scratch or kind(a) == 'word' and a[:2] == 'T_')): return 'uses ' + a[:200]
                depth += 1; now = 'results %d' % int(a) if w == 'ARITY' and kind(a) == 'number' else '' if scratch else 'pointer' if w == 'LIT' and kind(a) == 'number' and int(a) in STACK else 'number'
        elif w == 'NONE': depth += 1
        elif w == 'EXIT':
            if back not in ('results 0', 'results 1') or depth != 1 + int(back[8:]) or results not in (None, depth - 1): return 'does not end with ARITY 0 or 1 and nothing else'
            results = depth - 1; depth = None
        elif w in ('@', '!'):
            if back == 'number' or back == 'pointer' and w == '!': return 'uses a cell by its number'
            depth -= 0 if w == '@' else 2
        elif w in PLAIN: depth += {'DUP': 1}.get(w, -1)
        else: return 'uses ' + w[:200]
        back = now
    if depth is not None or results is None: return 'does not end with ARITY 0 or 1 and nothing else'
    if set(at) - here: return 'has a jump to no label'
    return n, results


ARG = 'arg'


def only_reads(code, n, j):
    """Does this masm word only read what argument j points to?  It may work out addresses from it and read there, but not write there, keep it in a cell that
    lasts, or answer with it.  A value on the stack is ARG if it comes from that argument, a number, the name of a scratch cell, or None"""
    dirty = set(); at = {}; again = True
    while again:
        again = False; stack = [ARG if k == j else None for k in range(n)]; i = 0
        def here(l):
            nonlocal stack, again
            if stack is None: stack = list(at.get(l, [])); return
            new = [ARG if ARG in (x, y) else x if x == y else None for x, y in zip(stack, at.get(l, stack))]
            if at.get(l) != new: at[l] = new; again = True
        while i < len(code):
            w = code[i]; i += 1
            if kind(w) == 'set': here(w[:-1]); stack = list(at.get(w[:-1], stack)); continue
            if w in ('LIT', 'INT', 'ARITY'): stack.append(int(code[i]) if kind(code[i]) == 'number' else code[i] if code[i] in SCRATCH else None); i += 1
            elif w == 'NONE': stack.append(None)
            elif w == 'ZBRANCH': stack.pop(); here(code[i]); i += 1
            elif w == 'BRANCH': here(code[i]); i += 1; stack = None
            elif w == 'EXIT':
                if ARG in stack: return False
                stack = None
            elif w == '@': a = stack.pop(); stack.append(ARG if a in dirty else None)
            elif w == '!':
                a = stack.pop(); x = stack.pop()
                if a == ARG or x == ARG and a not in SCRATCH: return False
                if x == ARG and a not in dirty: dirty.add(a); again = True
            elif w == 'DUP': stack.append(stack[-1])
            elif w == 'DROP': stack.pop()
            else: y = stack.pop(); x = stack.pop(); stack.append(ARG if ARG in (x, y) and (w in ('ADD', 'SUB', 'MUL', 'DIV') or w == 'MOD' and y != 16) else None)
    return True


NEEDS = {'@': 1, '!': 2, 'DUP': 1, 'DROP': 1, 'ZBRANCH': 1}
SCRATCH = ['SCRATCH_A', 'SCRATCH_B', 'SCRATCH_C', 'SCRATCH_D', 'SCRATCH_E', 'SCRATCH_F']


class Fn:
    """One function: goes over its body and says the code"""
    def __init__(self, unit, name):
        self.u, self.name, self.out = unit, name, []; self.params, self.body = unit.src.functions[name]
        for p in self.params:
            if kind(p) != 'word' or p == ':' or '/' in p or p in KEYWORD: raise No('a parameter that is not a plain word')
        if len(set(self.params)) != len(self.params): raise No('two parameters of one name')
        self.vars = list(self.params); self.local = []; self.find_locals(self.body)
        self.hidden = self.most_hidden = 0; self.d = self.binds = 0; self.deepest = 1; self.under = []; self.late = set(); self.saves = 0
        self.sites = []; self.before = []; self.level = None; self.depth_at = {}; self.call_of = {}; self.to = None

    def find_locals(self, b):
        for x in b:
            if isinstance(x, Block): self.find_locals(x)
            elif kind(x) == 'set' and '/' not in x:
                n = x[:-1]
                if n in self.params or n in self.u.src.data or n in self.u.src.functions or 'local/' + n in self.local: continue
                self.local.append('local/' + n)

    # ---- saying code ----
    def say(self, s): self.out += s.split()
    def push(self): self.d += 1; self.deepest = max(self.deepest, self.d)
    def label(self): return self.u.label()
    def error(self, kind, op): return self.u.error(32 * kind + WORDS.index(op) if kind < 2 else 32 * kind)

    def slot(self, v): return self.vars.index(v) if v in self.vars else 0
    def at(self, k): self.say('LIT {v:%s:%s}' % (self.name, k))       # the cell of a variable, of a loop's counter, or r: of the return address

    # ---- variables ----
    def kind_of(self, v): return self.u.kind.get((self.name, v), 0)
    def join(self, v, k):
        if k & ~self.kind_of(v): self.u.kind[self.name, v] = k | self.kind_of(v); self.u.changed = True

    def new_var(self, v):
        if v not in self.vars:
            self.vars.append(v)
            if len(self.vars) > 16: raise No('more than 16 parameters and locals')

    def what(self, w):
        """What a word is here, and its name in the code"""
        if w in self.params: return 'var', w
        if 'local/' + w in self.local: return 'var', 'local/' + w
        if w in self.ranged and w not in self.u.src.data and w not in self.u.src.functions: return 'var', w
        if w in self.u.src.functions: return 'function', w
        if w in self.u.src.data: return 'global', w
        if w in NATIVE: return 'native', w
        if w in LOOP: return 'loop', w
        return '', w

    def bind(self, v):
        """The value on the stack becomes that of v"""
        self.new_var(v); self.binds += 1; self.at(self.slot(v)); self.say('!'); self.sure.add(v)

    def need_unset(self, v):
        if (self.name, v) not in self.u.unset: self.u.unset.add((self.name, v)); self.u.changed = True

    def assign(self, w):
        t, v = self.what(w)
        if t == 'global': self.u.plain(v); self.say('DUP LIT {slot:%s} !' % v)
        elif t == 'var':
            if (self.name, v) in self.u.blocks: self.block_in(self.known)
            self.new_var(v); self.join(v, self.k); self.say('DUP'); self.bind(v)
            if self.k == 0: self.whole.add(v)
            else: self.whole.discard(v)
        elif t: raise No('assigns %s' % w)
        else: raise No('assigns %s, which this source does not define' % w)

    # ---- a function ----
    def go(self):
        self.ranged = set(self.find_ranged(self.body)); self.sure = set(self.params); self.whole = set(); self.finish = self.label()
        for v in self.params:
            if v in self.ranged and self.name in self.u.leaves: raise No('gives a loop its parameter %s, and may have to be left for the evaluator' % v)
        self.d = 0; k = self.block(self.body); self.result(k); body = self.out; self.out = []
        self.size = len(self.vars) + self.most_hidden + 1
        self.say('%s:' % self.u.entry(self.name)); self.at('r'); self.say('! ROOM')
        for j in reversed(range(len(self.params))): self.at(j); self.say('!')
        for v in self.vars:
            if (self.name, v) in self.u.unset: self.say('LIT %d' % UNSET); self.at(self.slot(v)); self.say('!')
        self.out += body; self.say(self.finish + ':'); self.at('r'); self.say('@ GO')

    # ---- what a call must not lose ----
    def settle(self, recursive):
        """The variables of a function are cells of its own, so a call that may come back to it (`recursive`: those functions) must keep what is still
        wanted after it.  SAVE:j before the arguments and RESTORE:j after the call become that; ROOM a check that the data stack has room; DROPS:n:j,.. the
        end of what lies under a returned value"""
        code = self.out; at, use, give, to = {}, {}, {}, {}; wanted = {}; n = len(code)
        for i, w in enumerate(code):
            if w[-1] == ':': at[w[:-1]] = i
            elif w[:3] == '{v:' and code[i - 1] == 'LIT': (use if code[i + 1] == '@' else give)[i] = w[3:-1].split(':')[1]
            elif w in ('BRANCH', 'ZBRANCH'): to[i] = code[i + 1]
        live = [frozenset()] * (n + 1); again = True; self.wanted = wanted
        while again:
            again = False
            for i in range(n - 1, -1, -1):
                w = code[i]; x = live[i + 1]
                if i in use: x = x | {use[i]}
                elif i in give: x = x - {give[i]}
                elif i in to: x = (x if w == 'ZBRANCH' else frozenset()) | (live[at[to[i]]] if to[i] in at else frozenset())
                elif w[:8] == 'RESTORE:':
                    g, k = w.split(':')[1:3]
                    if g in recursive: wanted[k] = x; x = frozenset()
                elif w[:5] == 'SAVE:' and w.split(':')[2] in wanted: x = x | wanted[w.split(':')[2]]
                if x != live[i]: live[i] = x; again = True
        order = self.order; self.out = []; self.saved = 0
        for w in code:
            if w == 'ROOM':
                if recursive: self.say('LIT REG_SP @ LIT {floor} @ GE ZBRANCH {deep}')
            elif w[:5] == 'SAVE:':
                x = order(wanted.get(w.split(':')[2], ())); self.saved += len(x)
                for v in x: self.at(v); self.say('@')
            elif w[:8] == 'RESTORE:':
                x = order(wanted.get(w.split(':')[2], ()))
                if x:
                    self.say('LIT SCRATCH_A !')
                    for v in reversed(x): self.at(v); self.say('!')
                    self.say('DROP ' * int((w.split(':') + ['0'])[3]) + 'LIT SCRATCH_A @')
            elif w[:5] == 'COPY:':
                k, m = w[5:].split(':'); x = wanted.get(k, ())
                if x: self.saved += int(m); self.say(('LIT REG_SP @ LIT %d ADD @ ' % (len(x) + int(m) - 1)) * int(m))
            elif w[:6] == 'DROPS:':
                k, under = w[6:].split(':'); k = int(k) + sum(len(wanted.get(j, ())) for j in under.split(',') if j and j not in self.late)
                if k: self.say('LIT SCRATCH_A ! ' + ('DROP ' * k if k <= 10 else 'LIT REG_SP @ LIT %d ADD LIT REG_SP ! ' % k) + 'LIT SCRATCH_A @')
            else: self.out.append(w)

    def order(self, x): return sorted(x, key=lambda v: 999 if v == 'r' else int(v))

    def find_ranged(self, b):
        for i, x in enumerate(b):
            if isinstance(x, Block): yield from self.find_ranged(x)
            elif x == 'loop/range' and is_lit(b, i + 1): yield bare(b[i + 1])

    def result(self, k):
        old = self.u.result.get(self.name, 0)
        if k & ~old: self.u.result[self.name] = k | old; self.u.changed = True

    def block(self, b):
        """Every expression of a block; the last one's value stays.  Answers its kind"""
        if not b: self.say('NONE'); self.push(); return 1
        i = 0
        while True:
            i = self.expr(b, i)
            if i >= len(b): return self.k
            self.say('DROP'); self.d -= 1

    def value(self, b, i):
        """An argument: no result counts as none"""
        i = self.expr(b, i)
        if self.k & 2: l = self.label(); self.say('DUP LIT -1 EQ ZBRANCH %s DROP NONE %s:' % (l, l)); self.k -= 2
        return i

    def hold(self, b, i):
        """Before a value goes into a variable"""
        if self.k & 4: self.say('JSR {hold}'); self.site(b, i, self.d - 1, None); self.k = 1

    # ---- leaving compiled code ----
    def site(self, b, i, depth, call):
        """Compiled code may be left here, for good: at a value from a block that is a function (`call` None), or while a call waits for its result.
        Then what is left of the function's work is done by the evaluator, from a text made for this place (see rest).  `before`: what of the
        expression comes before the value; `level`: the blocks around it; b, i: what follows"""
        if self.name not in self.u.leaves: self.u.leaves.add(self.name); self.u.changed = True
        self.sites.append((self.level, list(self.before), b, i, depth, call, list(self.under), set(self.sure))); self.out.append('SITE:%s:%d' % (self.name, len(self.sites) - 1))

    def within(self, how, b, i, own, say, *more):
        """Goes over a block written out, which is part of the expression whose word is before[own]; the next of b after that is at i"""
        old = self.level, self.before; self.level = (self.level, self.before[:own], how, b, i, more); self.before = []; k = say(); self.level, self.before = old; return k

    def counted(self, k): return sum(len(self.wanted.get(j, ())) for j in k if j not in self.late)

    def under_way(self, n):
        """What the calls whose arguments are being worked out at site n have kept already: each cell, and where its value is on the stack"""
        depth, under = self.sites[n][4], self.sites[n][6]; out = []; inner = 0
        for k in reversed(under):
            if k in self.late: continue
            for v in reversed(self.order(self.wanted.get(k, ()))): out += [self.size - 1 if v == 'r' else int(v), depth - self.depth_at[k] + inner]; inner += 1
        return ' '.join(map(str, out))

    def rest(self, n):
        """The text for site n, or none if the value found there is the function's own result"""
        level, before, b, i, depth, call, under, sure = self.sites[n]; text = [('hole',)]
        def place(x):
            if not isinstance(x, tuple): return [x]
            if x[0] == 'old': return ['g2m/kept', 'g2m-s', str(depth - 1 - x[1] + self.counted([k for k in under if self.depth_at[k] > x[1]]))]
            return ['g2m/kept', 'g2m-c', str(x[1])] if x[0] == 'cell' else [x]
        def around(before, text, b, i, one):
            """What comes before, the value or the rest of a block in its place, and what follows"""
            back = max([k for k, x in enumerate(before) if isinstance(x, tuple) and x[0] == 'return'], default=None); end = len(b)
            if back is not None: end = before[back][1]
            out = [y for x in before for y in (['return'] if isinstance(x, tuple) and x[0] == 'return' else place(x))]
            return out + (text if one or not before else ['g2m/w.either', '1', Block(text), Block()]) + list(b[i:end]), back is not None
        text, done = around(before, text, b, i, True)
        while level and not done:
            level, before, how, b, i, more = level
            if how == 'body': text = text + ['g2m/w.loop/while', *more]
            if how == 'repeat': text = text + ['g2m/w.loop/repeat', *place(('cell', more[0])), more[1]]
            if how == 'range': text = text + ['g2m/w.loop/range', more[0], *place(('cell', more[1])), *place(('cell', more[2])), more[3]]
            if how == 'condition': text = ['g2m/w.either', 'g2m/w.either', '1', Block(text), Block(), Block(list(more[1]) + ['g2m/w.loop/while', *more]), Block(['none'])]
            text, done = around(before, text, b, i, how == 'condition')
        if text in ([('hole',)], ['return', ('hole',)]): return None
        names = []
        def used(b):
            for x in b:
                if isinstance(x, Block): used(x)
                elif not isinstance(x, tuple) and kind(x) in ('word', 'get', 'set'):
                    t, v = self.what(bare(x))
                    if t == 'var' and v not in names and v in self.vars: names.append(v)
        used(text); first = []
        for v in sorted(names, key=self.vars.index):
            at = str(self.vars.index(v))
            if v in self.params or v[:6] == 'local/': say = ['local/' + bare(v).split('/')[-1] + ':', 'g2m/kept', 'g2m-c', at]
            else: say = ['g2m/w.loop/range', "'" + v, 'g2m/kept', 'g2m-c', at, 'g2m/after', 'g2m-c', at, Block()]
            first += say if v in sure else ['g2m/w.either', 'g2m/set?', 'g2m-c', at, Block(say), Block(['none'])]
        def filled(b): return Block(y for x in b for y in (self.u.fixed_block(x, '.copy') if id(x) in self.u.fixed else [filled(x)] if isinstance(x, Block) else ['g2m/kept', 'g2m-v', '0'] if isinstance(x, tuple) else ['local/' + x if x in self.params else ':local/' + x[1:] if kind(x) == 'get' and x[1:] in self.params else 'local/' + x if kind(x) == 'set' and x[:-1] in self.params else x]))
        return filled(first + text)

    def literal(self, b, i, what):
        if i >= len(b) or not isinstance(b[i], Block): raise No('%s needs a block written out' % what)
        return b[i]

    def expr(self, b, i):
        n = len(self.before); i = self.expression(b, i); del self.before[n:]; return i

    def old(self): self.before.append(('old', self.d - 1))                 # the value on the stack comes before what follows

    # ---- constants ----
    def fixed(self, b):
        """Is this block the same for every call?  Then the evaluator has one, made when the source was read"""
        for x in b:
            if isinstance(x, Block):
                if not self.fixed(x): return False
            elif kind(x) not in ('number', 'string') and (bare(x) in ('func', 'raw', 'masm', 'vocabulary', 'set', 'return') or '/' in x and bare(x).split('/')[0] in ('local', 'global') or self.what(bare(x))[0] == 'var'): return False
        return True

    def may_share(self, to):
        """The evaluator makes a new string each time.  Compiled code has one for all, which is the same only where nothing keeps, changes or answers it: as an argument
        that is only read.  `to`: a function and its parameter, or a masm word and the number of its argument"""
        f, p = to
        if isinstance(p, str): return (f, p) not in self.u.keeps
        return only_reads(self.u.src.code[f], self.u.src.masm[f][0], p)

    def expression(self, b, i):
        to, self.to = self.to, None
        if i >= len(b): raise No('an argument is missing')
        x = b[i]; i += 1; self.known = None; t = kind(x)
        if t == 'block':
            if not self.fixed(x): raise No('a block as a value that belongs to a call')
            self.u.fixed[id(x)] = self.name; self.u.blocks_by_id[id(x)] = x; self.say('LIT {fixed:%d}' % id(x)); self.push(); self.k = 1; return i
        if t == 'number':
            n = int(x)
            if not -HIGH - 1 <= n <= HIGH: raise No('a number too large: ' + x[:200])
            self.say('INT %d' % n); self.push(); self.k = 0; return i
        if t == 'string':
            if not to: raise No('a string that is not an argument of a function')
            if not self.may_share(to): raise No('a string that %s may keep or change' % to[0])
            self.u.guard('mk-string'); self.u.texts.append(x); self.say('LIT {text:%d}' % (len(self.u.texts) - 1)); self.push(); self.k = 1; return i
        if t == 'lit':
            if len(x) < 2 or ':' in x or '/' in x: raise No('a word as a value: ' + x[:200])
            self.say('LIT {word:%s}' % x[1:]); self.push(); self.k = 1; return i
        if x == 'none': self.say('NONE'); self.push(); self.k = 1; return i
        if t == 'get':
            t, v = self.what(x[1:])
            if t != 'var': raise No('takes the value of %s without using it' % x[1:])
            self.load(v); self.keep(v); return i
        if t == 'set': self.before.append(x); i = self.value(b, i); self.hold(b, i); self.assign(bare(x)); return i
        if x == 'set' and is_lit(b, i) and self.what(x)[0] == '':
            w = bare(b[i])
            if w not in self.u.src.data: raise No('sets %s, which is not a variable of this source' % w)
            if w in self.params: raise No('sets %s, a parameter' % w)
            self.before += [x, b[i]]; i = self.value(b, i + 1); self.hold(b, i); self.u.plain(w); self.say('DUP LIT {slot:%s} !' % w); return i
        if x == 'return':
            self.before.append(('return', self.skip(b, i))); i = self.expr(b, i); self.result(self.k); self.say('DROPS:%d:%s' % (self.d - 1, ','.join(self.under)))
            self.say('BRANCH %s' % self.finish); self.k = 0; return i
        t, v = self.what(x)
        if t == 'var':
            if not to or not self.may_share(to): self.keep(v)
            self.load(v); return i
        if t == 'global' and v in self.u.src.masm: return self.run(v, b, i)
        if t == 'global' and v in self.u.src.odd: raise No('%s holds code' % x)
        if t == 'global': self.u.plain(v); self.say('LIT {slot:%s} @' % v); self.push(); self.k = 1; return i
        if t == 'function': return self.call(v, b, i)
        if t: self.u.guard(v); self.before.append('g2m/w.' + v); return getattr(self, 'do_' + {'+': 'add', '-': 'add', '*': 'multiply', '/': 'divide', '=': 'equal', 'print': 'print', 'either': 'either',
                                                             'loop/while': 'while', 'loop/repeat': 'repeat', 'loop/range': 'range',
                                                             'block-at': 'block_at', 'block-len': 'block_len'}.get(v, 'compare'))(v, b, i)
        if x == 'raise': return self.throw(b, i)
        if x in OTHERS or x in KEYWORD: raise No('%s is not supported' % x)
        if '/' in x and x.split('/')[0] in ('local', 'global'): raise No('%s: names with local/ and global/ are not supported' % x)
        raise No('%s is not defined in this source' % x)

    def throw(self, b, i):
        """raise, of a SIN! made at once or of any value.  Compiled code makes nothing: the evaluator gets the values, and does it.  Nothing comes back"""
        d = self.d; self.before.append('g2m/w.raise'); made = i < len(b) and b[i] == 'create-sin' and not self.what('create-sin')[0]
        if made: self.before.append('g2m/w.create-sin'); i += 1
        for _ in range(3 if made else 1): i = self.value(b, i); self.old()
        if not made: self.say('NONE NONE'); self.push(); self.push()
        self.push(); self.say('LIT %d BRANCH {throw}' % made); self.d = d; self.got(0); return i

    def keep(self, v):
        """The parameter v may be kept, changed or answered"""
        if v in self.params and (self.name, v) not in self.u.keeps: self.u.keeps.add((self.name, v)); self.u.changed = True

    def load(self, v):
        self.new_var(v); self.at(self.slot(v)); self.say('@'); self.push(); self.k = 0 if v in self.whole else self.kind_of(v); self.known = v
        if v not in self.sure:
            self.need_unset(v); self.say('DUP LIT -2 NE ZBRANCH %s' % self.u.error(v))

    def call(self, f, b, i):
        params = self.u.src.functions[f][0]; self.u.calls.setdefault(self.name, set()).add(f)
        self.saves += 1; k = str(self.saves); self.depth_at[k] = self.d; self.before.append(f + '.copy'); mark = 'SAVE:%s:%s' % (f, k); self.say(mark); self.under.append(k); binds = self.binds; more = ''
        for p in params:
            self.to = None if isinstance(p, Block) else (f, p); i = self.value(b, i); self.hold(b, i); self.old()
            if not isinstance(p, Block) and (f, p) in self.u.blocks: self.block_in(self.known)
            if not isinstance(p, Block) and self.k & ~self.u.kind.get((f, p), 0): self.u.kind[f, p] = self.k | self.u.kind.get((f, p), 0); self.u.changed = True
        if self.binds != binds:                                          # an argument gives a variable a value: it is kept after them, and they are said again
            self.out.remove(mark); self.late.add(k); self.say('%s COPY:%s:%d' % (mark, k, len(params))); more = ':%d' % len(params)
        self.under.pop(); self.d -= len(params); self.say('JSR %s' % self.u.entry(f)); del self.before[len(self.before) - len(params) - 1:]
        if f in self.u.leaves: self.site(b, i, self.d, (k, len(params)))
        self.say('RESTORE:%s:%s%s' % (f, k, more)); self.push(); self.k = self.u.result.get(f, 0); self.known = None; return i

    # ---- arithmetic: the operands stay on the stack, or the second is a number k ----
    def check(self, op, one, two=None):
        """Are they integers?  one, two: what is known of a value, and the variable it came from"""
        if one[0] or two and two[0]: self.say('LIT %d JSR %s' % (WORDS.index(op), '{integers}' if two else '{integer}'))
        for k, v in (one, two or (0, None)):
            if k and v: self.whole.add(v)

    def two(self, op, b, i, check=True):
        i = self.value(b, i); self.old(); one = self.k, self.known; k = two = None; binds = self.binds
        if i < len(b) and kind(b[i]) == 'number' and -HIGH - 1 <= int(b[i]) <= HIGH: k = int(b[i]); i += 1; self.d -= 1
        else: i = self.value(b, i); two = self.k, self.known; self.d -= 2
        if self.binds != binds: one = one[0], None                       # the second argument gave a variable another value
        if check: self.check(op, one, two)
        self.kinds = one[0], two[0] if two else 0
        if not check and two and not one[0] and two[0]: self.block_in(one[1])         # = with something that is no integer: nor is the other, then
        if not check and two and one[0] and not two[0]: self.block_in(two[1])
        return i, k

    def got(self, k): self.push(); self.k = k; self.known = None

    def do_add(self, op, b, i):
        i, k = self.two(op, b, i)
        if k is not None and op == '-': k = -k
        if k is None: self.say('JSR ' + ('{add}' if op == '+' else '{subtract}'))
        elif k > HIGH: self.say('INT %d JSR {subtract}' % -k)            # less the lowest number: its opposite is not a number
        else: self.say('DUP INT %d %s ZBRANCH {over} INT %d ADD' % (HIGH - k if k >= 0 else -HIGH - 1 - k, 'LE' if k >= 0 else 'GE', k))
        self.got(0); return i

    def routine(self, name, k): self.say(('' if k is None else 'INT %d ' % k) + 'JSR {%s}' % name)

    def do_multiply(self, op, b, i): i, k = self.two(op, b, i); self.routine('multiply', k); self.got(0); return i

    def do_divide(self, op, b, i):
        i, k = self.two(op, b, i)
        if k in (None, 0, -1): self.routine('divide', k)
        else: self.say('INT %d DIV LIT 16 MUL' % k)
        self.got(0); return i

    def do_compare(self, op, b, i, tagged=True):
        i, k = self.two(op, b, i); self.say(('' if k is None else 'INT %d ' % k) + COMPARE[op] + (' LIT 16 MUL' if tagged else '')); self.got(0); return i

    def do_equal(self, op, b, i, tagged=True):
        i, k = self.two(op, b, i, False)
        if k is None and 0 not in self.kinds: self.routine('equal', k)
        else: self.say(('' if k is None else 'INT %d ' % k) + 'EQ')
        if tagged: self.say('LIT 16 MUL')
        self.got(0); return i

    def do_print(self, op, b, i):
        i = self.value(b, i); self.d -= 1; self.check(op, (self.k, self.known)); self.say('LIT 16 DIV PRINT LIT -1'); self.got(3); return i

    # ---- blocks ----
    def block_in(self, v):
        """The variable v is used as a block, or a word: so it is not to be taken for an integer, nor is what gives it its value"""
        if v and (self.name, v) not in self.u.blocks: self.u.blocks.add((self.name, v)); self.u.changed = True
        if v: self.join(v, 1)

    def do_block_at(self, op, b, i): i = self.value(b, i); self.old(); self.block_in(self.known); i = self.value(b, i); self.d -= 2; self.say('JSR {block-at}'); self.got(5); return i
    def do_block_len(self, op, b, i): i = self.value(b, i); self.block_in(self.known); self.d -= 1; self.say('JSR {block-len}'); self.got(0); return i

    def run(self, w, b, i):
        """A masm word of the source"""
        how = self.u.src.masm[w]
        if isinstance(how, str): raise No('%s %s' % (w, how))
        self.u.runs.add(w); self.before.append('g2m/was.' + w)
        for j in range(how[0]):
            self.to = w, j; i = self.value(b, i); self.old()
            if not j: self.block_in(self.known)                          # the first is usually a block
        self.u.guard(w); self.push(); self.push(); self.say('LIT {masm:%s} JSR {run} DROP' % w); self.d -= how[0] + 2
        if not how[1]: self.say('LIT -1')
        self.got(5 if how[1] else 3); return i

    # ---- control ----
    def truth(self, b, i):
        """A value as 0 or not 0"""
        x = b[i] if i < len(b) else None
        if x is not None and kind(x) == 'word' and self.what(x)[0] == 'native' and (x in COMPARE or x == '='):
            self.u.guard(x); self.before.append('g2m/w.' + x); return (self.do_equal if x == '=' else self.do_compare)(x, b, i + 1, False)
        i = self.value(b, i)
        if self.k: self.say('LIT 2 DIV')                                # 0 and none, which is 1, become 0
        return i

    def do_either(self, op, b, i):
        own = len(self.before) - 1; i = self.truth(b, i); other, end = self.label(), self.label(); yes, no = self.literal(b, i, op), self.literal(b, i + 1, op)
        self.say('ZBRANCH %s' % other); self.d -= 1; d = self.d; sure, whole = set(self.sure), set(self.whole)
        k = self.within('either', b, i + 2, own, lambda: self.block(yes)); self.say('BRANCH %s %s:' % (end, other)); self.d = d; sure, self.sure = self.sure, sure; whole, self.whole = self.whole, whole
        k |= self.within('either', b, i + 2, own, lambda: self.block(no)); self.say('%s:' % end); self.sure &= sure; self.whole &= whole; self.k = k; self.known = None; return i + 2

    def assigned(self, b):
        """The variables a loop may give another value"""
        for i, x in enumerate(b):
            if isinstance(x, Block): yield from self.assigned(x)
            elif kind(x) == 'set': yield self.what(bare(x))[1]
            elif x == 'loop/range' and is_lit(b, i + 1): yield self.what(bare(b[i + 1]))[1]

    def may(self, b):
        """What a loop's block assigns may have its value from the round before"""
        for v in self.assigned(b):
            if v in self.params or v[:6] == 'local/' or v in self.ranged and v not in self.u.src.data and v not in self.u.src.functions: self.new_var(v)

    def loop(self, body, inside):
        """The state after a loop is that before it, less what the body may change"""
        self.may(body); self.whole -= set(self.assigned(body)); sure, whole = set(self.sure), set(self.whole); inside(); self.sure, self.whole = sure, whole

    def body_of(self, b): self.block(b); self.say('DROP'); self.d -= 1

    def do_while(self, op, b, i):
        own = len(self.before) - 1; cond, body = self.literal(b, i, op), self.literal(b, i + 1, op); top, out = self.label(), self.label()
        self.may(cond); self.may(body); self.whole -= set(self.assigned(cond)) | set(self.assigned(body)); self.say('%s:' % top)
        if not cond: self.say('LIT 0'); self.push()

        def condition():
            j = 0
            while j < len(cond):
                last = self.last(cond, j)
                if last: n = len(self.before); j = self.truth(cond, j); del self.before[n:]
                else: j = self.expr(cond, j); self.say('DROP'); self.d -= 1
        self.within('condition', b, i + 2, own, condition, cond, body)
        self.say('ZBRANCH %s' % out); self.d -= 1; sure, whole = set(self.sure), set(self.whole)
        self.within('body', b, i + 2, own, lambda: self.body_of(body), cond, body); self.say('BRANCH %s %s: NONE' % (top, out)); self.sure, self.whole = sure, whole; self.got(1); return i + 2

    def last(self, b, i): return self.skip(b, i) >= len(b)

    def skip(self, b, i):
        """Where the expression at i ends"""
        if i >= len(b): raise No('an argument is missing')
        x = b[i]; i += 1
        if kind(x) not in ('set', 'word') or x == 'none': return i
        if kind(x) == 'set' or x == 'return': return self.skip(b, i)
        if x == 'set' and is_lit(b, i): return self.skip(b, i + 1)
        t, v = self.what(x); n = {'raise': 1, 'create-sin': 3}.get(x, 0) if not t else 0
        if t == 'function': n = len(self.u.src.functions[v][0])
        if t in ('native', 'loop'): n = {'print': 1, 'either': 3, 'loop/range': 4, 'block-len': 1}.get(v, 2)
        if t == 'global' and v in self.u.src.masm and not isinstance(self.u.src.masm[v], str): n = self.u.src.masm[v][0]
        for _ in range(n): i = self.skip(b, i)
        return i

    def hide(self): self.hidden += 1; self.most_hidden = max(self.most_hidden, self.hidden); return self.u.places.get(self.name, 0) + self.hidden - 1

    def do_repeat(self, op, b, i):
        own = len(self.before) - 1; i = self.value(b, i); body = self.literal(b, i, op); self.d -= 1; self.check(op, (self.k, self.known))
        n = self.hide(); top, out = self.label(), self.label(); self.at(n); self.say('!')

        def inside():
            self.say('%s:' % top); self.at(n); self.say('@ LIT 0 GT ZBRANCH %s' % out)
            self.at(n); self.say('@ LIT 16 SUB'); self.at(n); self.say('!'); self.within('repeat', b, i + 1, own, lambda: self.body_of(body), n, body); self.say('BRANCH %s' % top)
        self.loop(body, inside); self.say('%s: NONE' % out); self.hidden -= 1; self.got(1); return i + 1

    def do_range(self, op, b, i):
        if not is_lit(b, i) or len(b[i]) < 2: raise No('loop/range needs a word written out')
        own = len(self.before) - 1; word = b[i]; self.before.append(word); w = word[1:]
        if '/' in w or w[-1] == ':': raise No('loop/range with ' + w)
        if w in self.params: v = w
        elif w in self.u.src.functions or w in NATIVE + LOOP + KEYWORD + OTHERS: raise No('assigns %s' % w)
        else: v = w
        i = self.value(b, i + 1); self.old(); one = self.k; i = self.value(b, i); two = self.k; body = self.literal(b, i, op); self.d -= 2; self.check(op, (one, None), (two, None))
        n = self.hide(); m = self.hide(); top, out = self.label(), self.label()
        self.at(m); self.say('!'); self.at(n); self.say('!'); t = w in self.u.src.data and w not in self.params

        def inside():
            if not t: self.whole.discard(v)
            self.say('%s:' % top); self.at(n); self.say('@'); self.at(m); self.say('@ LT ZBRANCH %s' % out); self.at(n); self.say('@')
            if t: self.u.plain(w); self.say('LIT {slot:%s} !' % w)
            else: self.new_var(v); self.join(v, 0); self.bind(v); self.whole.add(v)
            self.at(n); self.say('@ LIT 16 ADD'); self.at(n); self.say('!'); self.within('range', b, i + 1, own, lambda: self.body_of(body), word, n, m, body); self.say('BRANCH %s' % top)
        before = v in self.whole; self.loop(body, inside)
        if before and not t and v not in self.assigned(body): self.whole.add(v)                 # an integer before, and only integers given to it
        self.say('%s: NONE' % out); self.hidden -= 2; self.got(1); return i + 1


class Unit:
    def __init__(self, text, partial, libraries=(), users=None):
        self.text, self.libraries, self.src = text, libraries, Source(text, libraries); self.why = {}
        self.users = users                                               # the texts whose functions call this unit's, if it is sealed; else None
        self.leaves = set(); self.blocks_by_id = {}; self.data = self.src.data; every = dict(self.src.functions)
        while True:
            try_ = [n for n in every if n not in self.why]; self.kind, self.result, self.unset, self.calls, self.places = {}, {}, set(), {}, {}; self.blocks = set(); self.keeps = set(); self.leaves = set(); before = len(self.why)
            while True:
                self.changed = False; self.labels = 0; self.errors = {}; self.guards, self.plains, self.runs = [], [], set(); self.texts = []; self.fixed = {}; self.out = []; self.fns = {}
                for n in try_:
                    if n in self.why: continue
                    try: f = Fn(self, n); f.go()
                    except No as e: self.why[n] = str(e); continue
                    self.fns[n] = f; self.out += f.out
                    if self.places.get(n) != len(f.vars): self.places[n] = len(f.vars); self.changed = True
                if not self.changed or len(self.why) > before: break
            for n in try_:
                for c in sorted(self.calls.get(n, ())):
                    if c in self.why and n not in self.why: self.why[n] = 'calls %s, which is not compiled' % c
            if len(self.why) == before: break
        self.every = every; self.out = []
        self.turns = set()
        for n, f in self.fns.items():
            back = {g for g in self.calls.get(n, ()) if n in self.reach([g])}; f.settle(back); self.out += f.out
            if back: self.turns.add(n)

    def fixed_block(self, x, copy):
        """The words that find this block again in the function it is written in: its length, and the way to it.  A string takes two places, `set 'x` one"""
        def places(b): return sum(1 + (kind(y) == 'string') - (y == 'set' and is_lit(b, i + 1)) for i, y in enumerate(b))
        def way(b):
            for i, y in enumerate(b):
                if y is x: return [places(b[:i])]
                if isinstance(y, Block):
                    w = way(y)
                    if w: return [places(b[:i])] + w
        f = self.fixed[id(x)]; return ['g2m/fixed', ':' + f + copy, str(places(x)), Block(map(str, way(self.src.functions[f][1])))]

    def reach(self, names):
        names = set(names); todo = list(names)
        while todo: new = self.calls.get(todo.pop(), set()) - names; names |= new; todo += new
        return names

    def label(self): self.labels += 1; return 'L%d' % self.labels
    def entry(self, f): return 'F%d' % (list(self.src.functions).index(f) + 1)
    def guard(self, w):
        if w not in self.guards: self.guards.append(w)
    def plain(self, w):
        if w not in self.plains: self.plains.append(w)
    def error(self, word):
        if word not in self.errors: self.errors[word] = 'E%d' % (len(self.errors) + 1)
        return self.errors[word]

    def stubs(self):
        """What the reads of variables without a value jump to"""
        return ' '.join('%s: LIT {word:%s} LIT SCRATCH_A ! LIT 128 BRANCH {raise}' % (l, w) for w, l in self.errors.items()).split()


def operations(words):
    """The words in twos: an operation and its operand, '' if it has none, None for a label"""
    out = []; i = 0
    while i < len(words):
        w = words[i]
        if w[-1] == ':': out.append((w[:-1], None)); i += 1
        elif w[:5] == 'SITE:': out[-1] += w[5:],; i += 1               # a third part: where compiled code may be left
        elif w in OPERAND or w in ('INT', 'ARITY'): out.append((w, words[i + 1])); i += 2
        else: out.append((w, '')); i += 1
    return out


def cell(op): return op[0] == 'LIT' and (op[1][:3] == '{v:' or op[1][:6] == '{slot:' or op[1] == 'SCRATCH_A')


def shorter(ops):
    """What does nothing is left out.  Each operation is looked at once, with those kept just before it"""
    out = []; get, put = ('@', ''), ('!', '')
    for op in ops:
        w, a = op[:2]; back = lambda n: out[-n] if len(out) >= n else ('', '')
        if a is None:                                                    # a jump to where it goes anyway
            n = 1
            while back(n)[1] is None: n += 1
            if back(n) == ('BRANCH', w): del out[-n]
        elif back(1)[0] in ('BRANCH', 'GO'): continue                    # nothing comes here
        elif w == 'DROP':
            if back(1)[0] in ('INT', 'NONE', 'DUP') or back(1) == ('LIT', '-1'): out.pop(); continue
            if back(1) == get and cell(back(2)): del out[-2:]; continue
            if back(1) == put and cell(back(2)):                         # a value given to a variable and not used further
                if back(3) == ('DUP', ''): del out[-3]; continue
        elif op == get and cell(back(1)):
            v = back(1)
            if back(2) == put and back(3) == v: out[-3:] = [('DUP', ''), v, put]; continue
            if back(2) == get and back(3) == v: out[-1:] = [('DUP', '')]; continue
        elif op == put and cell(back(1)) and back(2) == get and back(3) == back(1): del out[-3:]; continue
        elif w == 'ZBRANCH' and back(1) == ('MUL', '') and back(2) == ('LIT', '16'): del out[-2:]
        out.append(op)
    return out


def chunks(words):
    """The code in pieces that masm takes: at most 511 tokens, 64 labels and 128 references each"""
    pieces = [[]]; tokens = labels = refs = 0
    for item in shorter(operations(words)):
        w = item[0]; n = 1 + (item[1] not in (None, '')) + 2 * (w in ('JSR', 'GO'))
        if tokens + n > 500 or labels > 60 or refs > 120: pieces.append([]); tokens = labels = refs = 0
        pieces[-1].append(item); tokens += n; labels += item[1] is None; refs += w in ('ZBRANCH', 'BRANCH', 'CALL', 'JSR')
    return pieces


def size(op): return 0 if op[1] is None else SIZE.get(op[0], 2)


class Writer:
    """The file: masm in pieces, then the addresses to fill in, then the functions"""
    def __init__(self, u):
        self.u = u; self.lines = []; names = list(u.fns); self.base = names[0]; words = u.out + u.stubs(); pieces = chunks(words); self.place = {}; self.at_site = {}
        for p, piece in enumerate(pieces):                     # a piece must not run past its end
            if p + 1 < len(pieces):
                l = 'P%d' % (p + 2); pieces[p + 1].insert(0, (l, None))
                if piece[-1][0] not in ('EXIT', 'BRANCH', 'GO'): piece.append(('BRANCH', l))
            at = 0
            for op in piece:
                if op[1] is None: self.place[op[0]] = (p, at)
                at += size(op)
        self.cells = sum(size(op) for piece in pieces for op in piece); self.fill = []
        say = self.lines.append
        say(';; made by glon-to-masm; do not edit.  Load it after its source.')
        say(';; source %s' % hashlib.sha256(u.text.encode('latin-1')).hexdigest())
        for t in u.libraries: say(';; with %s' % hashlib.sha256(t.encode('latin-1')).hexdigest())
        for t in u.users or (): say(';; for %s' % hashlib.sha256(t.encode('latin-1')).hexdigest())
        self.sealed = u.users is not None; self.open = {x for t in u.users or () for x in every_word(read(t))}
        for p, piece in enumerate(pieces): say('do ['); say('%s: masm 0 [' % self.piece(p)); self.masm(p, piece); say(']'); say(']')
        for n in names:
            if not self.sealed or n in self.open: say('do ['); self.function(n); say(']')
        self.link(names)

    def piece(self, p): return '%s.%d' % (self.base, p + 1)

    def masm(self, p, piece):
        at = 0; row = []
        for op in piece:
            if op[1] is None: self.lines += [' '.join(row)] if row else []; row = [op[0] + ':']; continue
            a = op[1]
            if op[0] == 'GO': row.append('LIT REG_IP !')
            else:
                k = at + OPERAND.get(op[0], 0); far = a and (a[0] == '{' or op[0] in ('ZBRANCH', 'BRANCH', 'JSR') and self.place[a][0] != p)
                if op[0] == 'JSR': self.fill.append((self.piece(p), at + 1, '.%d' % (at + 7)))
                if op[2:]: self.at_site[op[2]] = p, at + 7
                if far: self.fill.append((self.piece(p), k, a[1:-1] if a[0] == '{' else '@' + a)); a = '0'
                row.append(('LIT 0 BRANCH' if op[0] == 'JSR' else op[0]) + (' ' + a if a else ''))
            at += size(op)
            if len(row) >= 16: self.lines.append(' '.join(row)); row = []
        if row: self.lines.append(' '.join(row))

    def function(self, n):
        """The word the evaluator calls, a copy of the source, and the function's new body"""
        f = self.u.fns[n]; k = len(f.params); say = self.lines.append; self.cells += 7
        say('%s.in: masm %d [ LIT 0 BRANCH 0 ]' % (n, k))
        if not self.sealed: say('%s.copy: func [%s] %s' % (n, ' '.join(f.params), self.source(f, f.body)))
        say('%s.stub: func [%s] [%s]' % (n, ' '.join('p%d' % (j + 1) for j in range(k)), ' '.join([n + '.in'] + [':p%d' % (j + 1) for j in range(k)])))
        if not self.sealed: say('%s.again: [invoke g2m/pick %s.table :%s.copy%s]' % (n, self.base, n, (' g2m/arg %d' % (k + 1)) * k))

    def source(self, f, b):
        """A body again, with each name written so that it means what it was taken to mean"""
        out = []; skip = False
        for i, x in enumerate(b):
            if skip: skip = False; out.append(x); continue
            t = kind(x)
            if t == 'block': out.append(self.source(f, x)); continue
            if t in ('number', 'string', 'lit') or x in ('none', 'return'): out.append(x if t != 'number' else str(int(x))); continue
            if x == 'set' and is_lit(b, i + 1): out.append(x); skip = True; continue
            a, z = ':' * (t == 'get'), ':' * (t == 'set'); t, v = f.what(bare(x))
            out.append("set '%s" % v if z and t == 'global' else a + v + z)
        return '[%s]' % ' '.join(out)

    def depth(self):
        """The data stack that calls need, one in another, until a function that looks itself if there is room: one that may be called again before it is finished"""
        u = self.u; own = {n: f.deepest + f.saved + 3 for n, f in u.fns.items()}; need = dict(own); more = True
        while more:
            more = False
            for n in u.fns:
                for g in u.calls.get(n, ()):
                    if g not in u.turns and own[n] + need[g] > need[n]: need[n] = own[n] + need[g]; more = True
        return max(need.values())

    def link(self, names):
        u, say = self.u, self.lines.append; params = set()
        locals_ = sorted({v for f in u.fns.values() for v in f.vars if v not in f.params})
        leaves = [n for n in names if n in u.leaves]; kept = sum(u.fns[n].size for n in leaves)
        if self.sealed: leaves = []
        depth = self.depth() + (kept + 5 if leaves else 0); number = {n: i for i, n in enumerate(names)}
        say('do ['); say('%s.table: g2m/unit %d [%s] [%s] [%s] [%s]' % (self.base, depth, ' '.join(sorted(u.guards) + ['create-sin', 'raise'] + names),
                                                                             ' '.join(sorted(u.plains)), ' '.join(locals_), ' '.join(names))); say(']')
        entries = []
        for n in names:
            f = u.fns[n]; p, off = self.place[u.entry(n)]; size = f.size; kinds = ' '.join('%d' % min(1, u.kind.get((n, x), 0)) for x in f.params)
            if self.sealed: entries.append('g2m/sealed-entry %d %s.table %d [%s] + g2m/code :%s %d' % (number[n], self.base, size, kinds, self.piece(p), off))
            else: entries.append('%s.entry: g2m/entry %s.table %d [%s] + g2m/code :%s %d %s.again' % (n, self.base, size, kinds, self.piece(p), off, n))
            if self.sealed and n not in self.open: continue
            entries.append('g2m/put :%s.in 1 %s' % (n, 'g2m/record-at %d' % number[n] if self.sealed else '+ 1 g2m/at %s.entry' % n)); entries.append('g2m/put :%s.in 3 g2m/code :g2m/enter' % n)
        self.does(entries)
        many, single = {}, []
        for code, at, what in self.fill:
            if what[0] == '@': p, off = self.place[what[1:]]; base = 'g2m/code :' + self.piece(p)
            elif what[0] == '.': base = 'g2m/code :' + code; off = int(what[1:])
            elif what[:2] == 'v:': f, v = what[2:].split(':'); f = u.fns[f]; base = 'g2m/record-at %d' % number[f.name] if self.sealed else '+ 1 g2m/at %s.entry' % f.name; off = 4 + len(f.params) + (f.size - 1 if v == 'r' else int(v))
            elif what[:5] == 'slot:': base = "g2m/slot '" + what[5:]; off = 0
            elif what[:5] == 'masm:': base = 'g2m/code :' + what[5:]; off = 0
            elif what[:5] == 'word:': single.append("g2m/put-word :%s %d '%s" % (code, at, what[5:])); continue
            elif what[:5] == 'text:': single.append('g2m/text :%s %d %s' % (code, at, u.texts[int(what[5:])])); continue
            elif what[:6] == 'fixed:': x = u.blocks_by_id[int(what[6:])]; w = u.fixed_block(x, ''); single.append('g2m/fixed-in :%s %d %s %s %s [%s]' % (code, at, *w[:3], ' '.join(w[3]))); continue
            elif what == 'floor': base = '+ 33 g2m/words-at'; off = 0
            else: base = 'g2m/code :g2m/' + what; off = 0
            many.setdefault((code, base), []).append('%d %d' % (at, off))
        for (code, base), cells in many.items():
            for i in range(0, len(cells), 200): single.append('g2m/address :%s %s [ %s ]' % (code, base, ' '.join(cells[i:i + 200])))
        self.does(single)
        if leaves: self.leaving(leaves, kept)
        # not mk-string because of a string: a source may define it, and it is looked at as a loop is
        self.does(["g2m/check-masm '%s :%s %d" % (w, w, u.src.masm[w][0]) for w in sorted(u.runs)] + ([] if self.sealed else ["g2m/check '%s :%s :%s.copy" % (n, n, n) for n in names])
                  + ['g2m/seal %s.table :%s :%s' % (self.base, n, n + '.stub' if n in self.open else 'g2m/sealed') if self.sealed else 'g2m/install %s.table :%s :%s.copy :%s.stub' % (self.base, n, n, n) for n in names] + ['none'])

    def leaving(self, leaves, cells):
        """What link.glon needs to leave compiled code: the cells of each function, and each place"""
        u, t = self.u, self.base; base = 0; lines = ['%s.keeps: g2m/table %d' % (t, 2 * len(leaves) + 1), 'g2m/keeps-at %s.table %s.keeps' % (t, t)] + ['g2m/keep-cells %s.keeps %s.entry %d' % (t, n, u.fns[n].size) for n in leaves]
        self.does(lines + ['g2m/was.%s: :%s' % (w, w) for w in sorted(u.runs)])
        for n in leaves:
            f = u.fns[n]
            for i, (level, before, b, j, depth, call, under, sure) in enumerate(f.sites):
                if '%s:%d' % (n, i) not in self.at_site: continue                 # in code that is never reached, and was left out
                p, at = self.at_site['%s:%d' % (n, i)]; rest = f.rest(i); saved = f.order(f.wanted.get(call[0], ())) if call else []; self.lines.append('do [')
                if rest: self.lines.append('%s.rest%d: func [g2m-v g2m-s g2m-c] %s' % (n, i + 1, self.source(f, rest)))
                self.lines.append('g2m/sites: reduce [ g2m/sites + g2m/code :%s %d %d %d %d [%s] %d %d %s [%s] ]' % (self.piece(p), at, base, cells, depth + f.counted(under),
                    ' '.join(str(f.size - 1 if v == 'r' else int(v)) for v in saved), call[1] if call and saved and call[0] in f.late else 0, f.size - 1, ':%s.rest%d' % (n, i + 1) if rest else 'none', f.under_way(i))); self.lines.append(']')
            base += f.size

    def does(self, lines):
        """The reader takes at most 512 values in a block: none of these lines has more than 10, and the entry of a function 22 in three, or 9 in one if the unit is sealed"""
        most = 50 if self.sealed else 60
        for i in range(0, len(lines), most): self.lines += ['do ['] + lines[i:i + most] + [']']


def main():
    a = sys.argv[1:]; libraries = []; users = None; partial = '--partial' in a; a = [x for x in a if x != '--partial']; text = lambda f: open(f, 'rb').read().decode('latin-1')
    while '--with' in a[:-1]: i = a.index('--with'); libraries.append(text(a[i + 1])); del a[i:i + 2]
    while '--sealed-for' in a[:-1]: i = a.index('--sealed-for'); users = (users or []) + [text(a[i + 1])]; del a[i:i + 2]
    if len(a) != 2: sys.exit(__doc__)
    try: u = Unit(text(a[0]), partial, libraries, users)
    except No as e: sys.exit('%s: %s' % (a[0], e))
    for n in u.every:
        if n in u.why: print('%s: not compiled: %s' % (n, u.why[n]))
    if not u.every: sys.exit('no functions')
    if u.why and not partial: sys.exit(1)
    if not u.fns: sys.exit('nothing to compile')
    w = Writer(u); text = ('\n'.join(w.lines) + '\n').encode('latin-1'); at = text.index(b'\n', text.index(b';; source')) + 1
    open(a[1], 'wb').write(text[:at] + b';; content ' + hashlib.sha256(text).hexdigest().encode() + b'\n' + text[at:])
    print('%d of %d functions compiled, %d cells of code' % (len(u.fns), len(u.every), w.cells))


if __name__ == '__main__': main()
