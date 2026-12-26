#!/usr/bin/env python3
"""tasks.py GLON WORK N [SEED] -- the random programs of fuzz.py again, but their calls run in three cooperative tasks at a time (modules/task.glon),
which give way to each other between calls and while the arguments of a call are worked out.  Evaluated and compiled must do the same: every
answer, every SIN!, and the globals after each round.  GLON is as for fuzz.py.

A function that a compiled one takes from a block may yield too: compiled code was left for good by then.

Each round has three tasks of three calls.  If a program does not get to its end, each round is run again alone.  The last lines count rounds; those in
which no compiled function was entered are counted apart.

A task has little stack, and running out of it is a SIN! that says which of the two stacks it was.  Compiled code needs less of the return stack, so
it may be the other one, or later, or never.  What such a round leaves behind can then differ, and it is counted by which version ran out."""
import os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from fuzz import Gen, Leaver, GLOBALS, BLOCKS, run, judge, probe, keep_sum, RAN, NOT, H
TASK = os.path.abspath(os.environ.get('GLON_TASK') or H + '/../../modules/task.glon')
PUT = "[ keep!: masm 3 [ LIT SCRATCH_C ! LIT SCRATCH_B ! DUP LIT 16 MOD SUB LIT SCRATCH_A ! LIT SCRATCH_C @ LIT SCRATCH_A @ LIT 2 ADD LIT SCRATCH_B @ LIT 16 DIV ADD ! ARITY 0 EXIT ] ]\n"


def rounds(r, calls):
    out = []; now = []
    for c in calls:
        m = re.fullmatch(r'\[ judge \[ (.*) \] \]', c)
        if m:
            w = m[1].split(' ')
            for i in range(1, len(w)):                                   # some numbers come only after the others have run
                if re.fullmatch(r'-?\d+', w[i]) and r.random() < .25 and w[i - 1] not in ('nest', 'grid') and '[' not in w[:i]: w[i] = 'either 1 [ yield %s ] [ 0 ]' % w[i]
            now.append(' '.join(w))
        elif not re.match(r'\[ (w|:?\w+|app/state|:total|:box) (\]|:)', c) and ': ' in c: out.append(c)                   # a word gets a new meaning between rounds
        if len(now) == 9:
            tasks = ' '.join('spawn [ %s ]' % ' yield '.join('keep! answers %d judge [ %s ]' % (3 * t + i, now[3 * t + i]) for i in range(3)) for t in range(3)); now = []
            out.append('[ answers: [ %s] tasks/error: none %s run-tasks answers ]\n[ tasks/error ]\n[ count ]\n[ app/state ]\n[ mark ]\n[ :total ]\n[ cells ]\n[ grid ]\n[ odds ]\n[ :box ]' % ('5 ' * 9, tasks))
    return out


OUT = 'stack-exhausted'


def verdict(x, y):
    a, b = (any(OUT in l for l in v[1]) for v in (x, y))
    if y[0] != 'space' and (a or b) and 'stop' not in (x[0], y[0]) and x != y: return 'both out of stack' if a and b else 'only evaluated out of stack' if a else 'ONLY COMPILED OUT OF STACK'
    return judge(x, y)


def yielding(r, src):
    """Some of the functions that are put into blocks give way to the other tasks: compiled code that takes one from there is left, and the evaluator may yield"""
    src = src.replace('count: 0\nadd: func [ p q ] [ ', '%s\n%s\nadd: func [ p q ] [ yield ' % (BLOCKS, '\n'.join('%s: 0' % g for g in GLOBALS)))
    return re.sub(r'(?m)^(do-[\w-]+: func \[[^\]]*\] \[ )', lambda m: m[1] + ('yield ' if r.random() < .5 else ''), src)


def evaluated(src, name):
    """The same program, with one function that is not compiled"""
    return re.sub(r'(?m)^(%s: func \[[^\]]*\] \[ )' % name, r'\1judge [ none ] ', src)


def one(a):
    """There is little room for code beside the task module: a program that has too much of it leaves one of its functions, or two, to the evaluator"""
    for less in (), ('f0',), ('f1',), ('f2',), ('f0', 'f1'), ('f0', 'f2'), ('f1', 'f2'):
        x = with_less(*a, less)
        if x[1] != 'space': break
    return x


def with_less(glon, work, seed, less):
    r = random.Random(seed); src, calls = (Leaver if seed % 4 == 3 else Gen)(r).program(); src = yielding(r, src); d = '%s/%d' % (work, seed); os.makedirs(d, exist_ok=True)
    def w(n, t): open(d + '/' + n, 'w', newline='\n').write(t); return d + '/' + n
    t = rounds(r, calls)
    for n in less: src = evaluated(src, n)
    s = w('src.glon', src); c = [w('r%02d.glon' % i, x + '\n') for i, x in enumerate(t)]; keep = w('keep.glon', PUT)
    p = subprocess.run([sys.executable, H + '/reference.py', s, d + '/masm.glon', '--partial'], capture_output=True, text=True)
    if not os.path.exists(d + '/masm.glon'): return seed, 'refused', {'refused': len(c)}, ''
    before = [H + '/support.glon', H + '/link.glon', d + '/masm.glon', w('probe.glon', probe(open(d + '/masm.glon').read()))]; look = w('look.glon', '[ probe ]\n')

    def both(cs):
        x, y = run(glon, [TASK, keep, s, *cs], 10), run(glon, [TASK, keep, s, *before, *(f for q in cs for f in (q, look))], 10)
        ran = [l == RAN for l in y[1] if l in (RAN, NOT)]; y = (y[0], [l for l in y[1] if l not in (RAN, NOT)], *y[2:])
        return (x[0], x[1][3:], *x[2:]), (y[0], y[1][5:], *y[2:]), ran
    def kind(v, ran): return v if v != 'same' else 'same, compiled' if ran else 'same, evaluated both times'
    x, y, ran = both(c); keep_sum('t%d' % seed, x, y); how = verdict(x, y); count = {}; why = ''; real = [i for i, q in enumerate(t) if ' spawn [' in q]
    if how == 'same' and len(ran) == len(c):
        for i in real: v = kind(how, ran[i]); count[v] = count.get(v, 0) + 1
    else:
        if how == 'DIFFERENT': k = next((i for i, (u, v) in enumerate(zip(x[1], y[1])) if u != v), -1); why = 'line %d: evaluated %s %s, compiled %s %s' % (k, (x[0], *x[2:]), x[1][k:k + 1], (y[0], *y[2:]), y[1][k:k + 1])
        for i in real:
            x, y, ran = both([c[i]]); v = kind(verdict(x, y), ran[:1] == [True]); count[v] = count.get(v, 0) + 1
            if v == 'DIFFERENT': how = v; why = why or 'round %d: %s %s' % (i, x[1][-11:], y[1][-11:])
    if how != 'DIFFERENT': shutil.rmtree(d)
    return seed, how, count, why


def main():
    if len(sys.argv) not in (4, 5): sys.exit(__doc__)
    if not os.path.exists(TASK): sys.exit('there is no ' + TASK)
    glon, work, n = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]); seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1; count, programs = {}, {}; shown = 0
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for s, how, c, why in pool.map(one, [(glon, work, seed + i) for i in range(n)]):
            programs[how] = programs.get(how, 0) + 1
            for k in c: count[k] = count.get(k, 0) + c[k]
            if how == 'DIFFERENT' and shown < 5: shown += 1; print(s, why, flush=True)
    for name, c in ('rounds', count), ('programs', programs): print(name + ': ' + '; '.join('%s %d' % x for x in sorted(c.items(), key=lambda x: -x[1])))
    if not count.get('same, compiled'): sys.exit('nothing was compared: no compiled function was called in a task')        # two programs that both do nothing are the same too
    sys.exit('DIFFERENT' in programs)


if __name__ == '__main__': main()
