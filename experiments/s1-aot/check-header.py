#!/usr/bin/env python3
"""check-header.py WORK HEADER -- would prove-blocks.sh notice?  Changes a file made by translate.py in one place at a time, each
so that C would read other code or numbers than Lean, or could, and expects it to be refused.  HEADER is one with
64-bit numbers in it, such as evaluators.sh's default.h."""
import os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); W, good = os.path.abspath(sys.argv[1]), open(sys.argv[2]).read()
TABLES, BLOCKS = '#ifdef S1_AOT_TABLES\n', '#else\n'


def once(old, new): return lambda s: s.replace(old, new, 1)
def pattern(old, new): return lambda s: re.sub(old, new, s, count=1)


CHANGES = [
    ('a macro of the runtime made another', once(TABLES, TABLES + '#undef W_ADD\n#define W_ADD(a, b) W_SUB(a, b)\n')),
    ('text before the first line', lambda s: '#define M other\n' + s),
    ('text behind the last line', lambda s: s + 'int other;\n'),
    ('text between the tables and the blocks', once(BLOCKS, BLOCKS + '#define SYNC(a, b)\n')),
    ('a cell in octal', pattern(r'\((\d\d)\),', r'(0\1),')),
    ('a cell with ~ in front', pattern(r'\((\d+)\),', r'(~\1),')),
    ('another type of cell', once('static const cell was[]', 'static const signed char was[]')),
    ('a length with a sum in it', pattern(r'\n  \{(\d+), (\d+), ', r'\n  {\1, \2 *0+2, ')),
    ('two rows in one line', pattern(r'\},\n  \{(\d+),', r'}, {\1,')),
    ('a field named in the images column', pattern(r'(0x\w+)\},', r'\1, .was = 3},')),
    ('a cell changed', pattern(r'\((\d+)\),', lambda m: '(%d),' % (int(m[1]) + 1))),
    ('GO to another block', pattern(r'GO\((\d+), ', lambda m: 'GO(%d, ' % (int(m[1]) + 1))),
    ('less room asked for on the stack', pattern(r'BEGIN\((\d+), (\d+), [1-9]\d*,', r'BEGIN(\1, \2, 0,')),
    ('a statement left out', pattern(r'\n  M\[sp \+ [^\n]*;', '')),
    ('two blocks given each other\'s number', lambda s: s.replace('case 1: BEGIN(1,', 'case x: BEGIN(2,', 1).replace('case 2: BEGIN(2,', 'case 2: BEGIN(1,', 1).replace('case x', 'case 1', 1)),
    ('the last block left out', lambda s: s[:s.rindex('\ncase ')] + '\n#endif\n'),
    ('no word of the 64 bits', pattern(r'_Static_assert[^\n]*\n', '')),
    ('CODE_END too small', pattern(r'CODE_END = (\d+)', lambda m: 'CODE_END = %d' % (int(m[1]) - 1))),
]
missed = 0
with tempfile.TemporaryDirectory() as d:
    files = [good] + [f(good) for _, f in CHANGES]
    for i, s in enumerate(files):
        if i and s == good: sys.exit('nothing to change: ' + CHANGES[i - 1][0])
        open('%s/%02d.h' % (d, i), 'w').write(s)
    p = subprocess.run(['sh', H + '/prove-blocks.sh', W] + ['%s/%02d.h' % (d, i) for i in range(len(files))], capture_output=True, text=True)
    said = dict(re.findall(r'(\d\d)\.h: ([^\n]*)', p.stdout))
for i, (what, _) in enumerate([('(none: the file as it is)', 0)] + CHANGES):
    text = said.get('%02d' % i, 'nothing said'); ok = ('all as proved' in text) if i == 0 else text.startswith('NOT PROVED'); missed += not ok
    print('%-4s %2d %-45s %s' % ('ok' if ok else 'MISS', i, what, text[:70]))
sys.exit(missed != 0)
