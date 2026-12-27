#!/usr/bin/env python3
"""check-compare.py GLON WORK -- does compare.py notice?  GLON and WORK as for compare.py.  In a copy of this directory the compiler in Glon, the one in Python, or
both are made to give nothing, an empty file, a part of one, or a file and the wrong answer.  When both do the same wrong thing there is no difference to see,
and it must be noticed all the same.  The first line is the copy as it is, which must pass."""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); os.environ.setdefault('CELLS', os.path.abspath(H + '/../s1-aot-glon/cells.glon'))      # compare.py looks at it from a copy of this directory
WRAP = '''#!/usr/bin/env python3
if __name__ != '__main__': from reference_real import *
else:
    import hashlib, os, re, subprocess, sys
    H = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[2]; how = %r
    p = subprocess.run([*%r, *sys.argv[1:]], capture_output=True, text=True); said, err, code = p.stdout, p.stderr, p.returncode; made = os.path.exists(out)
    def put(b): open(out, 'wb').write(b)
    def named(b): b = re.sub(rb'(?m)^;; content .*\\n', b'', b); at = b.index(b'\\n', b.index(b';; source')) + 1; return b[:at] + b';; content ' + hashlib.sha256(b).hexdigest().encode() + b'\\n' + b[at:]
    if how == 'silent': said = err = ''; code = 1; made and os.remove(out)
    elif how == 'halted': said, err, code = '', 'glon: ** halted IP=0 SP=0 RP=0', 3; made and os.remove(out)
    elif made:
        b = open(out, 'rb').read()
        if how == 'no file': os.remove(out)
        elif how == 'no file, exit 1': os.remove(out); code = 1
        elif how == 'empty': put(b'')
        elif how == 'cut': put(b[:len(b) // 2])
        elif how == 'last line': put(b[:-2])
        elif how == 'cut, named again': put(named(b[:b.rindex(b'do [')]))
        elif how == 'one function less': put(named(re.sub(rb'(?m)^(?:\\S+\\.entry: g2m/entry|g2m/sealed-entry) .*\\n', b'', b, count=1)))
        elif how == 'exit 1': code = 1
        if how != 'exit 1' and os.path.exists(out) and open(out, 'rb').read() == b: open(%r, 'w').write('x')      # nothing was spoiled
    sys.stdout.write(said); sys.stderr.write(err); sys.exit(code)
'''
BOTH = ['no file', 'silent', 'halted', 'empty', 'cut', 'last line', 'cut, named again', 'one function less', 'exit 1']
CASES = [('as it is', None, '')] + [('Glon: ' + h, h, 'g') for h in BOTH + ['no file, exit 1']] + [('both: ' + h, h, 'gp') for h in BOTH] + [('both, after a good run: no file', 'no file', 'gpo'),
         ('programs/ is empty', None, 'e'), ('stops are expected but there are none', None, 's')]


def one(k):
    what, how, who = CASES[k]; d = '%s/%d' % (work, k); shutil.rmtree(d, True); shutil.copytree(H, d + '/x', ignore=shutil.ignore_patterns('lean', 'results', '__pycache__', 'modules')); x = d + '/x/'
    os.symlink(H + '/../s1-aot-glon', d + '/s1-aot-glon'); cmd = [sys.executable, x + 'compare.py', glon, d + '/w', '2', '1'] + (['--stops', '1'] if 's' in who else [])
    if 'o' in who: assert subprocess.run(cmd, capture_output=True).returncode == 0
    if 'e' in who: shutil.rmtree(x + 'programs'); os.mkdir(x + 'programs')
    if 'p' in who: os.rename(x + 'reference.py', x + 'reference_real.py'); open(x + 'reference.py', 'w').write(WRAP % (how, [sys.executable, x + 'reference_real.py'], d + '/whole'))
    if 'g' in who: os.rename(x + 'glon-to-masm', x + 'real'); open(x + 'glon-to-masm', 'w').write(WRAP % (how, ['sh', x + 'real'], d + '/whole')); os.chmod(x + 'glon-to-masm', 0o755)
    p = subprocess.run(cmd, capture_output=True, text=True); last = p.stdout.strip().split('\n')[-2:]
    # a traceback is no answer, and a fault that was not put in proves nothing
    ok = 'Traceback' not in p.stderr and len(last) == 2 and p.returncode == (1 if k else 0) and not os.path.exists(d + '/whole')
    if ok: shutil.rmtree(d)
    return ok, what, '; '.join(last) + p.stderr[-300:]


if len(sys.argv) != 3: sys.exit(__doc__)
glon, work = map(os.path.abspath, sys.argv[1:]); os.makedirs(work, exist_ok=True); missed = 0
with ThreadPoolExecutor(2) as pool:
    for i, (ok, what, said) in enumerate(pool.map(one, range(len(CASES)))): missed += not ok; print('%-44s %-8s %s' % (what, ('noticed' if i else 'passes') if ok else 'MISSED', said), flush=True)
print('%d planted faults, %d missed' % (len(CASES) - 1, missed)); sys.exit(missed > 0)
