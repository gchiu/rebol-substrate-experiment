#!/usr/bin/env python3
"""deep.py GLON WORK N [SEED] [--margin CELLS] -- sources nested 3 to 14 deep, every construct in every other, N of them at random.  The compiler in Glon must
compile each one to the same file as reference.py, or end with the error source-too-deep and write nothing.  It must never stop the machine or run on.
--margin CELLS makes a copy of the compiler that looks for that much room only: with 0 this test must fail.  GLON: OUT/glon of build.sh, or a faster one."""
import collections, os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
WAYS = ['either = x {i} [ {i} ] [ {b} ]', 'either = x {i} [ {b} ] [ {i} ]', 'either {b} [ 1 ] [ 0 ]', '+ x {b}', '- {b} y', '= {b} 3', 'g 1 {b}', 'y: {b}', 'print {b}', 's/raw-at t {b}',
        'loop/while [ > x {i} ] [ x: - x 1 {b} ]', 'loop/while [ {b} ] [ x: - x 1 ]', 'loop/repeat {b} [ y: 1 ]', 'loop/repeat 2 [ y: {b} ]',
        "loop/range 'k{i} 0 3 [ y: + k{i} {b} ]", "loop/range 'k{i} {b} 3 [ y: 1 ]"]


def source(seed):
    r = random.Random(seed); b = r.choice(['1', 'x', 'y', '- x 1'])
    for i in range(r.randrange(3, 15)): b = r.choice(WAYS).format(i=i, b=b)
    return '[ t: b/make 5 g: func [a b] [ + a b ] f: func [x] [ y: 0 %s%s ] ]' % (r.choice(['', 'return ']), b)


def one(seed):
    s, o, q = ('%s/%d.%s' % (work, seed, x) for x in ('glon', 'masm', 'python')); open(s, 'w').write(source(seed))
    for f in (o, q):
        if os.path.exists(f): os.remove(f)
    try: p = subprocess.run(['sh', where + '/glon-to-masm', s, o, '--partial'], capture_output=True, text=True, timeout=60, env={**os.environ, 'GLON': glon})
    except subprocess.TimeoutExpired: return seed, 'DOES NOT END'
    said = p.stdout + p.stderr
    if p.returncode == 3 and 'source-too-deep' in said and not os.path.exists(o): return seed, 'too deep'
    if p.returncode: return seed, 'STOPPED: ' + ' '.join(said.split())[-150:]
    subprocess.run([sys.executable, H + '/reference.py', s, q, '--partial'], capture_output=True)
    return seed, 'compiled' if os.path.exists(q) and open(o, 'rb').read() == open(q, 'rb').read() else 'DIFFERENT'


a = sys.argv[1:]; margin = None
if '--margin' in a: i = a.index('--margin'); margin = a[i + 1]; del a[i:i + 2]
if len(a) < 3: sys.exit(__doc__)
glon, work = map(os.path.abspath, a[:2]); first = int(a[3]) if len(a) > 3 else 0; os.makedirs(work, exist_ok=True); where = H; count = collections.Counter()
if margin is not None:
    where = work + '/x/glon-to-masm'; shutil.rmtree(work + '/x', True); os.makedirs(where)
    os.symlink(H + '/../s1-aot-glon', work + '/x/s1-aot-glon'); shutil.copy(H + '/glon-to-masm', where)
    for f in os.listdir(H):
        if f.endswith('.glon'): open(where + '/' + f, 'w').write(re.sub(r'(?m)^    c/deep \d+$', '    c/deep ' + margin, open(H + '/' + f).read()))
with ThreadPoolExecutor(os.cpu_count()) as pool:
    for seed, how in pool.map(one, range(first, first + int(a[2]))):
        count[how.split(':')[0]] += 1
        if how[0].isupper() and count[how.split(':')[0]] <= 5: print(seed, how)
wrong = sum(n for k, n in count.items() if k[0].isupper())
if not count['compiled'] or not count['too deep']: wrong += 1; print('WRONG: both results must occur')
print(', '.join('%s %d' % x for x in sorted(count.items()))); sys.exit(wrong > 0)
