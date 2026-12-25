#!/usr/bin/env python3
"""check-rules.py WORK [NUMBER...] -- does the proof notice?  Puts one mistake at a time into a copy of lean/Runtime.lean
and expects RuntimeProof.lean to fail.  WORK: a directory in which prove-blocks.sh has run.  (A rule without a
proof need not be wrong; a wrong rule must not have one.)"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); W = os.path.abspath(sys.argv[1]); L = W + '/research/formal-verification/lean'
MISTAKES = [
    ('(none: the proof as it is)', '', ''),
    ('a changed cell does not drop its block', 'else t.drop b)', 'else t)'),
    ('blocks not compared with their cells', 'if same m b.at_ b.cells then t.add n b else t', 't.add n b'),
    ('C changed the code between runs, unnoticed', 'then t else look bl m', 'then t else t'),
    ('the cell of a push not looked at', 'wrote bl CE m (sp - 1) t', 't'),
    ('the stack right at the end of the code', 'if sp ≤ CE then wrote', 'if sp < CE then wrote'),
    ('the target of a store not looked at', 'let t := wrote bl CE m a t', 'let t := t'),
    ('a stack in the registers taken for a normal one', '¬ (4 ≤ sp ∧ sp < N)', '¬ (0 ≤ sp ∧ sp < N)'),
    ('covered[] counted down twice', 't.covered a - 1', 't.covered a - 2'),
    ('GO(n, a) without asking native[a]', 'if n ≠ 0 ∧ r.t.native r.ip = n then', 'if n ≠ 0 then'),
    ('careful() goes back into the interpreter', '.go ⟨.enter, s\'.rd 0', '.go ⟨.next, s\'.rd 0'),
    ('the interpreter pushes into the code', 'if op = 0 then if sp ≤ CE', 'if op = 0 then if sp < CE'),
    ('the interpreter stores into the code', 'if ¬ Free c CE (m.rd sp)', 'if ¬ Plain c (m.rd sp)'),
]
text = open(H + '/lean/Runtime.lean').read()


def one(i):
    what, old, new = MISTAKES[i]
    if old and text.count(old) != 1: sys.exit('%d %s: the text is there %d times' % (i, what, text.count(old)))
    D = tempfile.mkdtemp(prefix='s1rules-')
    open(D + '/Runtime.lean', 'w').write(text.replace(old, new) if old else text); shutil.copy(H + '/lean/RuntimeProof.lean', D)
    for f in 'Wrap', 'Blocks', 'BlocksProof': shutil.copy('%s/blocks/%s.olean' % (W, f), D)
    env = dict(os.environ, LEAN_PATH='%s:%s/.lake/build/lib/lean' % (D, L))
    said = []
    for f in 'Runtime', 'RuntimeProof':
        p = subprocess.run(['lean', '-R', D, '-o', '%s/%s.olean' % (D, f), '%s/%s.lean' % (D, f)], cwd=L, env=env, capture_output=True, text=True)
        said.append(p.returncode)
    shutil.rmtree(D)
    return i, what, said


missed = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for i, what, said in ex.map(one, [int(a) for a in sys.argv[2:]] or range(len(MISTAKES))):
        ok = said == [0, 0] if i == 0 else said == [0, 1]; missed += not ok
        print('%-4s %2d %-50s %s' % ('ok' if ok else 'MISS', i, what, {(0, 0): 'proved', (0, 1): 'no proof'}.get(tuple(said), 'does not compile')), flush=True)
sys.exit(missed != 0)
