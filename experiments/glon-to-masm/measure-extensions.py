#!/usr/bin/env python3
"""measure-extensions.py BUILD WORK [ROUNDS] -- what the parts of the language that the compiler needed for itself gain, on frozen S1: BUILD is made by build.sh.
Each program is a loop that does the thing TIMES times, evaluated and compiled.  A time is the best of ROUNDS whole processes, less the best with the loop done
no time at all.  Cells: what is made on the heap for each time round, from the runtime's own count; code: cells of code for all functions of the program."""
import os, re, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); TIMES = 100000
PROGRAMS = [('constants: a string argument', "len: masm 1 [ LIT T_STRING SUB @ LIT 16 MUL ARITY 1 EXIT ]\nonce: func [ i ] [ len \"abcdefghijklmnop\" ]"),
            ('constants: a fixed block', 'once: func [ i ] [ block-at [ 10 20 30 40 ] 2 ]'),
            ('library masm words', 'row: b/make 8\nonce: func [ i ] [ b/find row 0 3 0 ]'),
            ('raise, and judge around it', None),
            ('nested early returns, as in the compiler', 'once: func [ i ] [ either < i 10 [ return 1 ] [ none ] either = i 20 [ return 2 ] [ none ] either > i 0 [ return + i 1 ] [ none ] 0 ]')]


def seconds(cmd):
    t = time.perf_counter(); p = subprocess.run(cmd, capture_output=True, text=True); t = time.perf_counter() - t; assert p.returncode == 0, p.stdout + p.stderr
    return t, [x for x in p.stdout.split() if x.lstrip('-').isdigit()]


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    glon, work = os.path.abspath(sys.argv[1]) + '/run/glon', os.path.abspath(sys.argv[2]); rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 5; os.makedirs(work, exist_ok=True)
    print('| | evaluated, s | compiled, s | times faster | heap cells a round, evaluated | compiled | code cells |\n|---|---|---|---|---|---|---|')
    for k, (name, source) in enumerate(PROGRAMS):
        w = lambda n, t: open('%s/%d-%s' % (work, k, n), 'w').write(t) and '%s/%d-%s' % (work, k, n)
        if source is None: source = "fails: func [ i ] [ either < i 0 [ i ] [ raise create-sin 'demo 'low i ] ]\nonce: func [ i ] [ fails i ]"
        judged = 'raise' in source; loop = 'n: 0 loop/range \'i 1 %d [ n: + n once i ]' if not judged else "n: 0 loop/range 'i 1 %d [ judge [ once i ] n: + n 1 ]"
        # a compiled loop, except around judge, which only the evaluator has
        s = w('src.glon', '[\n%s\n%s\nnone\n]\n' % (source, '' if judged else 'all: func [ m ] [ n: 0 loop/range \'i 1 m [ n: + n once i ] n ]'))
        libs = [H + '/base.glon'] if 'b/' in source else []; m = '%s/%d-masm.glon' % (work, k)
        p = subprocess.run([sys.executable, H + '/reference.py', s, m, *(x for l in libs for x in ('--with', l))], capture_output=True, text=True); assert p.returncode == 0, p.stdout + p.stderr
        look = w('look.glon', '[ lhp: masm 0 [ LIT 3 @ LIT 16 MUL ARITY 1 EXIT ] none ]'); out = []
        for more in [], [H + '/support.glon', H + '/link.glon', m]:
            best = {}
            for n in 0, TIMES:
                c = w('call%d.glon' % n, '[ %s print n ]' % (loop % n) if judged else '[ print all %d ]' % n); best[n] = min(seconds([glon, *libs, s, *more, c]) for _ in range(rounds))
            few = w('few.glon', '[ a: lhp %s b: lhp %s c: lhp print - - c b - b a ]' % tuple(loop % n if judged else 'all %d' % n for n in (100, 200)))
            out.append((best[TIMES][0] - best[0][0], best[TIMES][1], int(seconds([glon, *libs, s, look, *more, few])[1][-1]) / 100))
        assert out[0][1] == out[1][1], (name, out); code = re.search(r'(\d+) cells', p.stdout)[1]
        print('| %s | %.3f | %.3f | %.1f | %.1f | %.1f | %s |' % (name, out[0][0], out[1][0], out[0][0] / out[1][0], out[0][2], out[1][2], code), flush=True)


if __name__ == '__main__': main()
