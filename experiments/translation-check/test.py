#!/usr/bin/env python3
"""test.py WORK -- check.py on files whose answers are known: as made, changed afterwards, out of date, and both"""
import hashlib, os, re, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); X = H + '/..'; W = os.path.abspath(sys.argv[1]); os.makedirs(W, exist_ok=True); bad = 0
sh = lambda *c, **k: subprocess.run(c, capture_output=True, text=True, **k)
read = lambda n: open(W + '/' + n, 'rb').read()


def write(n, b): open(W + '/' + n, 'wb').write(b); return W + '/' + n


def want(what, code, words, *args):
    global bad
    p = sh(sys.executable, H + '/check.py', *args); got = [' '.join(l.split()[:2]) if l[:3] == 'NOT' or l[:5] == 'BUILT' else l.split()[0] for l in p.stdout.splitlines()]
    ok = p.returncode == code and got == words; bad += not ok; print('%-66s %s' % (what, ', '.join(got).lower() if ok else 'WRONG: %d %s, not %d %s\n%s' % (p.returncode, got, code, words, p.stderr)))


def main():
    out = W + '/fib'; aot = X + '/s1-aot'; r = aot + '/recipes/fib.aot'
    p = sh(sys.executable, aot + '/aot.py', 'build', r, out); assert p.returncode == 0, p.stdout + p.stderr
    # an image is a count and that many cells; two small ones are enough
    image = lambda n, cells: write(n, ('%d\n' % (256 + len(cells)) + '\n'.join(map(str, cells)) + '\n').encode())
    one = image('one.txt', [0, 1, 0, 2, 6, 0, 0, 300, 4, 7]); two = image('two.txt', [0, 1, 0, 3, 6, 0, 0, 300, 4, 7])
    for f, tool in ('py.h', aot + '/translate.py'), ('glon.h', X + '/s1-aot-glon/reference.py'):
        p = sh(sys.executable, tool, W + '/' + f, '--evaluator', one); assert p.returncode == 0, p.stderr
    I, S, N, U, C = 'INTACT', 'STALE', 'NOT INTACT', 'UNCONFIRMED', 'CURRENT'; NC = 'NOT CURRENT'
    G, P = W + '/glon.h', W + '/py.h'; nudge = lambda b: b.replace(b'BLOCKS = ', b'BLOCKS = 9', 1); assert nudge(read('glon.h')) != read('glon.h')
    name = lambda b: re.sub(rb'(S1_AOT_ID ")\w{16}', rb'\g<1>0123456789abcdef', b)
    print('Translations named by their text'); g2 = write('g2.h', nudge(read('glon.h'))); g3 = write('g3.h', name(read('glon.h')))
    want('as made', 0, [I], 'intact', G); want('as made, with its images', 0, [I, C], 'current', G, one); want('the images have changed', 1, [I, S], 'current', G, two)
    want('the text was changed', 3, [U], 'intact', g2); want('the text was changed, with its images', 1, [U, NC], 'current', g2, one); want('the name was changed, with its images', 3, [U, C], 'current', g3, one)
    print('Translations named by translate.py'); p2 = write('p2.h', nudge(read('py.h')))
    want('as made, alone', 3, [U], 'intact', P); want('as made, with its images', 0, [I, C], 'current', P, one); want('the images have changed', 1, [U, NC], 'current', P, two)
    want('the text was changed', 1, [U, NC], 'current', p2, one)
    print('Files made by glon-to-masm'); src = X + '/glon-to-masm/programs/gcd.glon'; m = W + '/gcd.glon'; p = sh(sys.executable, X + '/glon-to-masm/reference.py', src, m); assert p.returncode == 0, p.stderr
    newer = write('newer.glon', open(src, 'rb').read() + b';; a comment\n'); t = write('t.glon', read('gcd.glon').replace(b'LIT 2 ', b'LIT 3 ', 1))
    body = re.sub(rb'(?m)^;; content .*\n', b'', read('t.glon')); other = write('other.glon', body.replace(b'\ndo [', b'\n;; content ' + hashlib.sha256(body).hexdigest().encode() + b'\ndo [', 1))
    want('as made', 0, [I], 'intact', m); want('as made, with its source', 0, [I, C], 'current', m, src); want('the source has changed', 1, [I, S], 'current', m, newer)
    want('the text was changed', 1, [N], 'intact', t); want('the text was changed, with its source', 1, [N, NC], 'current', t, src); want('made by another compiler from the same source', 1, [I, S], 'current', other, src)
    want('not such a file', 2, [], 'intact', src)
    print('A program and its translation'); B, NB = 'BUILT FROM', 'NOT FROM'
    want('as made by aot.py', 0, [I, C, B], 'current', '--recipe', r, out)
    o2 = W + '/fib2'; shutil.rmtree(o2, True); shutil.copytree(out, o2); b = open(o2 + '/fib', 'rb').read(); open(o2 + '/fib', 'wb').write(re.sub(rb'(s1-aot-id:)\w{16}', rb'\g<1>0123456789abcdef', b))
    want('the program is another one', 1, [I, C, NB], 'current', '--recipe', r, o2)
    b = open(o2 + '/blocks.h', 'rb').read(); body = re.sub(rb'(S1_AOT_ID ")\w{16}', rb'\1', b); n = hashlib.sha256(body).hexdigest()[:16].encode(); open(o2 + '/blocks.h', 'wb').write(re.sub(rb'(S1_AOT_ID ")"', rb'\g<1>' + n + b'"', body))
    open(o2 + '/fib', 'wb').write(re.sub(rb'(s1-aot-id:)\w{16}', rb'\g<1>' + n, open(out + '/fib', 'rb').read()))
    want('as the translator in Glon would have made them', 0, [I, C, B], 'current', '--recipe', r, o2)
    p = sh(sys.executable, aot + '/aot.py', 'check', r, o2); print('%-66s %s' % ('the same two, by aot.py check', p.stdout.splitlines()[-1].split(':')[0].lower()))
    print('all as expected' if not bad else '%d WRONG' % bad); sys.exit(bad > 0)


main()
