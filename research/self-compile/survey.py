#!/usr/bin/env python3
"""survey.py WORK -- how much of the Glon-to-masm compiler can the compiler compile, today and with each extension that README.md proposes?

It counts with reference.py, the compiler in Python, on the compiler's own nine files as one source.  The extensions are only imitated, by changes in a copy of
reference.py and by rewriting the source mechanically: enough to count functions and cells, not to run what comes out."""
import collections, os, re, subprocess, sys
if len(sys.argv) != 2: sys.exit(__doc__)
E = os.path.dirname(os.path.abspath(__file__)) + '/../../experiments/'; W = os.path.abspath(sys.argv[1]); os.makedirs(W, exist_ok=True)
FILES = [E + 's1-aot-glon/cells.glon'] + [E + 'glon-to-masm/%s.glon' % f for f in 'read function leave expression settle write rest compile'.split()]
RAW = ['s/raw-at: masm 2 [ LIT 16 DIV LIT SCRATCH_A ! LIT T_STRING SUB LIT 1 ADD LIT SCRATCH_A @ ADD @ LIT 16 MUL ARITY 1 EXIT ]', 's/raw-length: masm 1 [ LIT T_STRING SUB @ LIT 16 MUL ARITY 1 EXIT ]']
tokens = lambda t: re.findall(r'"[^"]*"|[\[\]]|[^\s\[\]"]+', re.sub(r'(?m)(^|\s);;.*', r'\1', t))


def ends(T):
    m = {}; st = []
    for i, x in enumerate(T):
        if x == '[': st.append(i)
        elif x == ']': m[st.pop()] = i
    return m


def plain():
    T = []
    for f in FILES: t = tokens(open(f).read()); T += t[1:-1]
    return T


def constants(T):
    """strings, and blocks after `say`, that stand in functions get a name at the top"""
    m = ends(T); names = []; out = []; i = 0; until = -1
    while i < len(T):
        if T[i] == 'func' and T[i + 1] == '[' and i > until: until = m[m[i + 1] + 1]
        if i < until and (T[i][0] == '"' or T[i] == '[' and T[i - 1] == 'say'):
            j = m[i] if T[i] == '[' else i; out.append('lit/%d' % len(names)); names.append('lit/%d: %s' % (len(names), ' '.join(T[i:j + 1]))); i = j + 1; continue
        out.append(T[i]); i += 1
    return ' '.join(names).split(' ') + out, len(names)


def renamed(T):
    """a parameter called `set` and variables called `at` get other names"""
    T = [{'at': 'pos', 'at:': 'pos:'}.get(x, x) for x in T]; m = ends(T); i = 0
    for i in range(len(T) - 1):
        if T[i] == 'func' and T[i + 1] == '[' and 'set' in T[i + 2:m[i + 1]]:
            for j in range(i + 2, m[m[i + 1] + 1]):
                if T[j] == 'set': T[j] = 'bits'
    return T


CELLS = ("'' if scratch else 'number'", "'' if scratch or kind(a) == 'number' and 29460 <= int(a) < 29700 else 'number'")
RAISE = ("        if x in OTHERS or x in KEYWORD: raise No('%s is not supported' % x)", """        if x == 'raise': i = self.expr(b, i); self.result(self.k); self.say('DROPS:%d:%s' % (self.d - 1, ','.join(self.under))); self.say('BRANCH %s' % self.finish); self.k = 0; return i
        if x == 'create-sin': i = self.value(b, i); self.hold(b, i); return i
        if x in OTHERS or x in KEYWORD: raise No('%s is not supported' % x)""")
LABELS = [("return 'has a stack that is not clear'", 'return n, 0'), ("return 'has code that is not reached'", 'return n, 0')]


def count(name, T, changes):
    r = open(E + 'glon-to-masm/reference.py').read()
    for a, b in changes: assert a in r, a; r = r.replace(a, b)
    open(W + '/ref.py', 'w').write(r); s = '%s/%s.glon' % (W, name.split()[0]); open(s, 'w').write('[\n' + ' '.join(T) + '\n]\n')
    p = subprocess.run([sys.executable, W + '/ref.py', s, W + '/out.glon', '--partial'], capture_output=True, text=True); n = re.search(r'(\d+) of (\d+) functions compiled, (\d+) cells', p.stdout)
    if not n: sys.exit(p.stdout[-300:] + p.stderr[-600:])
    print('%-62s %s of %s functions, %s cells of code' % (name, *n.groups())); return p.stdout


os.environ['PYTHONPATH'] = E + 'glon-to-masm'; T = plain(); print('%d tokens in %d files' % (len(T), len(FILES)))
count('0 today', T, [])
count('1 words of strings-ext.glon and strings.glon known', RAW_T := tokens(' '.join(RAW)) + T, [])
count('2 and masm words may use the cells set aside for them', RAW_T, [CELLS])
C, n = constants(RAW_T); count('3 and constants inside functions (%d)' % n, C, [CELLS])
said = count('4 and raise; a few names and one masm word written otherwise', renamed(C), [CELLS, RAISE, *LABELS])
why = collections.Counter(re.sub(r'^calls .*', 'calls one that is left', re.sub(r'^takes the value of .*', 'gives a function to another', x)) for x in re.findall(r'not compiled: (.*)', said)); print('What is left then:')
for k, v in why.most_common(): print('  %3d %s' % (v, k))
