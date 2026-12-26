#!/usr/bin/env python3
"""pack.py OUT-DIR NAME.masm.glon NAME.module.glon [...] -- modules as numbers, for unpack.glon: NAME.packed for each, and words.glon with the words that
any of them needs, which the reader reads once.  Give all versions that a running program will load; a later one that needs no new word can be packed
with --words OUT-DIR/words.glon.

A module's own functions are in it, taken from the copies in the compiled file.  Its other globals are not: a program that runs on keeps its state."""
import os, re, sys
TOKEN = re.compile(r'\[|\]|[^\s\[\]]+')


def tree(tokens):
    out = [[]]
    for t in tokens:
        if t == '[': out.append([])
        elif t == ']': b = out.pop(); out[-1].append(b)
        else: out[-1].append(t)
    assert len(out) == 1; return out[0]


def made(b):
    """func with blocks written out takes a place in the table; g2m/func does not"""
    return [made(x) if isinstance(x, list) else 'g2m/func' if x == 'func' else x for x in b]


def statements(masm, module):
    parts = [x for x in tree(TOKEN.findall(re.sub(r';;.*', '', module))) if x != 'do']; assert parts[0][0] == 'g2m/made-for?'
    # the module of the same name is taken out first; only then do its functions get a new meaning
    copies = re.findall(r'^(\S+)\.copy: func (\[.*)$', masm, re.M)
    # return finds its function by a number that only the reader gives; so does a func within a func
    for name, f in copies:
        for w in ('return', 'func', 'masm', 'raw', 'vocabulary'):
            if w in TOKEN.findall(f): sys.exit('%s: %s in a function: load this module as source' % (name, w))
    own = [made(tree(TOKEN.findall('%s: func %s' % c))) for c in copies]
    # done inside a function, NAME: would be a variable of that function's
    assigned = lambda b: [y for x in b for y in (['set', "'" + x[:-1]] if isinstance(x, str) and x.endswith(':') else [x])]
    return [assigned(b) for b in parts[:1] + own + [made(x) for x in parts[1:]]]


def main():
    a = sys.argv[1:]; words = []; given = None
    if a[0] == '--words': given = a[1]; a = a[2:]; words = re.findall(r'\[ invoke .*? \]|\S+', re.search(r'g2m/packed-words: \[ (.*) \]', open(given).read())[1])
    out, *files = a; os.makedirs(out, exist_ok=True); at = {w: i for i, w in enumerate(words)}; packed = []

    def text(x): return '[ %s ]' % ' '.join(map(text, x)) if isinstance(x, list) else x
    def numbers(x):
        # NAME.again: a block that runs while its function does, perhaps while the module is replaced; the collector does not see that.  So it is one that
        # the reader has read, and stays.  It says names only, and is the same in every version
        if isinstance(x, list) and x[:1] == ['invoke'] and x[1:2] == ['g2m/pick']: x = text(x)
        if isinstance(x, list): return [0, len(x)] + [n for y in x for n in numbers(y)]
        if re.fullmatch(r'-?\d+', x): return [1, int(x)]
        if x not in at:
            if given: sys.exit('a new word: ' + x)
            at[x] = len(words); words.append(x)
        return [2 + at[x]]
    for m, d in zip(files[::2], files[1::2]): packed.append((os.path.basename(d).split('.')[0], numbers(statements(open(m).read(), open(d).read()))))
    h = 2166136261
    for c in ' '.join(words): h = (h ^ ord(c)) * 16777619 % 2 ** 32
    for n, p in packed: open('%s/%s.packed' % (out, n), 'w', newline='\n').write(' '.join(map(str, [h] + p + [1000000007])) + '\n'); print('%s: %d numbers, %d bytes' % (n, len(p), os.path.getsize('%s/%s.packed' % (out, n))))
    if not given: open(out + '/words.glon', 'w', newline='\n').write(';; made by pack.py\n[\ng2m/packed-words: [ %s ]\ng2m/packed-words-for: %d\nnone\n]\n' % (' '.join(words), h)); print('%d words' % len(words))


main()
