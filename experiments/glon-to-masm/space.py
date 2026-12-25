#!/usr/bin/env python3
"""space.py FILE.glon ... -- what the cells of the generated code are for, function by function added up"""
import collections, re, sys
import reference as r
KINDS = [('a call', r'CALL F\d+'), ('a call into support.glon', r'CALL \{\w+\}'), ('calls and exits', r'EXIT|CALL \S+'),
         ('room for another call?', r'LIT SCRATCH_F @ LIT REG_RP @ LE ZBRANCH \{deep\}'), ('making and leaving the frame', r'LIT REG_RP @ LIT \d+ (?:SUB|ADD) LIT REG_RP !'),
         ('reading and writing variables', r'LIT REG_RP @ LIT \d+ ADD [@!]'), ('operands to and from SCRATCH', r'LIT SCRATCH_[AB] [@!]'),
         ('is it an integer?', r'LIT 16 MOD LIT 0 EQ ZBRANCH \S+'), ('RV_SITE, for return', r'LIT \S+ LIT 24619 !|LIT 24619 @ LIT \S+ EQ ZBRANCH \S+'),
         ('did it overflow?', r'DUP LIT -?\d{10,} [LG]E ZBRANCH \S+|INT \S+ [LG]E ZBRANCH E\d+|INT 536870912 DIV LIT 0 EQ ZBRANCH \S+'),
         ('tags, off and on', r'LIT 16 (?:DIV|MUL)'), ('jumps', r'Z?BRANCH \S+'), ('constants', r'(?:LIT|INT) \S+|NONE'), ('the operation itself', r'\S+')]
TEXT = re.compile('|'.join('(?P<k%d>%s)(?= |$)' % (i, p) for i, (_, p) in enumerate(KINDS)))


def cells(text):
    w = text.split(); n = i = 0
    while i < len(w): n += r.SIZE.get(w[i], 2); i += 2 if w[i] in r.OPERAND or w[i] in ('INT', 'ARITY') else 1
    return n


def spent(source):
    u = r.Unit(open(source, encoding='latin-1').read(), True); c = collections.Counter()
    for part in ([' '.join(u.out)] if u.fns else []):
        for m in TEXT.finditer(re.sub(r'\S+: ?', '', part)): c[KINDS[int(m.lastgroup[1:])][0]] += cells(m[0])
    if u.fns: c['errors'] = cells(re.sub(r'\S+: ?', '', ' '.join(u.stubs()))); w = r.Writer(u); c['the words the evaluator calls'] = w.cells - sum(c.values())
    return c, len(u.fns)


def main():
    total = collections.Counter(); n = 0
    for f in sys.argv[1:]: c, k = spent(f); total += c; n += k
    t = sum(total.values()); print('%d functions, %d cells, %.0f each\n\n| | cells | |\n|---|---|---|' % (n, t, t / n))
    for k, v in total.most_common(): print('| %s | %d | %.1f%% |' % (k, v, 100 * v / t))


main()
