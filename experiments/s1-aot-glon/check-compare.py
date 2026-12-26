#!/usr/bin/env python3
"""check-compare.py GLON WORK -- do compare.py and replay.py notice?  GLON is a program for translate-glon.  In a copy of this directory and ../s1-aot one
translator or both are made to give nothing, an empty file, a part of one, or no answer.  When both do the same wrong thing there is no difference to see, and it
must be noticed all the same.  Two parts run, `programs` and `refused`, then replay.py on what compare.py kept."""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.abspath(H + '/../s1-aot'); R = os.path.abspath(H + '/../..')
WRAP = '''#!/usr/bin/env python3
import hashlib, os, re, subprocess, sys
out = sys.argv[1]; how = %r; p = subprocess.run([*%r, *sys.argv[1:]], capture_output=True, text=True); said, err, code = p.stdout, p.stderr, p.returncode; made = os.path.exists(out)
def put(b): open(out, 'wb').write(b)
def named(b): b = re.sub(rb'(?m)^(#define S1_AOT_ID ").*"$', rb'\\1"', b); return b.replace(b'S1_AOT_ID ""', b'S1_AOT_ID "' + hashlib.sha256(b).hexdigest()[:16].encode() + b'"', 1)
if how == 'crash': made and os.remove(out); said, err, code = '', 'Traceback (most recent call last):', 1
elif how == 'silent': made and os.remove(out); said = err = ''; code = 1
elif made:
    b = open(out, 'rb').read()
    if how == 'no file': os.remove(out)
    elif how == 'empty': put(b'')
    elif how == 'cut': put(b[:len(b) // 2])
    elif how == 'cut, named again': put(named(b[:b.rindex(b'case ')] + b'#endif\\n'))
    elif how == 'another name': put(re.sub(rb'(S1_AOT_ID ")\\w{16}', rb'\\g<1>0123456789abcdef', b))
    if os.path.exists(out) and open(out, 'rb').read() == b: open(%r, 'w').write('x')      # nothing was spoiled
sys.stdout.write(said); sys.stderr.write(err); sys.exit(code)
'''
FAULTS = ['no file', 'crash', 'silent', 'empty', 'cut', 'cut, named again', 'another name']
CASES = [('as it is', None, '')] + [('Glon: ' + h, h, 'g') for h in FAULTS] + [('both: ' + h, h, 'gp') for h in FAULTS]


def one(k):
    what, how, who = CASES[k]; d = '%s/%d' % (work, k); shutil.rmtree(d, True); os.makedirs(d + '/experiments')
    for f in os.listdir(R):
        if f != 'experiments': os.symlink(R + '/' + f, d + '/' + f)
    os.symlink(R + '/experiments/s1-fast', d + '/experiments/s1-fast')
    for x in H, A: shutil.copytree(x, d + '/experiments/' + os.path.basename(x), ignore=shutil.ignore_patterns('results', 'lean', '__pycache__'))
    g, p = d + '/experiments/s1-aot-glon/', d + '/experiments/s1-aot/'; env = dict(os.environ, FEW='1', JOBS='2', KEEP=d + '/kept'); said = []; right = []
    if 'g' in who: os.rename(g + 'translate-glon', g + 'real'); open(g + 'translate-glon', 'w').write(WRAP % (how, ['sh', g + 'real'], d + '/whole')); os.chmod(g + 'translate-glon', 0o755)
    if 'p' in who: os.rename(p + 'translate.py', p + 'real.py'); open(p + 'translate.py', 'w').write(WRAP % (how, [sys.executable, p + 'real.py'], d + '/whole'))
    for part in 'programs', 'refused':
        q = subprocess.run([sys.executable, g + 'compare.py', glon, d + '/w', part], capture_output=True, text=True, env=env); right.append(q.returncode == (1 if k else 0) and 'compared' in q.stdout); said.append(q.stdout.strip().split('\n')[-1])
    # the kept inputs were kept by a good compare.py (the first case), so that only the translators are wrong here; and once more what a wrong one kept
    for kept in ([work + '/0/kept'] if k else []) + [d + '/kept']:
        if who.startswith('sh') or (k and not os.path.exists(kept)): continue
        q = subprocess.run([sys.executable, g + 'replay.py', glon, kept], capture_output=True, text=True, env=env); right.append(q.returncode == (1 if k else 0)); said.append('replay: ' + (q.stdout + q.stderr).strip().split('\n')[-1][:80])
    if os.path.exists(d + '/whole'): right.append(False); said.append('the fault was not put in')
    if all(right) and k: shutil.rmtree(d)
    return all(right), what, '; '.join(s for s, r in zip(said, right) if not r or not k) or '%d of %d ways' % (sum(right), len(right))


if len(sys.argv) != 3: sys.exit(__doc__)
glon, work = map(os.path.abspath, sys.argv[1:]); os.makedirs(work, exist_ok=True); missed = 0; shutil.rmtree(work + '/none', True); os.mkdir(work + '/none')
with ThreadPoolExecutor(2) as pool:
    first = [one(0)]                                             # keeps the inputs for the others
    for i, (ok, what, said) in enumerate(first + list(pool.map(one, range(1, len(CASES))))): missed += not ok; print('%-32s %-8s %s' % (what, ('noticed' if i else 'passes') if ok else 'MISSED', said), flush=True)
    for what, kept, spoil in ('replay.py: an empty folder', work + '/none', None), ('replay.py: no such folder', work + '/nowhere', None), ('replay.py: an input was lost', work + '/0/kept', 'p1.json'):
        if spoil: os.remove(kept + '/' + spoil)
        q = subprocess.run([sys.executable, H + '/replay.py', glon, kept], capture_output=True, text=True); ok = q.returncode == 1 and 'Traceback' not in q.stderr; missed += not ok
        print('%-32s %-8s %s' % (what, 'noticed' if ok else 'MISSED', (q.stdout + q.stderr).strip().split('\n')[-1][:120]))
print('%d planted faults, %d missed' % (len(CASES) + 2, missed)); sys.exit(missed > 0)
