#!/usr/bin/env python3
"""check-compare.py GLON TARGET WORK [PART OF] -- does compare.py notice?  Its arguments as for compare.py.  In a copy of this directory image and pack, or they and
their Python versions, are made to give nothing, an empty file, a part of one, or the wrong answer; or one thing is changed in image.glon or pack.glon.
The first line is the copy as it is, which must pass.  PART OF: only one part of so many of the faults, to run several at the same time."""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H)
WRAP = '''#!/usr/bin/env python3
import os, subprocess, sys
how = %r; a = sys.argv[1:]; p = subprocess.run([*%r, *a], capture_output=True, text=True); said, err, code = p.stdout, p.stderr, p.returncode
outs = [a[2]] if %r == 'image' else [a[1] + '/' + n for n in (os.listdir(a[1]) if os.path.isdir(a[1]) else ())]
if code == 0:
    for o in outs:
        b = open(o, 'rb').read()
        if how == 'no file': os.remove(o)
        elif how == 'empty': open(o, 'wb').write(b'')
        elif how == 'cut': open(o, 'wb').write(b[:len(b) // 2])
        elif how == 'without its last number': open(o, 'wb').write(b.rstrip().rsplit(b' ', 1)[0] + b'\\n')
    if how == 'silent': said = ''
    if how in ('exit 1', 'no file, exit 1'): code = 1
    if how == 'no file, exit 1': [os.remove(o) for o in outs]
sys.stdout.write(said); sys.stderr.write(err); sys.exit(code)
'''
FILES = ['no file', 'empty', 'cut', 'without its last number', 'no file, exit 1']
CASES = [('as it is', None)] + [('Glon: ' + h, ('wrap', h, 0)) for h in FILES + ['silent', 'exit 1']] + [('both: ' + h, ('wrap', h, 1)) for h in FILES] + [(w, ('edit', f, a, b)) for w, f, a, b in [
    ('no address is marked', 'image.glon', 'i/pairs 1 w\n', ''), ('large numbers are left out', 'image.glon', 'i/pairs 2 w\n', ''), ('a row of 199 numbers', 'image.glon', '= k * 200 / k 200', '= k * 199 / k 199'),
    ('an address is one too high', 'image.glon', 'put/int - b/clip i/a + i/at k i/from', 'put/int + 1 - b/clip i/a + i/at k i/from'), ('the room is one too small', 'image.glon', 'put/int i/rest', 'put/int - i/rest 1'),
    ('a number below 0 as one above', 'pack.glon', 'LIT 4 LIT SCRATCH_B @ LIT 7 MUL SUB', 'LIT 1 LIT SCRATCH_B @ LIT 7 MUL SUB'), ('what depends on a call does not', 'pack.glon', 'either dep [ 6 ] [ 5 ]', '5'),
    ('no function is inside another', 'pack.glon', 'b/set p/mine s + inside 2', 'b/set p/mine s 1'), ('func is an ordinary word', 'pack.glon', 'k * 7 a/count', 'k * 7 0'), ('another start for the sum', 'pack.glon', 'LIT 0 LIT SCRATCH_C !\n  su-loop', 'LIT 1 LIT SCRATCH_C !\n  su-loop'),
    ('words are not refused', 'pack.glon', '[ p/needs ]', '[ none ]'), ('masm in a function is not refused', 'pack.glon', 'n/of "masm" n/of "raw"', 'n/of "no-masm" n/of "no-raw"'), ('the functions of the source are left out', 'pack.glon', '    p/own\n', ''),
    ('g2m/sites goes to and fro', 'pack.glon', 'either either = name n/sites [ 1 ]', 'either either 0 [ 1 ]'), ('one module is begun from inside the one before', 'pack.glon', '        p/words-of :w/plain\n        p/words-of :w/variables\n        p/modules given\n',
        '        p/each func [then] [ p/statements  p/all-funcs :w/plain  then ] func [] [ p/each func [then] [ p/statements  p/all-funcs :w/variables  then ] func [] [ p/modules given ] ]\n'),
    ('one place too few for functions', 'pack.glon', '[ < k * p/pool slots ]', '[ < k - * p/pool slots 1 ]')]]


def one(k):
    what, how = CASES[k]; d = '%s/%d' % (work, k); shutil.rmtree(d, True); shutil.copytree(UP, d + '/x', ignore=shutil.ignore_patterns('lean', 'results', '__pycache__')); m = d + '/x/modules/'; os.symlink(UP + '/../s1-aot-glon', d + '/s1-aot-glon')
    if how and how[0] == 'wrap':
        for t in ['image', 'pack']:
            os.rename(m + t, m + t + '-real'); open(m + t, 'w').write(WRAP % (how[1], ['sh', m + t + '-real'], t)); os.chmod(m + t, 0o755)
            if how[2]: os.rename(m + t + '.py', m + t + '_real.py'); open(m + t + '.py', 'w').write(WRAP % (how[1], [sys.executable, m + t + '_real.py'], t))
    elif how: t = open(m + how[1]).read(); assert t.count(how[2]) == 1, how; open(m + how[1], 'w').write(t.replace(how[2], how[3]))
    p = subprocess.run([sys.executable, m + 'compare.py', glon, target, d + '/w', '0'], capture_output=True, text=True); last = p.stdout.strip().split('\n')
    # a traceback is no answer
    ok = 'Traceback' not in p.stderr and len(last[-1].split(';')) == 5 and p.returncode == (1 if k else 0)
    if ok: shutil.rmtree(d)
    return ok, what, '%s ... %s%s' % (last[0][:110], last[-1].split('; ')[-1], p.stderr[-300:])


if len(sys.argv) not in (4, 6): sys.exit(__doc__)
glon, target, work = map(os.path.abspath, sys.argv[1:4]); part, of = map(int, sys.argv[4:]) if len(sys.argv) > 4 else (0, 1); os.makedirs(work, exist_ok=True); missed = 0; mine = [k for k in range(len(CASES)) if k % of == part % of]
with ThreadPoolExecutor(2) as pool:
    for i, (ok, what, said) in zip(mine, pool.map(one, mine)): missed += not ok; print('%-52s %-8s %s' % (what, ('noticed' if i else 'passes') if ok else 'MISSED', said), flush=True)
print('%d planted faults, %d missed' % (len([k for k in mine if k]), missed)); sys.exit(missed > 0)
