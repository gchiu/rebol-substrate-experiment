#!/usr/bin/env python3
"""full.py WORK [NAME ...] -- tables of the compiler in Glon, filled until they are full.  $GLON is OUT/glon of build.sh, as for glon-to-masm.
The words that write into an array do not look at its size, so whatever fills one has to.  For each table there are sources that need little of it, and
some that need more than it has.  With each the compiler must
  - write the same file as reference.py, or refuse in the same words, or
  - end with the error of a limit that is listed here, and write nothing, or refuse some functions and say that limit;
it must never stop the machine, and never write another file.  Of each table at least one source has to come to its limit, and one must not.
Not here: how deep blocks and expressions may be nested.  Too deep still stops the machine on this branch: see README.md."""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
long = lambda i, c='n': ('%s%d-' % (c, i)).ljust(58, 'x')
lines = lambda n, f: '\n'.join(f(i) for i in range(n))
spread = lambda n, form: lines(100, lambda i: 'f%d: func [ a ] [ %s a ]' % (i, form * (n // 100)))         # a hundred functions with n forms in all
MASM = 'm/uses' in open(H + '/function.glon').read()                                                      # does this compiler read masm words?
# table: its limit's words, sizes, source for a size
T = {
    'characters of the source': ('source-too-large', (2000, 45000), lambda n: 'f: func [ a ] [ a ]' + ' ' * n),
    'names': ('too many names', (400, 3000), lambda n: lines(n, lambda i: 'v%d: 1' % i) + '\nf: func [ a ] [ a ]'),
    'letters in names': ('too many letters in names', (100, 400, 600), lambda n: lines(n, lambda i: '%s: 1' % long(i)) + '\nf: func [ a ] [ a ]'),
    'forms': ('too many forms', (2000, 12000), lambda n: 'x: [ %s]\nf: func [ a ] [ a ]' % ('1 ' * n)),
    'functions': ('too many functions', (100, 260), lambda n: lines(n, lambda i: 'f%d: func [ a ] [ a ]' % i)),
    'a reason: a word': (None, (61, 900, 3000, 20000), lambda n: 'f: func [ a ] [ %s a ]' % ('y' * n)),
    'a reason: a number': (None, (30, 900, 3000, 20000), lambda n: 'f: func [ a ] [ + a %s ]' % ('7' * n)),
    'reasons': ('too-many-reasons', (100, 200), lambda n: 'z: func [ a ] [ do a ]\n' + lines(n, lambda i: '%s: func [ a ] [ %s a ]' % (long(i), long(i - 1) if i else 'z'))),
    'the report': ('too-many-reasons', (100, 205), lambda n: lines(n, lambda i: '%s: func [ a ] [ + a %s ]' % (long(i), long(i, 'u')))),
    'code': ('too much code', (50, 2100), lambda n: 'x: 0\nf: func [ a ] [ %s a ]\ng: func [ a ] [ a ]' % ('x: + x a ' * n)),
}
# how much is written: the later branches write less for each function, and come to another limit first
if not os.path.exists(H + '/settle.glon'): T['the text written'] = ('too-much-text', (100, 200), lambda n: lines(n, lambda i: 'f%d: func [ a ] [ a ]' % i))
if MASM: T['a reason: a string'] = (None, (100, 3000, 20000), lambda n: 'w: masm 1 [ LIT "%s" DROP ARITY 0 EXIT ]\nf: func [ a ] [ w a a ]' % ('y' * n))


def compiled(cmd, source, out):
    if os.path.exists(out): os.remove(out)
    try: p = subprocess.run([*cmd, source, out, '--partial'], capture_output=True, text=True, timeout=170)
    except subprocess.TimeoutExpired: return 'slow', 'DID NOT END', None
    return p.returncode, (p.stdout + p.stderr).replace(source + ': ', '').strip(), open(out, 'rb').read() if os.path.exists(out) else None


def one(a):
    name, n = a; limit, _, make = T[name]; f = '%s/%s-%d' % (work, name.replace(' ', '-').replace(':', ''), n); open(f + '.glon', 'w').write('[\n%s\nnone\n]\n' % make(n))
    with ThreadPoolExecutor(2) as e: x, y = e.map(lambda c: compiled(*c), (([H + '/glon-to-masm'], f + '.glon', f + '.x'), ([sys.executable, H + '/reference.py'], f + '.glon', f + '.y')))
    if x[0] == 'slow': how = 'DID NOT END'
    elif 'halted' in x[1]: how = 'STOPPED THE MACHINE'
    elif x[0] == y[0] and x[2] == y[2] and x[1] == y[1]: how = 'same'
    elif limit and limit in x[1]: how = 'limit' if x[2] is None or ': not compiled: ' + limit in x[1] else 'WROTE A FILE all the same'
    else: how = 'DIFFERENT: %r, reference.py %r' % (x[1][-300:], y[1][-300:])
    return name, n, how


if __name__ == '__main__':
    if len(sys.argv) < 2 or 'GLON' not in os.environ: sys.exit(__doc__)
    work = sys.argv[1]; os.makedirs(work, exist_ok=True); names = sys.argv[2:] or list(T); seen = {}; bad = 0
    with ThreadPoolExecutor(3) as e:
        for name, n, how in e.map(one, [(k, n) for k in names for n in T[k][1]]):
            print('%-34s %6d  %s' % (name, n, how), flush=True); seen.setdefault(name, []).append(how); bad += how not in ('same', 'limit')
    for k in names:
        if 'same' not in seen[k]: print('no source of `%s` was compared' % k); bad += 1
        if T[k][0] and 'limit' not in seen[k]: print('no source of `%s` came to the limit' % k); bad += 1
    print('%d tables, %d sources, %d bad' % (len(names), sum(map(len, seen.values())), bad)); sys.exit(bad > 0)
