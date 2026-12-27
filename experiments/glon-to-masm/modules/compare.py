#!/usr/bin/env python3
"""compare.py GLON TARGET WORK N [SEED] -- image and pack, in Glon, must make the same bytes as image.py and pack.py.  GLON runs them and TARGET will load
what they make: OUT/glon and OUT/run/glon of ../build.sh, or faster ones.

The sources are programs/ of the compiler, the ones below, and N random programs.  Each is made a module and packed alone; then groups of up to six are packed
together, with sources read before them, and one of a group again with the words of the group.  What the Python tools refuse must be refused.
Exits 0 only if something was compared in every part and nothing differs.  A result is judged by itself first: two tools that both make nothing agree too."""
import glob, os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); sys.path[:0] = [UP, H]
from fuzz import Gen
import test
from packed import nested
BIG = 2 ** 59 - 1
SPECIAL = {                                                                       # what random programs hardly have
    'numbers': '[ a: func [ x ] [ + x %d ] b: func [ x ] [ - x %d ] c: func [ x ] [ + x -7 ] d: func [ x ] [ * 0 + x %d ] ]' % (BIG, BIG, 2 ** 58),
    'strings': '[ a: func [ x ] [ + x 1 ] say: func [ ] [ print "one; two [ three" print "" ] both: func [ x ] [ either x "yes: no" "\'no" ] ]',
    'set': "[ g: 0 a: func [ x ] [ set 'g x + g 1 ] b: func [ x ] [ y: x set 'z y + y z ] z: 1 kept: 'g again: func [ ] [ set 'z 5 'z ] ]",
    'inside': '[ make: func [ n ] [ func [ x ] [ + x n ] ] deep: func [ a ] [ reduce [ func [ b ] [ func [ c ] [ + a + b c ] ] func [ ] [ a ] ] ] sum: func [ n ] [ either < n 1 [ 0 ] [ + n sum - n 1 ] ] ]',
    'data': '[ table: [ 1 -2 [ word \'lit :get set: "text" ] [ ] ] made: reduce [ func [ q ] [ q ] ] sum: func [ n ] [ + n block-at made 0 ] other: func [ i ] [ block-at table i ] ]',
    'loops': '[ go: func [ n ] [ i: 0 t: 0 loop/while [ < i n ] [ t: + t i i: + i 1 ] loop/repeat 3 [ t: + t 1 ] t ] far: func [ n ] [ either = n 0 [ return 1 ] [ none ] * n far - n 1 ] ]',
    'long': '[ %s ]' % ' '.join('f%d: func [ x ] [ %s ]' % (i, ' '.join(['+ * x %d' % (i * 1000 + j) for j in range(40)] + ['x'] * 41)) for i in range(2))}
SPECIAL['written'] = '[ %s ]' % test.TEXTS
SPECIAL['left'] = test.V1                                                         # compiled code that is left for good, so that g2m/sites is in the module
REFUSED = {                                                                       # not to be packed, and what the reason names
    'masm': ('[ a: func [ x ] [ + x 1 ] b: func [ ] [ w: masm 0 [ ARITY 0 EXIT ] 1 ] ]', 'masm in a function'),
    'raw': ('[ a: func [ x ] [ + x 1 ] b: func [ ] [ w: raw 0 [ ] 1 ] ]', 'raw in a function')}


def run(*a, **env): return subprocess.run(a, capture_output=True, text=True, errors='replace', env=dict(os.environ, GLON=glon, **env), timeout=600)
def data(f): return open(f, 'rb').read() if os.path.isfile(f) else None
def whole_module(b): return b is not None and b.count(b'g2m/made-for?') == 2 and b.count(b'\ng2m/piece ') > 0 and b.endswith(b'.table\nnone\n]\n')
def whole_packed(b):
    """the sum fits, and there are as many cells as it says"""
    if not b or not re.fullmatch(rb'-?\d+( -?\d+)*\n', b): return False
    n = [int(x) for x in b.split()]; s = 0
    for x in n[:-1]: s = (x % 2 ** 32 + s) * 31 % 2 ** 32
    return n[-1] == 7 * s + 3 and len(n) == n[1] // 7 + 3 and len(n) > 20


def both(what, names, whole, python, ours, py, gl, **env):
    """runs the two; what is wrong, and if there was a result"""
    p, g = run(*python, **env), run(*ours, **env)
    if 'Traceback' in p.stderr and 'AssertionError' not in p.stderr: return '%s: Python failed: %s' % (what, p.stderr[-300:]), 0
    a, b = [data('%s/%s' % (py, n)) for n in names], [data('%s/%s' % (gl, n)) for n in names]
    if (p.returncode == 0) != (g.returncode == 0): return '%s: exits %d and %d: %s' % (what, p.returncode, g.returncode, (p.stderr + g.stderr)[-300:]), 0
    if p.returncode: return ('%s: refused, but a file was made' % what if any(x is not None for x in b) else ''), 0
    for n, x, y in zip(names, a, b):
        if not whole(n)(x): return '%s: %s of Python is not whole' % (what, n), 0
        if not whole(n)(y): return '%s: %s of Glon is not whole: %s' % (what, n, g.stderr[-300:]), 0
        if x != y: return '%s: %s differs at byte %d' % (what, n, next(i for i, (u, v) in enumerate(zip(x + b'\0', y + b'\1')) if u != v)), 0
    if p.stdout != g.stdout: return '%s: said %r and %r' % (what, p.stdout, g.stdout), 0
    return '', 1


def whole(n): return whole_module if n == 'module' else (lambda b: bool(b) and b.count(b'g2m/packed-words-for: ') == 1 and b.endswith(b'none\n]\n')) if n == 'words.glon' else whole_packed


def single(j):
    name, text = j; d = '%s/%s' % (work, name); shutil.rmtree(d, True); os.makedirs(d + '/py'); os.makedirs(d + '/gl'); s = d + '/%s.glon' % name; m = d + '/%s.masm' % name; open(s, 'w').write(text + '\n')
    p = run(sys.executable, UP + '/reference.py', s, m, '--partial')
    if data(m) is None: return name, 'nothing compiled' if p.returncode == 1 and 'Traceback' not in p.stderr else 'the compiler failed: ' + p.stderr[-300:], None, None
    why, n = both(name + ', image', ['module'], whole, [sys.executable, H + '/image.py', target, m, d + '/py/module'], [H + '/image', target, m, d + '/gl/module'], d + '/py', d + '/gl')
    if why or not n: return name, '', why or name + ', image: refused', None
    shutil.copy(d + '/py/module', d + '/%s.module.glon' % name)
    why, n = both(name + ', pack', ['words.glon', name + '.packed'], whole, *[[*tool, target, d + '/' + o, s, m, d + '/%s.module.glon' % name] for tool, o in (([sys.executable, H + '/pack.py'], 'py'), ([H + '/pack'], 'gl'))], d + '/py', d + '/gl')
    return name, '', why, n


def group(j):
    k, names, before = j; d = '%s/group%d' % (work, k); shutil.rmtree(d, True); os.makedirs(d); files = lambda ns: [f % (work, n, n) for n in ns for f in ('%s/%s/%s.glon', '%s/%s/%s.masm', '%s/%s/%s.module.glon')]
    b = [x for n in before for x in ('--before', '%s/%s/%s.glon' % (work, n, n))]; env = {'SLOTS': str(1 + k % 9)}
    tools = (([sys.executable, H + '/pack.py'], 'py'), ([H + '/pack'], 'gl'))
    why, n = both('group %d, %s' % (k, ' '.join(names)), ['words.glon'] + [x + '.packed' for x in names], whole, *[[*t, target, d + '/' + o, *b, *files(names)] for t, o in tools], d + '/py', d + '/gl', **env)
    if why or not n: return why, n, 0
    again = names[k % len(names):][:1]; words = ['--words', d + '/py/words.glon']
    why, n2 = both('group %d again, %s' % (k, again[0]), [again[0] + '.packed'], whole, *[[*t, target, d + '/' + o + '2', *words, *b, *files(again)] for t, o in tools], d + '/py2', d + '/gl2')
    # words of one alone are too few for the others, most often: then both must refuse, for the same words
    if not why:
        run(sys.executable, H + '/pack.py', target, d + '/few', *files(names[:1])); a = [run(*t, target, d + '/' + o + '3', '--words', d + '/few/words.glon', *files(names[-1:])) for t, o in tools]
        if (a[0].returncode == 0) != (a[1].returncode == 0): why = 'group %d, few words: exits %d and %d %s' % (k, a[0].returncode, a[1].returncode, a[1].stderr[-300:])
        elif a[0].returncode and 'needs new words or more functions' not in a[1].stderr: why = 'group %d, few words: %s' % (k, a[1].stderr[-300:])
        elif a[0].returncode == 0 and data('%s/py3/%s.packed' % (d, names[-1])) != data('%s/gl3/%s.packed' % (d, names[-1])): why = 'group %d, few words: differs' % k
        else: few.append(a[0].returncode != 0)
    return why, n, n2


def refused(j):
    name, (text, why) = j; r = single((name, text)); d = '%s/%s' % (work, name)
    if r[2]: return r[2]
    g = run(H + '/pack', target, d + '/gl4', *['%s/%s.%s' % (d, name, e) for e in ('glon', 'masm', 'module.glon')])
    return '' if g.returncode and why in g.stderr and not os.path.exists(d + '/gl4') else '%s was not refused: %s' % (name, g.stderr[-300:])


if __name__ == '__main__':
    if len(sys.argv) not in (5, 6): sys.exit(__doc__)
    glon, target, work = map(os.path.abspath, sys.argv[1:4]); count = int(sys.argv[4]); seed = int(sys.argv[5]) if len(sys.argv) > 5 else 1; bad = []; few = []; shutil.rmtree(work, True); os.makedirs(work)
    jobs = [(os.path.basename(f)[:-5], open(f).read()) for f in sorted(glob.glob(UP + '/programs/*.glon'))] + list(SPECIAL.items()); must = {n for n, _ in jobs}
    for i in range(count): r = random.Random(seed * 1000003 + i); src, _ = Gen(r).program(); jobs.append(('r%d' % i, src.rstrip()[:-1] + nested(r) + '\n]'))
    good = []; none = []
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for name, skipped, why, n in pool.map(single, jobs):
            if skipped: none.append(name); bad += ['%s: %s' % (name, skipped)] * (name in must or skipped != 'nothing compiled')
            elif why: bad.append(why)
            elif n: good.append(name)
            else: none.append(name); bad += [name + ' was refused'] * (name in must)
        r = random.Random(seed); pool_names = [n for n in good]; groups = []
        for k in range(max(4, count // 8) if len(good) > 7 else 0): names = r.sample(pool_names, r.randint(2, 6)); groups.append((k, names, r.sample(pool_names, k % 3)))
        if groups: groups.append((len(groups), pool_names[:6], []))                       # always as many as six
        gs = list(pool.map(group, groups)); bad += [w for w, _, _ in gs if w]; bad += [w for w in pool.map(refused, REFUSED.items()) if w]
    for b in bad: print('BAD ' + b)
    a, b = sum(n for _, n, _ in gs), sum(n for _, _, n in gs)
    print('%d of %d sources made the same module and the same packed module; %d of %d groups the same, %d again with their words; %d times too few words were refused; %d sources to refuse; %d differ or failed' % (len(good), len(jobs), a, len(groups), b, sum(few), len(REFUSED), len(bad)))
    sys.exit(bool(bad) or not (good and a and b and any(few)))
