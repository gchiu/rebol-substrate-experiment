#!/usr/bin/env python3
"""pack.py GLON OUT-DIR NAME.glon NAME.masm.glon NAME.module.glon [...] -- modules as numbers, for unpack.glon: NAME.packed for each, and words.glon
with the words that any of them needs and places for its functions, which the reader reads once.  Give all versions that a running program will load; a
later one that needs no new word can be packed with --words OUT-DIR/words.glon before the first NAME.glon.  GLON is a run/glon of build.sh.

All functions of the source are in it: those that were compiled as the compiled file has them, the others as the source has them.  Its other globals are
not: a program that runs on keeps its state.

Nothing here knows how a function's text becomes cells.  GLON reads the functions, and the cells are printed: what a name in a function means, which
functions are inside which, and which blocks belong to a call are the reader's own answers."""
import os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H)
TOKEN = re.compile(r'"[^"]*"|;[^\n]*|\[|\]|[^\s\[\]]+')
# as image.py's: a cell in three parts of 30 bits, since S1 prints only the low 32 bits of a number on Windows
SHOW = '''[ g2m-show: masm 1 [ LIT 16 DIV @ DUP LIT 1073741824 DIV LIT 1073741824 DIV PRINT DUP LIT 1073741824 DIV LIT 1073741824 MOD PRINT LIT 1073741824 MOD PRINT ARITY 0 EXIT ]
g2m-tree: func [ g2m-b ] [ g2m-show g2m-b g2m-show + 1 g2m-b g2m-cells + 2 g2m-b g2m/number-at g2m-b ]
g2m-cells: func [ g2m-b g2m-n ] [ loop/while [ > g2m-n 0 ] [ g2m-show g2m-b either = 6 g2m/tag-at g2m-b [ g2m-tree * 16 / g2m/number-at g2m-b 16 ] [ none ] g2m-b: + g2m-b 1 g2m-n: - g2m-n 1 ] ]
none ]'''
WORD, INT, BLOCK, RAW, NEGATIVE, SITE, DEPENDENT = range(7)                    # what a number in the packed text stands for


class Atom(str): pass


def tokens(text): return [t for t in TOKEN.findall(text) if t[0] != ';']
def tree(ts):
    out = [[]]
    for t in ts:
        if t == '[': out.append([])
        elif t == ']': b = out.pop(); out[-1].append(b)
        else: out[-1].append(Atom(t))
    assert len(out) == 1; return out[0]
def said(x): return '[ %s ]' % ' '.join(map(said, x)) if isinstance(x, list) else x
def flat(x): return [y for z in x for y in flat(z)] if isinstance(x, list) else [x]


class Func:
    """func with both blocks written out, not within another"""
    def __init__(self, spec, body): self.text = 'func %s %s' % (said(spec), said(body)); self.words = flat(spec) + flat(body); self.funcs = 1 + self.words.count('func')


def found(b):
    out = []; i = 0
    while i < len(b):
        if b[i] == 'func' and isinstance(b[i + 1], list) and isinstance(b[i + 2], list): out.append(Func(b[i + 1], b[i + 2])); i += 3
        else: out.append(found(b[i]) if isinstance(b[i], list) else b[i]); i += 1
    return out


def functions(source):
    """NAME: func [...] [...] at the top of a source, in order"""
    t = tree(tokens(open(source).read()));
    if len(t) == 1 and isinstance(t[0], list): t = t[0]
    return [(t[i][:-1], [t[i + 1], t[i + 2], t[i + 3]]) for i in range(len(t) - 3) if isinstance(t[i], str) and t[i][-1] == ':' and t[i + 1] == 'func' and isinstance(t[i + 2], list) and isinstance(t[i + 3], list)]


def statements(source, masm, module):
    parts = [x for x in tree(tokens(open(module).read())) if x != 'do']; parts = parts[0] if len(parts) == 1 else parts; parts = [x for x in parts if x != 'do' and isinstance(x, list)]
    assert parts[0][0] == 'g2m/made-for?'
    copies = {n: tree(tokens(f)) for n, f in re.findall(r'^(\S+)\.copy: (func \[.*)$', open(masm).read(), re.M)}; own = []
    for name, f in functions(source):
        for w in ('masm', 'raw', 'vocabulary'):
            if w in flat(f): sys.exit('%s: %s in a function: load this module as source' % (name, w))
        own.append([Atom(name + ':')] + copies.pop(name, f))
    assert not copies, copies
    # done inside a function, NAME: would be a variable of that function's
    assigned = lambda b: [y for x in b for y in (['set', "'" + x[:-1]] if isinstance(x, str) and x[-1] == ':' else [x])]
    return [assigned(found(b)) for b in parts[:1] + own + parts[1:]]


def names(sts):
    """what the statements give a value, themselves: while a module is loaded in steps, these go to and fro between its values and the program's"""
    out = ["g2m/units", "g2m/modules", "g2m/next"]
    for s in sts:
        for a, b in zip(s, s[1:]):
            if isinstance(b, str) and a in ('set', 'g2m/piece') and b != "'g2m/sites" and b[1:] not in out: assert b[0] == "'"; out.append(b[1:])
    return out


def read(glon, before, files):
    """for each group of functions: their spec and body, as [site, [items]]; and which cell each word is"""
    with tempfile.TemporaryDirectory() as d:
        f = []
        def add(t): f.append('%s/%d.glon' % (d, len(f))); open(f[-1], 'w', newline='\n').write(t)
        add(SHOW); f += before; at = len(f); words = []
        for source, fs in files:
            f.append(source); add('[ g2m-shown: [ %s ] none ]' % ' '.join(x.text for x in fs)); add('[ print -7 g2m-tree g2m/at g2m-shown none ]')
        for _, fs in files:
            for x in fs:
                for w in x.words:
                    if w[0] == '"' or re.fullmatch(r'-?\d+', w): w = Atom('mk-string') if w[0] == '"' else None
                    if w and w != 'func' and w not in words: words.append(w)
        for x in [x for _, fs in files for x in fs]:
            for a, b in zip(x.words, x.words[1:]):                          # set 'name in a function is one cell, that of name:
                if a == 'set' and b[0] == "'" and Atom(b[1:] + ':') not in words: words.append(Atom(b[1:] + ':'))
            for w in sorted({w[:-1] for w in x.words if w[-1] == ":"} | {w[1:] for w in x.words if w[0] == "'"}):      # a variable of the function's is local/name in its cells
                if '/' not in w:
                    for v in ('local/' + w, 'local/' + w + ':', "'local/" + w, ':local/' + w):
                        if v not in words: words.append(Atom(v))
        add('[ g2m-shown: [ %s func [ ] [ ] ] none ]' % ' '.join(words)); add('[ print -7 g2m-tree g2m/at g2m-shown none ]')
        p = subprocess.run([glon, UP + '/support.glon', UP + '/link.glon', *f], capture_output=True, text=True); assert p.returncode == 0, p.stderr
    out = []
    for part in re.split(r'^-7$', p.stdout, flags=re.M)[1:]:
        n = [int(x) for x in part.split('\n') if re.fullmatch(r'-?\d+', x)]; it = iter([((a << 30) + b << 30) + c for a, b, c in zip(*[iter(n)] * 3)])
        def block():
            count, site = next(it), next(it); items = []
            for _ in range(count): v = next(it); items.append(block() if v % 16 == 6 else v)
            return [site, items]
        out.append(block())
    *groups, known = out; cell = {}
    for w, v in zip(words + ['func'], known[1]): cell.setdefault(v, w)
    assert len(known[1]) == len(words) + 3, 'a word is not one cell'
    return [[(g[1][i + 1], g[1][i + 2]) for i in range(0, len(g[1]), 3)] for g in groups], cell


class Layout:
    def __init__(self, at): self.cells, self.at = [], at
    def room(self, n): p = len(self.cells); self.cells += [(RAW, 0)] * ((n + 2 + 15) // 16 * 16); self.cells[p] = (RAW, n); return p
    def word(self, w):
        if w not in self.at: self.at[w] = len(self.at)
        return WORD, self.at[w]
    def block(self, items):
        # a string is two cells: a word that makes it, and the block of its bytes
        items = [y for x in items for y in ([Atom('mk-string'), [str(c) for c in x[1:-1].encode('latin-1')]] if isinstance(x, str) and x[0] == '"' else [x])]
        p = self.room(len(items))
        for i, x in enumerate(items): self.cells[p + 2 + i] = self.item(x)
        return p
    def item(self, x):
        # NAME.again: a block that runs while its function does; it says names only, and is the same in every version, so the reader's own will do
        if isinstance(x, list): return self.word(said(x)) if x[:2] == ['invoke', 'g2m/pick'] else (BLOCK, self.block(x) + 6)
        if isinstance(x, tuple): return x
        if re.fullmatch(r'-?\d+', x): return (INT, int(x)) if int(x) >= 0 else (NEGATIVE, -int(x))
        return self.word(x)
    def taken(self, b, first, parents, cell, inside, top):
        """a block as the reader made it; its site counts from the first of this function's"""
        site, items = b; dep = site < 0; s = -site - 1 if dep else site; p = self.room(len(items))
        if s: assert s >= first; s -= first; parents.setdefault(s, inside)
        else: s = None
        if s is not None and not top: self.cells[p + 1] = (DEPENDENT if dep else SITE, s)
        for i, v in enumerate(items):
            if isinstance(v, list): c = (BLOCK, self.taken(v, first, parents, cell, s, False)[0] + 6)
            elif v % 16 == 0: c = (INT, v // 16) if v >= 0 else (NEGATIVE, -v // 16)
            elif v in cell: c = self.word(cell[v])
            else: assert v % 16 == 13 and v > 0, ('a cell that is not known', v); c = (RAW, v)
            self.cells[p + 2 + i] = c
        return p, s, dep


def packed(sts, group, cell, at):
    """The first block: the names, the site around each site, and the statements.  Sites count from the place that a slot has in g2m/site-pool"""
    l = Layout(at); given = iter(group); total = 0; parents = []; top = l.room(len(sts) + 4)
    def put(x):
        nonlocal total
        if isinstance(x, list): return [put(y) for y in x] if x[:2] != ['invoke', 'g2m/pick'] else x
        if not isinstance(x, Func): return x
        # g2m/made: the function is made while its body has no site, as at the top of a source; then both get theirs
        spec, body = next(given); mine = {}; first = min(sites(body)); b, s, dep = l.taken(body, first, mine, cell, None, True); c = l.taken(spec, first, mine, cell, None, True)[0]
        assert s == 0 and sorted(mine) == list(range(x.funcs)), (mine, x.funcs); base = total; total += x.funcs
        parents.extend(0 if mine[k] is None else base + mine[k] + 1 for k in range(x.funcs))
        shift(l, b, base); return Seq(['g2m/made', (BLOCK, c + 6), (BLOCK, b + 6), (INT, base), (INT, int(dep))])
    def shift(l, p, base):
        for i in range(p, len(l.cells)):
            k, v = l.cells[i]
            if k in (SITE, DEPENDENT) and i not in done: l.cells[i] = (k, v + base); done.add(i)
    done = set(); items = []
    for s in sts: items.append(l.item(spread(put(s))))
    name, room = next((s[i + 1], s[i + 2]) for s in sts for i, x in enumerate(s) if x == 'g2m/module')
    items = [l.item([Atom(x) for x in names(sts)]), l.item([Atom(str(p)) for p in parents]), l.item(name), l.item(room)] + items
    for i, x in enumerate(items): l.cells[top + 2 + i] = x
    return l.cells, total


class Seq(list): pass
def spread(x): return [z for y in x for z in ([spread(y)] if type(y) is list and y[:2] != ['invoke', 'g2m/pick'] else y if isinstance(y, Seq) else [y])]
def sites(b): return [s for s in [-b[0] - 1 if b[0] < 0 else b[0]] if s] + [s for x in b[1] if isinstance(x, list) for s in sites(x)]


def rows(x): return '\n'.join('    [ %s ]' % ' '.join(x[i:i + 100]) for i in range(0, len(x), 100))         # the reader takes only so much in a block


def main():
    glon, out, *a = sys.argv[1:]; at = {}; given = None; pool = 0; before = []
    while a[0] in ('--words', '--before'):
        if a[0] == '--before': before.append(a[1])                              # a source that the program has read before this one
        else: given = open(a[1]).read(); at = {w: i for i, w in enumerate(re.findall(r"\[ invoke .*? \]|\S+", ' '.join(re.findall(r'^    \[ (.*?)(?: func \[ \] \[ \])? \]$', given.split('g2m/packed-words-for')[0], re.M))))}; at['func'] = len(at); pool = int(re.search(r'g2m/packed-funcs: (\d+)', given)[1])
        a = a[2:]
    os.makedirs(out, exist_ok=True); kept = dict(at); files = [(s, statements(s, m, d), os.path.basename(d).split('.')[0]) for s, m, d in zip(*[iter(a)] * 3)]
    def funcs(x): return [x] if isinstance(x, Func) else [z for y in x for z in funcs(y)] if isinstance(x, list) else []
    groups, cell = read(glon, before, [(s, funcs(sts)) for s, sts, _ in files]); at.pop('func', None) if not given else None; done = []
    for (_, sts, name), g in zip(files, groups):
        # func is the last of the words: only the reader can make one, and it takes a block and a body after it
        cells, n = packed(sts, g, cell, at); done.append((name, cells, n))
        if given and (len(at) > len(kept) or n > pool): sys.exit('%s needs new words or more functions: %s' % (name, [w for w in at if w not in kept] or n))
    if not given:
        words = [w for w in at if w != 'func']; new = {w: i for i, w in enumerate(words + ['func'])}; old = {i: w for w, i in at.items()}; pool = max(n for _, _, n in done)
        done = [(name, [(k, new[old[v]]) if k == WORD else (k, v) for k, v in cells], n) for name, cells, n in done]
        h = 2166136261
        for c in ' '.join(words): h = (h ^ ord(c)) * 16777619 % 2 ** 32
        open(out + '/words.glon', 'w', newline='\n').write(''';; made by pack
[
g2m/packed-words: [
%s
]
g2m/packed-words-for: %d
;; places in the table of functions, for each slot as many as the module with the most functions needs
g2m/packed-funcs: %d
g2m/site-pool: [
%s
]
none
]
''' % (rows(words + ['func [ ] [ ]']), h, pool, rows(['func [ ] [ ]'] * pool * int(os.environ.get('SLOTS', 3))))); print('%d words, %d functions a slot' % (len(words), pool))
    else: h = int(re.search(r'g2m/packed-words-for: (\d+)', given)[1])
    for name, cells, n in done:
        ns = [7 * v + k for k, v in [(RAW, h), (RAW, len(cells))] + cells]; s = 0
        for x in ns: s = (x % 2 ** 32 + s) * 31 % 2 ** 32
        ns.append(7 * s + RAW)
        open('%s/%s.packed' % (out, name), 'w', newline='\n').write(' '.join(map(str, ns)) + '\n'); print('%s: %d cells, %d functions, %d bytes' % (name, len(cells), n, os.path.getsize('%s/%s.packed' % (out, name))))


if __name__ == '__main__': main()
