#!/usr/bin/env python3
"""compare.py GLON WORK N [SEED] [FILE.glon ...] -- compile.glon and reference.py must do the same with a source: the same file, or
the same reasons not to make one.  The sources are the files named, those in programs/ and refused/, and N random ones: half as
fuzz.py makes them, half of those then damaged (a word or bracket lost, doubled or changed), so that refusals are compared too.
The last line counts all of them.  GLON runs the compiler in Glon: OUT/glon of build.sh.  Every source is compiled with --partial and without."""
import glob, os, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from fuzz import Gen, Leaver
H = os.path.dirname(os.path.abspath(__file__))
ODD = ['[', ']', '"', '"text"', "'red", ':a', ':f1', 'f0', 'f2', 'func', 'return', 'none', 'judge', 'do', 'set', "'x", "set 'count", 'fuel:', 'count:', 'print', 'either', '=', '-', '576460752303423488',
       '-576460752303423488', '00012', '-0', 'vocabulary', 'local/x', 'global/y', 'a/b', 'no-such', ':', "'", '+:', 'loop/range', "loop/range 'i", 'loop/while', 'x' * 61, ';; comment\n', 'f1:', 'raw', '[ ]', ':x:']


def damaged(r, text):
    w = text.replace('\n', ' \n ').split(' ')
    for _ in range(r.randrange(1, 3)):
        i = r.randrange(len(w)); x = r.random()
        if x < .25: del w[i]
        elif x < .4: w.insert(i, w[i])
        elif x < .7: w[i] = r.choice(ODD)
        else: w.insert(i, r.choice(ODD))
    return ' '.join(w)


def one(a):
    glon, work, name, text = a; out = []; d = '%s/%s' % (work, name); os.makedirs(d, exist_ok=True); s = d + '/in.glon'
    if text is not None: open(s, 'w').write(text)
    else: open(s, 'wb').write(open(name if os.path.isabs(name) else H + '/' + name, 'rb').read())
    for partial in [], ['--partial']:
        for who in [H + '/glon-to-masm'], [sys.executable, H + '/reference.py']:
            o = d + '/out%d' % len(out); p = subprocess.run([*who, s, o, *partial], capture_output=True, text=True, env={**os.environ, 'GLON': glon})
            said = (p.stdout + p.stderr).replace(s + ': ', ''); out.append((p.returncode, said, open(o, 'rb').read() if os.path.exists(o) else None))
    if out[0] == out[1] and out[2] == out[3]: subprocess.run(['rm', '-r', d]); return name, 'compiled' if out[0][2] else 'part' if out[2][2] else 'refused', out[0][1].count('not compiled') or not out[0][2]
    # the compiler in Glon has less room than Python: it then stops with an error, and must write nothing
    for why, sign in ('too large for Glon', 'source-too-large'), ('too deep for Glon', 'halted'):
        if all(x[0] == 3 and sign in x[1] and x[2] is None for x in out[::2]): return name, why, ''
    k = 0 if out[0] != out[1] else 2; return name, 'DIFFERENT', '%s\n  Glon:   %s %.300s\n  Python: %s %.300s' % (d, out[k][0], out[k][1], out[k + 1][0], out[k + 1][1])


def main():
    if len(sys.argv) < 4: sys.exit(__doc__)
    glon, work, n = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]); seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    jobs = [(glon, work, os.path.relpath(f, H) if f.startswith(H) else f, None) for f in sorted(glob.glob(H + '/programs/*.glon') + glob.glob(H + '/refused/*.glon')) + [os.path.abspath(x) for x in sys.argv[5:]]]
    for i in range(seed, seed + n): r = random.Random(i); g = (Leaver if i % 4 == 2 else Gen)(r); t = g.short_names(*g.program())[0]; jobs.append((glon, work, str(i), damaged(r, t) if i % 2 else t))
    count = {}
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for name, how, more in pool.map(one, jobs):
            count[how] = count.get(how, 0) + 1
            if how == 'DIFFERENT' and count[how] <= 5: print(name, how, more)
    print(', '.join('%s %d' % x for x in sorted(count.items()))); sys.exit('DIFFERENT' in count)


if __name__ == '__main__': main()
