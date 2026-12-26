#!/usr/bin/env python3
"""check-compose.py LEAN N [SEED [GLON WORK]] -- N random programs of the part of Glon that Compose.lean has: the code of the compiler that is proved right there must be
what reference.py writes, before what does nothing is left out.  LEAN is the command that runs Lean, with its path set: prove.sh gives it.
A program must also pass `check`: then the theorem `place` says that there is a place for its code, and `compiler_correct` that it does what it should.

With GLON, the program that runs Glon, the evaluator's rules in Compose.lean are compared with the evaluator too: 12 calls of each program.
Not compared are calls to which the rules give no result: that never end, use a variable before it has a value, or take something else for an integer.
A call that recurses too deep for the machine's stack stops it, and is counted as `out of stack`: the rules know no such limit."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H))
import reference as r
NUMBERS = [0, 1, 2, 3, -1, 7, 10, 16, -5, 576460752303423487, -576460752303423488, 2 ** 40]


class Gen:
    """A program in two forms: as text, and as a tree in the order of `E`, with the names of variables"""
    def __init__(self, seed): self.r = random.Random(seed)

    def program(self):
        r = self.r; n = r.randrange(1, 5); self.arity = [r.randrange(4) for _ in range(n)]; out = []
        for h in range(n): self.names = list('abc'[:self.arity[h]]); out.append((self.names[:], self.block(4, set(self.names))))
        return out

    def expr(self, d, sure):
        """What it says, what it is; `sure` has the variables that have a value, and gets those it gives one"""
        r = self.r; x = r.random()
        if d <= 0 or x < .16:
            if sure and r.random() < .65: v = r.choice(sorted(sure)); return v, ['var', v]
            k = str(r.choice(NUMBERS)); return k, ['num', k]
        if x < .5: o = r.choice('+ - * / < > <= >= ='.split()); a, b = self.expr(d - 1, sure), self.expr(d - 1, sure); return '%s %s %s' % (o, a[0], b[0]), [o] + a[1] + b[1]
        if x < .64: v = r.choice('abcxyzw'); e = self.expr(d - 1, sure); sure.add(v); return '%s: %s' % (v, e[0]), ['set', v] + e[1]
        if x < .78:
            c = self.expr(d - 1, sure); s = set(sure); a = self.block(d - 1, sure); b = self.block(d - 1, s); sure &= s
            return 'either %s [ %s ] [ %s ]' % (c[0], a[0], b[0]), ['either'] + c[1] + a[1] + b[1]
        if x < .94: g = r.randrange(len(self.arity)); a = [self.expr(d - 1, sure) for _ in range(self.arity[g])]; return ' '.join(['f%d' % g] + [e[0] for e in a]), ['call', str(g)] + [w for e in a for w in ['arg'] + e[1]] + ['nil']
        e = self.expr(d - 1, sure); return 'return ' + e[0], ['return'] + e[1]

    def block(self, d, sure):
        text, tree = [], []
        for _ in range(self.r.choice([0, 0, 1, 1, 2])):
            if self.r.random() < .3 and d > 0:
                c = self.expr(d - 1, sure); b = self.block(d - 1, set(sure)); text.append('loop/while [ %s ] [ %s ]' % (c[0], b[0])); tree += ['seq', 'loop'] + c[1] + b[1]
            else: e = self.expr(d - 1, sure); text.append(e[0]); tree += ['seq'] + e[1]
        e = self.expr(d - 1, sure); return ' '.join(text + [e[0]]), tree + e[1]


def numbered(code):
    names = {}; out = []; w = code.split()
    for i, t in enumerate(w):
        l = t[:-1] if t[-1] == ':' else t if i and w[i - 1] in ('ZBRANCH', 'BRANCH') and t not in ('over', 'deep') else ''
        out.append(names.setdefault(l, '<%d>' % len(names)) + t[len(l):] if l else t)
    return ' '.join(out)


def written(u, f):
    h = lambda n: str(int(n[1:])); code = ' '.join(f.out); code = re.sub(r'\{v:(f\d+):(\w+)\}', lambda m: '{v:f%s:%s}' % (h(m[1]), m[2]), code)
    return numbered(re.sub(r'JSR F(\d+)', lambda m: 'JSR F%d' % (int(m[1]) - 1), re.sub(r'(ZBRANCH|BRANCH|JSR) \{([\w-]+)\}', r'\1 \2', code)))


def rules(lean, glon, work, programs, seed):
    """The same calls by the rules and by the evaluator; programs: the text and the tree of each"""
    q = random.Random(seed); calls = [[(h, [q.choice(NUMBERS) for _ in range(n)]) for h, n in ((h, arity[h]) for h in (q.randrange(len(arity)) for _ in range(12)))] for _, _, arity in programs]
    asked = [' '.join([tree, str(len(c))] + ['%d %d%s' % (h, len(a), ''.join(' %d' % x for x in a)) for h, a in c]) for (_, tree, _), c in zip(programs, calls)]; said = ask(lean, asked)
    os.makedirs(work, exist_ok=True); count = {}; bad = 0; error = {'64': 'math overflow', '96': 'math divide-by-zero'}

    def one(i):
        s = said[i].split(' | '); real = [(c, x) for c, x in zip(calls[i], s) if x != '?']; f = '%s/%d.glon' % (work, i)
        files = [f] + ['%s/%d-%d.glon' % (work, i, k) for k in range(len(real))]                    # of each file the last value is shown
        for name, t in zip(files, [programs[i][0]] + ['[ judge [ f%d%s ] ]' % (h, ''.join(' %d' % x for x in a)) for (h, a), _ in real]): open(name, 'w').write(t + '\n')
        run = lambda fs: subprocess.run([glon, *fs], capture_output=True, text=True); out = run(files); got = out.stdout.splitlines()[1:]
        if '[dump]' in out.stderr:                                                    # one call ran out of stack, which stops the machine: each alone, then
            each = [run([f, x]) for x in files[1:]]; got = ['out of stack' if '[dump]' in p.stderr and 'fail-stop' in p.stderr else (p.stdout.splitlines() + [''])[1] for p in each]
        [os.remove(x) for x in files]
        want = ['#[SIN! %s %s]' % (error[x.split()[1]], x.split()[2]) if x[0] == 'e' else x for _, x in real]; return s.count('?'), real, [y if y == 'out of stack' else x for x, y in zip(want, got)] if len(got) == len(want) else want, got
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for i, (none, real, want, got) in enumerate(pool.map(one, range(len(programs)))):
            count['no result by the rules'] = count.get('no result by the rules', 0) + none
            for (c, x), y in zip(real, got): k = y if y == 'out of stack' else ' '.join(x.split()[:2]) if x[0] == 'e' else 'value'; count[k] = count.get(k, 0) + 1
            if want != got:
                bad += 1
                if bad <= 3: print('%s\n%s\n  the rules      %s\n  the evaluator  %s' % (programs[i][0], [c for c, _ in real], want, got))
    print('the rules against the evaluator: %d programs, %d differ; calls: %s' % (len(programs), bad, ', '.join('%s %d' % x for x in sorted(count.items())))); return bad


def ask(lean, lines):
    out = subprocess.run(lean.split() + ['--run', H + '/ShowCompose.lean'], input='\n'.join(lines) + '\n', capture_output=True, text=True); got = out.stdout.splitlines()
    assert len(got) == len(lines), out.stderr[-2000:] + out.stdout[-500:]
    return got


def main():
    lean, n = sys.argv[1], int(sys.argv[2]); seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1; asked, want, programs = [], [], []; no = {}; shapes = {}
    for i in range(seed, seed + n):
        p = Gen(i).program(); text = '[ %s ]' % ' '.join('f%d: func [ %s ] [ %s ]' % (h, ' '.join(a), b[0]) for h, (a, b) in enumerate(p)); u = r.Unit(text, True)
        if u.why: k = re.sub(r'\bf\d', 'f', sorted(u.why.values())[0]); no[k] = no.get(k, 0) + 1; continue
        reach = lambda h: sorted(int(g[1:]) for g in u.reach(u.calls.get('f%d' % h, ()))); line = [str(len(p))]
        for h in range(len(p)): x = reach(h); line += [str(len(x))] + list(map(str, x))
        for h, (a, (_, tree)) in enumerate(p):
            v = u.fns['f%d' % h].vars; index = lambda w: str(v.index(w) if w in v else v.index('local/' + w)); line.append(str(len(a)))
            for j, w in enumerate(tree): line.append(index(w) if j and tree[j - 1] in ('var', 'set') else w); shapes[w] = shapes.get(w, 0) + (not re.match(r'-?\d|[a-z]$', w))
        asked.append(' '.join(line)); programs.append((text, asked[-1], [len(a) for a, _ in p])); want.append((text, [written(u, u.fns['f%d' % h]) for h in range(len(p))]))
    lines = ask(lean, asked); bad = 0
    for l, (text, code) in zip(lines, want):
        good, *made = l.split(' | '); made = [numbered(c) for c in made]
        if good != 'good' or made != code:
            bad += 1
            if bad <= 3: k = next((k for k in range(len(code)) if k >= len(made) or made[k] != code[k]), 0); print('%s\n%s\n  proved  %s\n  written %s' % (text, good, made[k] if k < len(made) else '', code[k]))
    print('%d random programs, %d functions: %d differ; %s' % (len(want), sum(len(c) for _, c in want), bad, ', '.join('%s %d' % x for x in sorted(shapes.items(), key=lambda x: -x[1]) if x[1])))
    if no: print('not compiled, so not compared: ' + ', '.join('%s: %d' % x for x in no.items()))
    if len(sys.argv) > 5: bad += rules(lean, os.path.abspath(sys.argv[4]), os.path.abspath(sys.argv[5]), programs, seed)
    sys.exit(bad > 0 or len(want) < n / 2)


main()
