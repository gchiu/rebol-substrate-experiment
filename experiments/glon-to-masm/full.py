#!/usr/bin/env python3
"""full.py WORK [NAME ...] -- every table of the compiler in Glon, filled until it is full.  $GLON and $COMPILED as for glon-to-masm.
The words that write into an array do not look at its size, so whatever fills one has to.  For each table there are sources that need little of it, and
some that need more than it has.  With each the compiler must
  - write the same file as reference.py, or refuse in the same words, or
  - end with the error of a limit that is listed here, and write nothing;
it must never stop the machine, and never write another file.  Of each table at least one source has to come to its limit, and one must not."""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
long = lambda i: ('n%d-' % i).ljust(58, 'x')
lines = lambda n, f: '\n'.join(f(i) for i in range(n))
spread = lambda n, form: lines(100, lambda i: 'f%d: func [ a ] [ %s a ]' % (i, form * (n // 100)))         # a hundred functions with n forms in all
G = '\ng: func [ a ] [ a ]'
DEEP = 'source-too-deep'
# table: its limit's words, sizes, source for a size
T = {
    'characters of the source': ('source-too-large', (2000, 140000), lambda n: 'f: func [ a ] [ a ]' + ' ' * n),
    'names': ('too many names', (400, 3000), lambda n: lines(n, lambda i: 'v%d: 1' % i) + '\nf: func [ a ] [ a ]'),
    'letters in names': ('too many letters in names', (100, 480, 600, 1500), lambda n: lines(n, lambda i: '%s: 1' % long(i)) + '\nf: func [ a ] [ a ]'),
    'forms': ('too many forms', (2000, 30000), lambda n: 'x: [ %s]\nf: func [ a ] [ a ]' % ('1 ' * n)),
    'open blocks': ('blocks too deep', (20, 1200), lambda n: 'x: %s 1 %s\nf: func [ a ] [ a ]' % ('[ ' * n, ' ]' * n)),
    'functions': ('too many functions', (300, 330), lambda n: lines(n, lambda i: 'f%d: func [ a ] [ a ]' % i)),
    'variables': (None, (15, 16, 17, 40), lambda n: 'f: func [ a ] [ %s a ]' % lines(n - 1, lambda i: 'x%d: a' % i)),
    'calls': ('too many calls', (1000, 6000), lambda n: spread(n, 'g 1 ') + G),
    'places to leave': ('too many places to leave', (1000, 4000), lambda n: spread(n, 'either a [ ] [ ] ')),
    'blocks and values around a place': (DEEP, (3, 60, 400), lambda n: 'f: func [ a ] [ %s a %s a ]' % ('either a [ ' * n, ' ] [ 1 ]' * n)),
    'values that wait': (DEEP, (5, 300), lambda n: 'f: func [ a ] [ x: 0 loop/repeat %s [ x: + x 1 ] x ]' % ('+ 1 ' * n + 'a')),
    'jumps in a masm word': ('too many jumps in a masm word', (50, 700), lambda n: 'w: masm 0 [ l: %s LIT 16 ARITY 1 EXIT ]\nf: func [ a ] [ w ]' % ('LIT 1 ZBRANCH l ' * n)),
    'labels in a masm word': ('too many labels in a masm word', (20, 300), lambda n: 'w: masm 1 [ %s ARITY 1 EXIT ]\nf: func [ a ] [ w "text" ]' % lines(n, lambda i: 'l%d:' % i)),
    'a reason: a string': (None, (100, 3000, 20000), lambda n: 'w: masm 1 [ LIT "%s" DROP ARITY 0 EXIT ]\nf: func [ a ] [ w a a ]' % ('y' * n)),
    'a reason: a word': (None, (61, 900, 3000, 20000), lambda n: 'f: func [ a ] [ %s a ]' % ('y' * n)),
    'a reason: a number': (None, (30, 900, 3000, 20000), lambda n: 'f: func [ a ] [ + a %s ]' % ('7' * n)),
    'reasons': ('too-many-reasons', (100, 200, 310), lambda n: 'z: func [ a ] [ do a ]\n' + lines(n, lambda i: '%s: func [ a ] [ %s a ]' % (long(i), long(i - 1) if i else 'z'))),
    'the report': ('too-many-reasons', (100, 319), lambda n: lines(n, lambda i: '%s: func [ a ] [ + a unknown-word-%d ]' % (long(i), i))),
'code': ('too much code', (1000, 4000), lambda n: lines(100, lambda i: 'f%d: func [ a ] [ x: 0 %s a ]' % (i, 'x: g x ' * (n // 100))) + G),
    'addresses in the code': ('too many addresses', (1000, 4000), lambda n: 'q: 0\n' + spread(n, 'q: + q a ')),
}


def compiled(cmd, source, out):
    if os.path.exists(out): os.remove(out)
    p = subprocess.run([*cmd, source, out, '--partial'], capture_output=True, text=True, timeout=170)
    return p.returncode, (p.stdout + p.stderr).replace(source + ': ', '').strip(), open(out, 'rb').read() if os.path.exists(out) else None


def one(a):
    name, n = a; limit, _, make = T[name]; f = '%s/%s-%d' % (work, name.replace(' ', '-').replace(':', ''), n); open(f + '.glon', 'w').write('[\n%s\nnone\n]\n' % make(n))
    with ThreadPoolExecutor(2) as e: x, y = e.map(lambda c: compiled(*c), (([H + '/glon-to-masm'], f + '.glon', f + '.x'), ([sys.executable, H + '/reference.py'], f + '.glon', f + '.y')))
    if 'halted' in x[1]: how = 'STOPPED THE MACHINE'
    elif x[0] == y[0] and x[2] == y[2] and (x[1] == y[1]): how = 'same'
    elif limit and limit in x[1]:
        # a function too many is refused by itself, with --partial: the file is then another one, and it says so
        how = 'limit' if x[2] is None or ': not compiled: ' + limit in x[1] else 'WROTE A FILE all the same'
    else: how = 'DIFFERENT: %r, reference.py %r' % (x[1][-300:], y[1][-300:])
    return name, n, how


if __name__ == '__main__':
    if len(sys.argv) < 2 or 'GLON' not in os.environ: sys.exit(__doc__)
    work = sys.argv[1]; os.makedirs(work, exist_ok=True); names = sys.argv[2:] or list(T); seen = {}; bad = 0
    with ThreadPoolExecutor(2) as e:
        for name, n, how in e.map(one, [(k, n) for k in names for n in T[k][1]]):
            print('%-34s %6d  %s' % (name, n, how), flush=True); seen.setdefault(name, []).append(how); bad += how not in ('same', 'limit')
    for k in names:
        if 'same' not in seen[k]: print('no source of `%s` was compared' % k); bad += 1
        if T[k][0] and 'limit' not in seen[k]: print('no source of `%s` came to the limit' % k); bad += 1
    print('%d tables, %d sources, %d bad' % (len(names), sum(map(len, seen.values())), bad)); sys.exit(bad > 0)
