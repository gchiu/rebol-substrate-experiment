#!/usr/bin/env python3
"""image.py GLON IN.masm.glon OUT.module.glon -- makes a compiled file into a module, for modules.glon: its masm words become numbers.
GLON is the program that will load it: the numbers are right for that one only, and the module checks it.

Nothing here knows how masm is assembled.  GLON itself reads the masm words twice, the second time after 1,000 cells of other code, and the cells are
printed: those that are 1,000 more the second time are addresses in the code."""
import os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); MOVE = 1003                    # 59 times EXIT
# a cell, in three parts of 30 bits: on Windows S1 prints only the low 32 bits of a number
SHOW = 'g2m-show: masm 1 [ LIT 16 DIV @ DUP LIT 1073741824 DIV LIT 1073741824 DIV PRINT DUP LIT 1073741824 DIV LIT 1073741824 MOD PRINT LIT 1073741824 MOD PRINT ARITY 0 EXIT ]'
WORD = re.compile(r'^(\S+): masm (\d) \[(.*?)\]$', re.M | re.S)
PROBES = [('g2m/put-number', 25), ('g2m/run', 10)]                                                       # scratch cells and EXIT; registers


def cells(glon, words, sizes, move):
    with tempfile.TemporaryDirectory() as d:
        f = []
        def add(t): f.append('%s/%d.glon' % (d, len(f))); open(f[-1], 'w').write('[ %s none ]\n' % t)
        add(SHOW)
        if move: add('g2m-move: masm 0 [ %s ]' % ' '.join(['EXIT'] * 59))
        for n, a, code in words: add('%s: masm %s [%s]' % (n, a, code))
        for n, size in [(n, sizes[n]) for n, _, _ in words] + PROBES: add("g2m-a: g2m/code :%s g2m-i: 0 loop/while [ < g2m-i %d ] [ g2m-show + g2m-a g2m-i g2m-i: + g2m-i 1 ]" % (n, size))
        p = subprocess.run([glon, UP + '/support.glon', UP + '/link.glon', *f], capture_output=True, text=True); assert p.returncode == 0, p.stderr
        out = [int(x) for x in p.stdout.splitlines() if re.fullmatch(r'-?\d+', x)]; out = [((a << 30) + b << 30) + c for a, b, c in zip(*[iter(out)] * 3)]; at = 0; got = {}
        for n, size in [(n, sizes[n]) for n, _, _ in words] + PROBES: got[n] = out[at:at + size]; at += size
        assert at == len(out), (at, len(out)); return got


def size(code):
    sys.path.insert(0, UP); import reference as r
    n = 0; w = code.split(); i = 0
    while i < len(w):
        if w[i][-1] == ':': i += 1; continue
        n += r.SIZE.get(w[i], 2); i += 2 if w[i] in ('LIT', 'INT', 'ARITY', 'ZBRANCH', 'BRANCH', 'CALL') else 1
    return n


def parted(words, sizes, most=1500):
    out = [[]]; n = 0
    for w in words:
        if n + sizes[w[0]] > most and out[-1]: out.append([]); n = 0
        out[-1].append(w); n += sizes[w[0]]
    return out


def block(x): return '[ %s ]' % ' '.join(map(str, x))


def main():
    glon, given, made = sys.argv[1:]; text = open(given).read(); words = WORD.findall(text); sizes = {n: size(c) for n, _, c in words}
    a, b, begins = {}, {}, {}
    # what GLON has room for at a time: a large module is read in parts
    for part in parted(words, sizes): a.update(cells(glon, part, sizes, False)); b.update(cells(glon, part, sizes, True)); begins.update(starts(glon, part))
    name = re.search(r'^(\S+)\.table: g2m/unit', text, re.M)[1]; big = 2 ** 59
    # where each word begins in the first run: the least address of its own code cannot be seen, so it is asked for by a word with a label at its start
    total = sum(sizes.values())
    parts = ['do [\n%s\ng2m/module \'%s %d\n]' % ('\n'.join('g2m/made-for? :%s %s' % (n, block(a[n])) for n, _ in PROBES), name, total)]

    def piece(m):
        n, arity, _ = m.groups(); x, y = a[n], b[n]; moved = [i for i in range(len(x)) if x[i] != y[i]]; assert all(y[i] - x[i] == MOVE for i in moved), n
        plain = [0 if i in moved or abs(v) >= big else v for i, v in enumerate(x)]; wide = [(i, v // 16) for i, v in enumerate(x) if abs(v) >= big]; assert all(x[i] % 16 == 0 for i, _ in wide), n
        out = ["%s: none" % n, "g2m/piece '%s %s %d" % (n, arity, len(x))] + ['g2m/cells :%s %d %s' % (n, i, block(plain[i:i + 200])) for i in range(0, len(x), 200)]
        out += ['g2m/values :%s %s' % (n, block(sum(wide[i:i + 100], ()))) for i in range(0, len(wide), 100)]; pairs = [(i, x[i] - begins[n]) for i in moved]
        return '\n'.join(out + ['g2m/address :%s g2m/code :%s %s' % (n, n, block(sum(pairs[i:i + 100], ()))) for i in range(0, len(pairs), 100)])
    text = re.sub(r'\A(.*?)(?=^do \[)', lambda m: m[1].replace('do not edit.', 'do not edit.  Then image made it a module.') + parts[0] + '\n', text, count=1, flags=re.M | re.S)
    head, rest = text.split(parts[0]); text = head + parts[0] + WORD.sub(piece, rest); assert text.rstrip().endswith('none\n]'); text = text.rstrip()[:-len('none\n]')] + 'g2m/ready %s.table\nnone\n]\n' % name
    open(made, 'w').write(text); print('%d masm words, %d cells of code' % (len(words), total))


def starts(glon, words):
    with tempfile.TemporaryDirectory() as d:
        f = []
        def add(t): f.append('%s/%d.glon' % (d, len(f))); open(f[-1], 'w').write('[ %s none ]\n' % t)
        add(SHOW)
        for n, a, code in words: add('%s: masm %s [%s]' % (n, a, code))
        for n, _, _ in words: add('print g2m/code :' + n)
        p = subprocess.run([glon, UP + '/support.glon', UP + '/link.glon', *f], capture_output=True, text=True); assert p.returncode == 0, p.stderr
        return dict(zip([n for n, _, _ in words], [int(x) for x in p.stdout.splitlines() if re.fullmatch(r'\d+', x)]))


main()
