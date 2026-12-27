#!/usr/bin/env python3
"""replace.py BUILD WORK [RELOADS [ROUNDS [BACKEND...]]] -- modules that a running Glon loads again and again, with nothing used up (unpack.glon, pack.py).
BUILD/run/glon runs programs and BUILD/glon also has the file module; BACKEND: other Glons that must say the same as BUILD/run/glon.

hard      functions of old versions that are kept, all slots held, a version replaced while it runs, a file that was cut short
once      an ordinary module replaced while it runs is closed once only: by then the collector may have given its functions' memory to something else
between   what a block in another slot points to, or only a running block has, is held
gone      a module that is taken out is gone
steps     loading in steps: given up, or something fails, at every step; damaged text; what a program may do in between; no room for the code of both
tasks     a task loads modules in steps while another waits in a call of an old version, and a third calls and makes garbage
held      a block that only a waiting task runs, or the main program while tasks run, is held; what calls left on the stack is not
full      with too little stack, in the main program and in tasks, also when it is given up, or too little memory: refused as a whole, and the program goes on
names     the same when there is no place for a module's new names; with just enough it is loaded
stress    long random sessions, SESSIONS of them (from the environment, such as 1-4, which is the default, or 0-0 for none): a task does everything above in any
          order, while two others wait in calls of whatever version they began in
plain     a compiled file without a module, then packed modules
reloads   two versions in turn, RELOADS times: the answers, and how much permanent memory that took
live      the traffic simulation goes on while its rules are read from disk, ROUNDS times, against the evaluator; not with 0"""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); R = os.path.abspath(UP + '/../..'); sys.path.insert(0, H); import pack
S, L, A, M, U = UP + '/support.glon', UP + '/link.glon', H + '/arena.glon', H + '/modules.glon', H + '/unpack.glon'
WANT = {'errors': '0 0 0 1 0 0 0', 'hard': '18 18 9 9 18 9 165 1 165 18 9 18 70 18 18 1 12 165 70 63 1 70', 'once': '12 1001 0 1002 70', 'between': '1 0 0 0 1 0 0 1', 'gone': '165 1 1 165', 'steps': '27 0 0 0 0 0', 'tasks': '12 16 0 0 16 0', 'held': '0 1 1 0 1 1 0 0', 'full': '0 0 1 1 0 0 1 1 0 0 1 1 0 0 1 1 0 0 1 1 0 0 1 1 0 0', 'names 33': '1 1 0', 'names 34': '165 70 0', 'plain': '165 1 70 18 1 165 18 1'}
TURNS = '''[ g2m/slots 3 8192  rounds: 0  wrong: 0
turn: func [ text want other ] [ g2m/load text  either = want sum 5 [ none ] [ set 'wrong + wrong 1 ]  either = other odd 0 [ none ] [ set 'wrong + wrong 1 ]  set 'rounds + rounds 1 ]
turn v1 165 12  before: lhp  loop/repeat %d [ turn v2 70 63 turn v1 165 12 ]  print rounds print wrong print - lhp before none ]'''


def write(name, text): open(name, 'w', newline='\n').write(text); return name
def read(name): return open(name).read()
def python(*a):
    p = subprocess.run([sys.executable, *a], capture_output=True, text=True)
    if p.returncode: sys.exit('%s\n%s%s' % (a, p.stdout, p.stderr))
def run(*a):
    try: p = subprocess.run(a, capture_output=True, text=True, errors='replace', timeout=600)
    except subprocess.TimeoutExpired: return ['no end']
    return re.sub(r'^#\[(func|raw)\]$', '', p.stdout, flags=re.M).split() + (['exit %d: %s' % (p.returncode, p.stderr[-400:])] if p.returncode else [])
def module(glon, name, source):
    write(name + '.glon', source); python(UP + '/reference.py', name + '.glon', name + '.masm'); python(H + '/image.py', glon, name + '.masm', name + '.module')
def text(name, packed):
    """as a source; a string there has at most 512 bytes"""
    return write(name + '.glon', '[\n%s: ""\n' % name + ''.join("set '%s s/+ %s \"%s\"\n" % (name, name, packed[i:i + 480].replace('\n', ' ')) for i in range(0, len(packed), 480)) + 'none\n]\n')


def smaller(name, cells): return write(name, read(A).replace(' '.join(['EXIT'] * 120), ' '.join(['EXIT'] * (cells // 17))).replace('arena-size: 2040', 'arena-size: %d' % cells))
def small_tasks():
    """the task module without the words that this does not use: with all of them there is no room for the loader's own code"""
    t = read(os.environ.get('GLON_TASK') or R + '/modules/task.glon')
    for w in 'task-wait', 'self', 'task-wake', 'task-cancel', 'task-state', 'tasks/pending?', 'task-resp-set', 'task-resp-get', 'task-resp-get-for': t, n = re.subn(r'^%s: raw .*?^\]\n' % re.escape(w), '', t, flags=re.M | re.S); assert n == 1, w
    return write('task-small.glon', t)


def many(leave):
    return write('many%d.glon' % leave, '[ leave: %d many: [ %s ] none ]\n' % (leave, ' '.join('[ %s ]' % ' '.join('many%d' % (100 * i + j) for j in range(100)) for i in range(10))))
def stress(glon, tasks, seed):
    said = run(glon, *tasks, write('seed%d.glon' % seed, '[ seed: %d turns: 300 none ]' % seed), H + '/replace/stress.glon')
    ok = said[:3] == ['555555', '0', '300'] and len(said) == 20; n = said[3:]
    return ok, ok and '%s loaded, %s refused, %s given up, %s errors; %s waiting calls, %s with a change meanwhile; up to %s old functions kept; %s times too deep; refused for: %s' % (*n[:8], ', '.join(
        '%s %s' % p for p in zip(n[8:], ('slots', 'code', 'damaged', 'error', 'stack', 'memory', 'stack error', 'other words', 'size')) if p[0] != '0')) or ' '.join(said)[-300:]


def staged():
    """an ordinary module's statements, to be done inside a function"""
    show = lambda x: '[ %s ]' % ' '.join(map(show, x)) if isinstance(x, list) else getattr(x, 'text', x)
    return write('staged.glon', '[ staged: [\n%s\n] none ]\n' % '\n'.join(map(show, pack.statements('two.glon', 'two.masm', 'two.module'))))


def versions(glon):
    source = read(R + '/demo/shop/demos/nasch.glon'); steps = source[:source.index('\n]\n', source.index('nasch-step: func')) + 3] + 'none\n]\n'
    other = steps.replace('[ either > v2 0 [ - v2 1 ] [ 0 ] ]', '[ either > v2 1 [ - v2 2 ] [ 0 ] ]'); assert other != steps       # cars that brake at random do so by two
    module(glon, 'steps-a', steps); module(glon, 'steps-b', other)
    python(H + '/pack.py', glon, 'steps', 'steps-a.glon', 'steps-a.masm', 'steps-a.module', 'steps-b.glon', 'steps-b.masm', 'steps-b.module')
    for v in 'ab': os.replace('steps/steps-%s.packed' % v, 'steps-%s.packed' % v)
    write('nasch.glon', source); return source, other


def live(build, rounds):
    glon = build + '/run/glon'; source, other = versions(glon)
    # beside the file module there is less room for code
    small = smaller('arena-small.glon', 1445)
    nasch = 'nasch.glon'; n = write('rounds.glon', '[ rounds: %d none ]' % rounds); program = H + '/replace/live.glon'
    i = other.index('nasch-rule123: func'); rule = other[i:other.index('\n]\n', i) + 2].replace('nasch-rule123: func', 'rule-b: func', 1)
    ref = write('evaluated.glon', '''[ rule-a: :nasch-rule123 %s nasch-init-seed 1 nasch-init %s
k: rounds  loop/while [ > k 0 ] [ either = k * 2 / k 2 [ nasch-rule123: :rule-a ] [ nasch-rule123: :rule-b ]  loop/repeat 5 [ nasch-step ]  print look  k: - k 1 ] none ]''' % (rule, re.search(r'^look: .*$', read(program), re.M)[0]))
    want = run(glon, nasch, n, ref); got = run(build + '/glon', '--io-root', '.', '--allow-file-read', S, L, small, M, R + '/modules/file.glon', nasch, 'steps/words.glon', U, 'lhp.glon', n, program)
    # at the end the expression that called back is still in permanent memory: some cells
    ok = len(want) == rounds and got[1:-1] == want and 0 <= int(got[-1]) - int(got[0]) < 16
    return ok, '%d replacements while it ran; the last state %s, evaluated %s; permanent memory up to %s, then %s' % (len(got) - 2, got[-2], want[-1], got[0], got[-1])


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    build, work = map(os.path.abspath, sys.argv[1:3]); reloads, rounds = (int(x) for x in (sys.argv[3:5] + ['100', '20'][len(sys.argv[3:5]):])); glon = build + '/run/glon'; others = [os.path.abspath(p) for p in sys.argv[5:]]
    os.makedirs(work, exist_ok=True); os.chdir(work); src = read(H + '/test.py'); ns = {'__file__': H + '/test.py', '__name__': 'test'}; exec(compile(src.replace('\nmain()\n', '\n'), 'test.py', 'exec'), ns)
    one = ns['V1']; module(glon, 'one', one); module(glon, 'two', one.replace('[ * scale * w h ]', '[ + scale * w h ]').replace('[ + n deep - n 1 i ]', '[ * 2 + n deep - n 1 i ]'))
    os.environ['SLOTS'] = '5'; python(H + '/pack.py', glon, '.', 'one.glon', 'one.masm', 'one.module', 'two.glon', 'two.masm', 'two.module'); packed = read('one.packed'); cut = packed[:packed.rindex(' ', 0, 3000) + 1]
    write('lhp.glon', '[ lhp: func [] [ g2m/number-at 25035 ] none ]'); base = [S, L, A, M, 'words.glon', U, 'one.glon', text('v1', packed), text('v2', read('two.packed')), text('v3', cut), 'lhp.glon']
    tasks = [small_tasks(), S, L, smaller('arena-tasks.glon', 952), M] + base[4:]
    ordinary = [S, L, A, M, write('gc.glon', '[ gc: masm 0 [ CALL collect ARITY 0 EXIT ] none ]'), 'one.glon', 'one.module', staged()]; n = reloads // 2; turns = write('turns.glon', TURNS % n); jobs = []
    for g in [glon] + others:
        for name, want, files in ('hard', WANT['hard'], base + [H + '/replace/hard.glon']), ('once', WANT['once'], ordinary + [H + '/replace/once.glon']), ('between', WANT['between'], base + [H + '/replace/between.glon']), ('steps', WANT['steps'], base + [H + '/replace/steps.glon']), ('tasks', WANT['tasks'], tasks + [H + '/replace/tasks.glon']), ('held', WANT['held'], tasks + [H + '/replace/held.glon']), ('errors', WANT['errors'], tasks + [H + '/replace/errors.glon']), ('plain', WANT['plain'], base[:2] + [smaller('arena-plain.glon', 1156), M] + base[4:7] + ['one.masm'] + base[7:] + [H + '/replace/plain.glon']), ('full', WANT['full'], tasks + [H + '/replace/full.glon']), ('names 33', WANT['names 33'], tasks + [many(33), H + '/replace/names.glon']), ('names 34', WANT['names 34'], tasks + [many(34), H + '/replace/names.glon']), ('gone', WANT['gone'], ordinary + [H + '/replace/gone.glon']), ('reloads', '%d 0 0' % (2 * n + 1), base + [turns]):
            jobs.append((name + ', ' + os.path.basename(g), lambda g=g, want=want, files=files: (lambda got: (got == want, got))(' '.join(run(g, *files)))))
        low, high = map(int, os.environ.get('SESSIONS', '1-4').split('-'))
        for seed in range(low, high + 1) if high else (): jobs.append(('stress %d, %s' % (seed, os.path.basename(g)), lambda g=g, seed=seed: stress(g, tasks, seed)))
    bad = 0; jobs += [('live', lambda: live(build, rounds))] if rounds else []
    with ThreadPoolExecutor(3) as pool:
        for (name, _), (ok, said) in zip(jobs, pool.map(lambda j: j[1](), jobs)): bad += not ok; print('%-18s %s  %s' % (name, 'right' if ok else 'WRONG', said), flush=True)
    sys.exit(bad > 0)


main()
