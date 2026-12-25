#!/usr/bin/env python3
"""translate.py OUT.h --evaluator IMAGE [NAME=IMAGE ...]   S1 code as C, for s1_aot.c
translate.py OUT.h --programs FILE                         the same from a test harness's programs

An IMAGE is what code_dump.c wrote: the end of the code, then the cells from 256 up to
it.  The first has Glon's evaluator alone; the others, one for each application of the
package, also have that application's masm behind it.  They may hold different code at the
same address: each becomes a block of its own, equal ones become one.

A block runs from an address something may jump to, up to a conditional branch, a store to
M[0] or M[1], HALT, or a HOST id above 11.  Within it IP is known, SP moves once, and a
value both written and used again need not be read again.  Every cell S1 writes is written.
A block says nothing about when it may run: s1_aot.c compares its cells with M.

The same images give the same file, byte for byte: nothing else goes into it but this
program's own text, by its hash."""
import hashlib, sys

BASE = 256
LIT, DUP, DROP, FETCH, STORE, ZBRANCH, HOST, HALT = range(8)
TWO = (LIT, ZBRANCH, HOST)
ADD, SUB, MUL, DIV, MOD, NEG = range(6)
ARITH = {ADD: 'W_ADD(%s, %s)', SUB: 'W_SUB(%s, %s)', MUL: 'W_MUL(%s, %s)', DIV: '%s / %s', MOD: '%s %% %s',
         6: '%s == %s', 7: '%s != %s', 8: '%s < %s', 9: '%s > %s', 10: '%s <= %s', 11: '%s >= %s'}


def read(name):
    v = [int(x) for x in open(name).read().split()]
    if len(v) - 1 != v[0] - BASE: sys.exit(name + ': not a code image')
    return dict(enumerate(v[1:], BASE)), v[0]


def read_programs(name):
    """The programs of a test harness: P id start, `address value` for each cell that is not 0, E."""
    cells = {}
    for line in open(name):
        w = line.split()
        if w[0] == 'P': cells = {}
        elif w[0] == 'E':
            end = max([a for a in cells if BASE <= a < 8192] + [BASE]) + 1
            yield {a: cells.get(a, 0) for a in range(BASE, end)}, end
        else: cells[int(w[0])] = int(w[1])


def size(op): return 2 if op in TWO else 1


def leaders(code, end):
    """Where a block starts.  Missing one, or one too many, costs speed only."""
    at, ins, before = BASE, [], {}
    while at < end:
        op = code[at]
        if not 0 <= op <= 7 or at + size(op) > end: at += 1; continue
        ins.append(at); before[at + size(op)] = at; at += size(op)
    known, lead = set(ins), {BASE}
    for a in ins:
        op = code[a]; after = a + size(op)
        if op in (LIT, ZBRANCH) and code[a + 1] in known: lead.add(code[a + 1])
        if op in (ZBRANCH, HALT) or op == HOST and not 0 <= code[a + 1] <= 11: lead.add(after)
        if op == STORE:
            p = before.get(a)
            if p is None or code[p] != LIT or code[p + 1] in (0, 1): lead.add(after)
    return lead & known


def c(v): return '(%d)' % v if v > -2**31 else 'INTPTR_MIN' if v == -2**63 else '((cell)%dLL)' % v


class Block:
    """( the stack ) `held` are the values pushed and not yet taken, `down` how many cells of
    the stack it found were taken.  Every held value is also in its cell of M."""
    def __init__(self, code, end, lead, start):
        self.start, self.text, self.held, self.down, self.up, self.names = start, [], [], 0, 0, 0
        self.jumps = []
        a = start
        while True:
            if a != start and a in lead: self.go(a); break
            op = code.get(a)
            if op is None or not 0 <= op <= 7 or a + size(op) > end:
                self.hand_over(a); break
            self.at = a
            if self.one(op, code.get(a + 1), a + size(op)): a += size(op); break
            a += size(op)
        self.end = a
        self.cells = tuple(code[i] for i in range(start, a))

    def off(self): return self.down - len(self.held)
    def say(self, s): self.text.append(s)
    def name(self): self.names += 1; return 't%d' % self.names

    def push(self, x):
        self.held.append(x); self.up = max(self.up, -self.off())
        self.say('M[sp + %d] = %s;' % (self.off(), x if isinstance(x, str) else c(x)))

    def pop(self):
        if self.held: return self.held.pop()
        t = self.name(); self.say('cell %s = M[sp + %d];' % (t, self.down)); self.down += 1
        return t

    def go(self, a):
        """A jump to a known address; linked to a block when all are known."""
        self.say('sp += %d;' % self.off()); self.jumps.append(len(self.text)); self.say(a)

    def hand_over(self, a, off=None): self.say('HAND_OVER(%d, %d);' % (a, self.off() if off is None else off))

    def one(self, op, arg, after):
        """One instruction; true if it ends the block."""
        a0, off0 = self.at, self.off()
        s = lambda x: x if isinstance(x, str) else c(x)
        careful = 'HAND_OVER(%d, %d);' % (a0, off0)
        if op == LIT: self.push(arg)
        elif op == DUP:
            x = self.pop(); self.held.append(x); self.push(x)
        elif op == DROP:
            if self.held: self.held.pop()
            else: self.down += 1
        elif op == FETCH:
            x = self.pop()
            if x == 0: self.push(after)                         # IP, already past this instruction
            elif x == 1:                                        # SP, with the address taken
                t = self.name(); self.say('cell %s = sp + %d;' % (t, self.off())); self.push(t)
            else:
                t = self.name()
                self.say('if (ODD(!PLAIN(%s))) %s' % (s(x), careful))
                self.say('cell %s = M[%s];' % (t, s(x))); self.push(t)
        elif op == STORE:
            x = self.pop(); v = self.pop()
            if x == 0:
                if isinstance(v, str): self.say('sp += %d; GO_ANY(%s);' % (self.off(), v))
                else: self.go(v)
                return True
            if x == 1:
                self.say('sp = %s; GO_ANY(%d);' % (s(v), after)); return True
            if not isinstance(x, str) and 2 <= x < BASE: self.say('M[%d] = %s;' % (x, s(v)))
            else:
                # a store over a value still held must be seen by whoever takes it: careful() does it
                hit = ' || (ucell)(%s - (sp + %d)) < %d' % (s(x), self.off(), len(self.held)) if self.held else ''
                self.say('if (ODD(!FREE(%s)%s)) %s' % (s(x), hit, careful))
                self.say('M[%s] = %s;' % (s(x), s(v)))
        elif op == ZBRANCH:
            x = self.pop()
            self.say('sp += %d;' % self.off())
            self.say('if (%s == 0)' % s(x)); self.jumps.append(len(self.text)); self.say(arg)
            self.jumps.append(len(self.text)); self.say(after)
            return True
        elif op == HOST:
            if arg == NEG:
                x = self.pop(); t = self.name(); self.say('cell %s = W_SUB(0, %s);' % (t, s(x))); self.push(t)
            elif 0 <= arg <= 11:
                b = self.pop(); x = self.pop(); t = self.name()
                if arg in (DIV, MOD) and (isinstance(b, str) or b in (0, -1)):
                    self.say('if (ODD((ucell)%s + 1 <= 1)) %s' % (s(b), careful))
                self.say('cell %s = %s;' % (t, ARITH[arg] % (s(x), s(b)))); self.push(t)
            else: self.hand_over(a0, off0); return True
        else:
            self.say('ip = %d; sp += %d; SYNC(ip, sp); return;' % (after, self.off())); return True
        return False


def main():
    out, args = sys.argv[1], sys.argv[2:]
    if args[:1] == ['--programs']: images = [('program', code, end) for code, end in read_programs(args[1])]; base = 0
    elif args[:1] == ['--evaluator'] and len(args) > 1:
        images = [('evaluator', *read(args[1]))]; base = images[0][2]
        for a in args[2:]:
            name, eq, file = a.partition('=')
            if not eq or not name.replace('-', '').replace('_', '').isalnum(): sys.exit(a + ': not NAME=IMAGE')
            code, end = read(file)
            if end < base or any(code[i] != images[0][1][i] for i in range(BASE, base)):
                sys.exit(name + ': its evaluator is not the one given; both must come from one build')
            images.append((name, code, end))
    else: sys.exit(__doc__)
    if len(images) > 32 and base: sys.exit('at most 31 applications')
    blocks, at, known, top = [], {}, {}, 0
    for number, (_, code, end) in enumerate(images):
        top = max(top, end)
        lead = leaders(code, end)
        for a in sorted(lead):
            b = Block(code, end, lead, a)
            if not b.cells: continue
            key = (a, b.cells)
            if key not in known:
                blocks.append(b); known[key] = b; b.n = len(blocks); b.images = 0; at.setdefault(a, []).append(b)
            if base: known[key].images |= 1 << number
    if len(blocks) > 65535: sys.exit('too many blocks')
    h = hashlib.sha256(open(__file__, 'rb').read().replace(b'\r\n', b'\n'))
    for name, code, end in images: h.update(('\0%s %d ' % (name, end) + ' '.join(str(code[i]) for i in range(BASE, end))).encode())

    def jump(a):
        there = at.get(a, [])
        return 'GO(%d, %d);' % (there[0].n, a) if len(there) == 1 else 'GO_ANY(%s);' % c(a)
    was = []
    with open(out, 'w', newline='\n') as f:
        w = lambda s: f.write(s + '\n')
        w('/* made by translate.py; do not edit */')
        w('#ifdef S1_AOT_TABLES')
        w('#define S1_AOT_ID "%s"' % h.hexdigest()[:16])
        w('enum { CODE_END = %d, EVALUATOR_END = %d, BLOCKS = %d, IMAGES = %d };' % (top, base, len(blocks), len(images) if base else 0))
        if any(not -2 ** 31 <= x < 2 ** 31 for b in blocks for x in b.cells): w('_Static_assert(sizeof(cell) == 8, "these numbers need cells of 64 bits");')
        w('static const struct { const char *name; int end; } image[] = { %s };' % ', '.join('{"%s", %d}' % (n, e) for n, _, e in images[:32]))
        w('static const struct s1_block block[BLOCKS + 1] = { {0, 0, 0, 0},')
        for b in blocks:
            w('  {%d, %d, %d, %#x},' % (b.start, len(b.cells), len(was), b.images)); was += b.cells
        w('};\nstatic const cell was[] = {')
        for i in range(0, len(was), 16): w('  ' + ', '.join(c(x) for x in was[i:i + 16]) + ',')
        w('};\n#else')
        for b in blocks:
            for i in b.jumps: b.text[i] = jump(b.text[i])
            w('case %d: BEGIN(%d, %d, %d, %d) {\n  %s }' % (b.n, b.n, b.start, b.up, b.down, '\n  '.join(b.text)))
        w('#endif')
    print('%s: %d cells of code, %d blocks, %s' % (h.hexdigest()[:16], top - BASE, len(blocks),
          'evaluator' + ''.join(', ' + n for n, _, _ in images[1:]) if base else '%d programs' % len(images)))


main()
