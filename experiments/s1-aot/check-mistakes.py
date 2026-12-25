#!/usr/bin/env python3
"""check-mistakes.py [NUMBER...] -- does random_diff.py notice?  Puts one mistake at a time into a copy
of the backend and expects a difference."""
import os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
A, T = 's1_aot.c', 'translate.py'
MISTAKES = [
    ('a store into code does not drop its block', A, 'native[b->at] = 0;\n        COUNT', 'COUNT'),
    ('C changed the code between runs, unnoticed', A, 'else if (memcmp(seen', 'else if (0 && memcmp(seen'),
    ('blocks not compared with their cells', A, 'if (memcmp(M + b->at, was + b->was, sizeof(cell) * (size_t)b->cells)) continue;', ''),
    ('native code stores into the code region', A, '(ucell)(a) - 2 < CODE_BASE - 2)', '(ucell)(a) - 2 < CODE_END - 2)'),
    ('the stack may grow into the code', A, '(ucell)sp - (CODE_END + (up)) >', '(ucell)sp - (LOW + (up)) >'),
    ('a push into the code, unnoticed', A, 'if (sp <= CODE_END) { wrote(sp - 1);', 'if (0) { wrote(sp - 1);'),
    ('M[0] stale when careful() is asked', A, 'slow:\n    SYNC(ip, sp);', 'slow:\n    SYNC(ip + 0 * (ip = IP), sp);'),
    ('IP read one too low', T, 'self.push(after)  ', 'self.push(after - 1)  '),
    ('SP read before the address is taken', T, "'cell %s = sp + %d;' % (t, self.off())", "'cell %s = sp + %d;' % (t, self.off() - 1)"),
    ('division by 0 and -1 not handed over', T, 'if arg in (DIV, MOD) and', 'if 0 and'),
    ('a store over a held value, unnoticed', T, 'if self.held else', 'if 0 else'),
    ('one written cell above the stack left out', T, "self.held.append(x); self.up = max(self.up, -self.off())\n", "self.held.append(x); self.up = max(self.up, -self.off())\n        if len(self.held) == 3: return\n"),
    ('0BRANCH the wrong way round', T, "'if (%s == 0)'", "'if (%s != 0)'"),
    ('HOST 12 and up done as nothing', T, 'else: self.hand_over(a0, off0); return True', 'else: self.say(";")'),
]
which = [int(a) for a in sys.argv[1:]] or range(len(MISTAKES))
missed = 0
for i in which:
    what, name, old, new = MISTAKES[i]
    D = tempfile.mkdtemp(prefix='s1mistake-')
    os.makedirs(D + '/experiments')
    for d in 's1-aot', 's1-fast': shutil.copytree(R + '/experiments/' + d, D + '/experiments/' + d)
    for f in 's1.c', 's1.h': shutil.copy(R + '/' + f, D)
    p = D + '/experiments/s1-aot/' + name; s = open(p).read()
    if s.count(old) != 1: sys.exit('%d %s: the text is there %d times' % (i, what, s.count(old)))
    open(p, 'w').write(s.replace(old, new))
    r = subprocess.run([sys.executable, D + '/experiments/s1-aot/random_diff.py', '77', '1600', '16'], capture_output=True, text=True)
    last = r.stdout.strip().splitlines()[-1:] or [r.stderr[-300:]]
    n = last[0].split(';')[-1].strip()
    found = r.returncode == 1 and 'DIFFERENT' in n; missed += not found
    print('%-4s %2d %-46s %s' % ('ok' if found else 'MISS', i, what, n), flush=True)
    shutil.rmtree(D)
sys.exit(missed != 0)
