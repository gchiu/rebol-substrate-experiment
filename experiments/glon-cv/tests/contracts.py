#!/usr/bin/env python3
"""contracts.py KERNEL_TEST ROOT -- compiled routines among ordinary Glon:
names, tasks, collections, errors.  (contract_test.c checks memory.)"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import intentc  # noqa: E402
LIBS = ['jupyter/prelude.glon', 'demo/shop/strings.glon', 'demo/shop/strings-ext.glon', 'demo/shop/list.glon']
SRC = '''
routine %(p)ssum "sum of n elements" [ m [matrix!] n ] [ i: 0 s: 0 while [i < n] [ s: s + m/:i i: i + 1 ] return s ]
routine %(p)sfill "n elements set to v" [ m [matrix!] n v ] [ i: 0 while [i < n] [ m/:i: v i: i + 1 ] ]
routine %(p)sdiv "a / b" [ a b ] [ return a / b ]
routine %(p)smul "a * b" [ a b ] [ return a * b ]
'''


def text(prefix, *opt, only=4):
    src = '\n'.join((SRC % {'p': prefix}).strip().splitlines()[:only])
    out, helpers = intentc.compile_source(src, ['all'] if opt else [], 'checked' in opt)
    return '\n'.join([h for _, _, h in helpers if 'checked' in opt and 'poke' not in h[:14]] + [c.glon() for c in out])


def run(kt, root, lines, tasks=False):
    libs = LIBS + ['modules/task.glon'] * tasks
    zeros = '[ zeros: func [n] [ either < n 2 [ mk-string [ 0 ] ] [ s/+ zeros / n 2 zeros - n / n 2 ] ] ' \
            'churn: func [n] [ either = n 0 [ 0 ] [ s/+ "abcdefgh" "ijklmnop" churn - n 1 ] ] ]'
    count = '[ collections: masm 0 [ LIT 25040 @ LIT 16 MUL ARITY 1 EXIT ] ]'
    with tempfile.TemporaryDirectory() as d:
        names = []
        # tasks and the checked target do not both fit in the code space
        third = [] if tasks else [count, '[ ' + text('c/', 'checked') + ' ]']
        poke = '[ ' + intentc.POKE % (intentc.POKE_CELLS, intentc.GUARD + 1 - intentc.T_STRING) + ' ]'
        for i, s in enumerate([zeros, '[ ' + text('k/', only=2 if tasks else 4) + ' ]', poke, '[ ' + text('p/', 'plain') + ' ]'] + third):
            names.append(os.path.join(d, 's%d.glon' % i))
            open(names[-1], 'w').write(s)
        r = subprocess.run([kt] + libs + names + [x for l in lines for x in ('-e', l)], cwd=root, capture_output=True, text=True, timeout=100)
    return [l[1:].strip() for l in r.stdout.splitlines() if l.startswith('=')], r.stdout.strip().splitlines()[-1]


CASES = [
    ('a compiled routine leaves the program\'s globals named like its variables alone',
     'i: 11 s: 22 n: 33 m: 44 a: 55 z: zeros 2100 k/fill z 9 5 p/fill z 9 5 c/fill z 9 5 '
     'k/sum z 9 p/sum z 9 c/sum z 9 [ i s n m a ]  reduce [ i s n m a ]', '[ 11 22 33 44 55 ]'),
    ('the two targets answer alike', 'reduce [ k/sum z 9 p/sum z 9 c/sum z 9 ]', '[ 45 45 45 ]'),
    ('a matrix and its elements survive collections between calls',
     'before: collections k/fill z 40 200 again: func [n] [ either = n 0 [ 0 ] [ s/+ z z again - n 1 ] ] '
     'more: func [n] [ either = n 0 [ 0 ] [ again 25 more - n 1 ] ] reduce [ more 25 more 25 more 25 more 25 k/sum z 40 >= - collections before 5 ]', '[ 0 0 0 0 8000 1 ]'),
    ('checked arithmetic: plain Glon raises on overflow', 'e: judge [ p/mul 576460752303423487 2 ] reduce [ sin-type e sin-id e ]', '[ math overflow ]'),
    ('checked arithmetic: plain Glon raises on division by zero', 'e: judge [ p/div 1 0 ] reduce [ sin-type e sin-id e ]', '[ math divide-by-zero ]'),
    ('checked arithmetic: masm wraps on overflow (raw masm, laws 6b)', 'k/mul 576460752303423487 2', '-2'),
    ('index outside the matrix: checked Glon raises', 'e: judge [ c/sum z 1077 ] sin-type e', 'range'),
    ('wrong type, a number for a matrix: checked Glon raises', 'e: judge [ c/sum 5 1 ] sin-type e', 'type'),
    ('three tasks interleave with compiled routines, each on its own matrix, a yield and a collection between calls',
     'a: zeros 2100 b: zeros 2100 c: zeros 2100 d: 0 '
     'job: func [m f g v k] [ either = k 0 [ 0 ] [ f m 9 v yield churn 20 s/+ m m yield d: + d g m 9 job m :f :g + v 1 - k 1 ] ] '
     'spawn [ job a :k/fill :k/sum 1 4 ] spawn [ job b :p/fill :p/sum 1 4 ] spawn [ job c :k/fill :p/sum 1 4 ] run-tasks '
     'reduce [ tasks/error d k/sum a 9 k/sum b 9 k/sum c 9 ]', '[ 0 270 36 36 36 ]'),
]


def main(a):
    kt, root = os.path.abspath(a[0]), os.path.abspath(a[1])
    bad = 0
    got, tail = run(kt, root, [c[1] for c in CASES[:-1]])
    more, tail2 = run(kt, root, [CASES[-1][1]], True)
    got, tail = (got + more, tail2) if len(got) == len(CASES) - 1 else (got, tail)
    for i, (what, _, want) in enumerate(CASES):
        g = got[i] if i < len(got) else 'no answer: ' + tail
        bad += g != want
        print('  %s %s%s' % ('ok  ' if g == want else 'FAIL', what, '' if g == want else ': wanted %s, got %s' % (want, g)))
    print('%d failures' % bad)
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
