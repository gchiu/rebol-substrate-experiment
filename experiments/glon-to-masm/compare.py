#!/usr/bin/env python3
"""compare.py GLON WORK N [SEED] [FILE.glon ...] [--stops K] -- compile.glon and reference.py must do the same with a source: the same file, or
the same reasons not to make one.  The sources are the files named, those in programs/, refused/ and cases/, and N random ones: half as
fuzz.py makes them, half of those then damaged (a word or bracket lost, doubled or changed), so that refusals are compared too.
The last lines count all of them.  GLON runs the compiler in Glon: OUT/glon of build.sh.  Every source is compiled with --partial and without, and
the random ones also --sealed-for a text that names some of their functions.  And base.glon must have its words as they are in cells.glon.

Two results that are the same are not enough: each must be right by itself (a whole file, or a reason why there is none), all of programs/ must compile, and
every source must have been compared.  STOPS: the compiler in Glon has less room than Python, and stops when a source is too large or too deep.  Such a source
is not compared, so it is a failure, unless exactly K of them are expected.  check-compare.py tries all this."""
import glob, hashlib, os, random, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from fuzz import Gen, Leaver, libraries, with_library
H = os.path.dirname(os.path.abspath(__file__)); CONTENT = re.compile(rb'(?m)^;; content ([0-9a-f]{64})\n')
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


def result(p, o):
    """What one compiler did: its exit, what it said, its file; and what is wrong with that by itself, before anything is compared.  A file is right only if it
    is whole: it ends as the writer ends it, its own hash fits, and it has as many functions as were said to be compiled.  Without a file there must be a reason"""
    said, text = p.stdout + p.stderr, open(o, 'rb').read() if os.path.exists(o) else None; wrong = ''; n = re.search(r'^(\d+) of \d+ functions compiled', said, re.M)
    if text is not None:
        mark = CONTENT.search(text)
        if p.returncode: wrong = 'a file, but exit %d' % p.returncode
        elif not text: wrong = 'an empty file'
        elif not text.endswith(b'\nnone\n]\n'): wrong = 'a file without its end'
        elif not mark or hashlib.sha256(CONTENT.sub(b'', text)).hexdigest().encode() != mark[1]: wrong = 'a file that its own hash does not fit'
        elif not n or not int(n[1]) or len(re.findall(rb'(?m)^(?:\S+\.entry: g2m/entry|g2m/sealed-entry) ', text)) != int(n[1]): wrong = 'not as many functions in the file as it says'
    elif p.returncode == 0: wrong = 'exit 0, but no file'
    elif p.returncode != 1 or not said.strip() or re.search(r'Traceback|\bhalted\b|^glon: |No such file', said, re.M): wrong = 'exit %d and no file, but no reason' % p.returncode
    return p.returncode, said, text, wrong


def one(a):
    """A source, compiled whole and with --partial by both: what came of it, and how many files each of them made"""
    glon, work, name, text = a; out = []; d = '%s/%s' % (work, name); shutil.rmtree(d, True); os.makedirs(d); s = d + '/in.glon'      # nothing left from an earlier run is looked at
    libs = [] if text else libraries(name if os.path.isabs(name) else H + '/' + name)
    if isinstance(text, tuple): libs = [d + '/lib.glon']; open(libs[0], 'w').write(text[0]); text = text[1]
    with_ = [x for l in libs for x in ('--with', l)]
    if text is not None: open(s, 'w').write(text)
    else: open(s, 'wb').write(open(name if os.path.isabs(name) else H + '/' + name, 'rb').read())
    ways = [], ['--partial']
    if text is not None:
        names = re.findall(r'(?m)^([^\s:";]+): func ', text); r = random.Random(name); open(d + '/users.glon', 'w').write('[ %s none ]\n' % ' '.join(r.sample(names, len(names) // 2)))
        ways += ['--partial', '--sealed-for', d + '/users.glon'],
    for partial in ways:
        for who in [H + '/glon-to-masm'], [sys.executable, H + '/reference.py']:
            o = d + '/out%d' % len(out); p = subprocess.run([*who, s, o, *partial, *with_], capture_output=True, text=True, env={**os.environ, 'GLON': glon})
            p.stdout = p.stdout.replace(s + ': ', ''); p.stderr = p.stderr.replace(s + ': ', ''); out.append(result(p, o))
    files = [sum(x[2] is not None for x in out[i::2]) for i in (0, 1)]
    # the compiler in Glon has less room than Python: it then stops with an error, and must write nothing.  That is no comparison: see STOPS
    for why, sign in ('too large for Glon', 'source-too-large'), ('too deep for Glon', 'source-too-deep'):
        if all(x[0] == 3 and sign in x[1] and x[2] is None for x in out[::2]) and not any(x[3] for x in out[1::2]): return name, why, 'nothing was compared', files
    for k, x in enumerate(out):
        if x[3]: return name, 'BROKEN', '%s\n  %s%s: %s; %.300s' % (d, 'Python' if k % 2 else 'Glon', ('', ' --partial', ' --sealed-for')[k // 2], x[3], x[1]), files
    if out[::2] == out[1::2]: shutil.rmtree(d); return name, 'compiled' if out[0][2] else 'part' if out[2][2] else 'refused', '', files
    k = next(k for k in range(0, len(out), 2) if out[k] != out[k + 1]); return name, 'DIFFERENT', '%s\n  Glon:   %s %.300s\n  Python: %s %.300s' % (d, out[k][0], out[k][1], out[k + 1][0], out[k + 1][1]), files


def base_is_right():
    """Is every word of base.glon in cells.glon, the same but for comments and space?"""
    words = lambda f: dict(re.findall(r'(?m)^([^\s:;"]+): ((?:masm|raw|func)\b.*?)(?=^[^\s:;"]+: |^none|\Z)', re.sub(r'("[^"\n]*")|;[^\n]*', lambda m: m[1] or '', open(f).read()), re.S))
    a, b = words(H + '/base.glon'), words(os.environ.get('CELLS') or H + '/../s1-aot-glon/cells.glon'); return len(a) >= 18 and all(k in b and a[k].split() == b[k].split() for k in a)


def main():
    a = sys.argv[1:]; stops = 0
    if '--stops' in a: i = a.index('--stops'); stops = int(a[i + 1]); del a[i:i + 2]
    if len(a) < 3: sys.exit(__doc__)
    glon, work, n = os.path.abspath(a[0]), os.path.abspath(a[1]), int(a[2]); seed = int(a[3]) if len(a) > 3 else 1
    own = {d: sorted(glob.glob('%s/%s/*.glon' % (H, d))) for d in ('programs', 'refused', 'cases')}
    for d in own: own[d] = [f for f in own[d] if not f.endswith('library.glon')]
    jobs = [(glon, work, os.path.relpath(f, H) if f.startswith(H) else f, None) for f in own['programs'] + own['refused'] + own['cases'] + [os.path.abspath(x) for x in a[4:]]]
    for i in range(seed, seed + n):
        r = random.Random(i); g = (Leaver if i % 4 == 2 else Gen)(r); t = g.short_names(*g.program()); spoil = lambda t: damaged(r, t) if i % 2 else t
        if i % 5: jobs.append((glon, work, str(i), spoil(t[0])))
        else: lib, t, _ = with_library(r, *t); jobs.append((glon, work, str(i), (lib, spoil(t)) if i % 4 == 1 else (spoil(lib), t)))
    count, bad, made, done = {}, [], [0, 0], 0
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for name, how, more, files in pool.map(one, jobs):
            count[how] = count.get(how, 0) + 1; made = [x + y for x, y in zip(made, files)]; done += how in ('compiled', 'part', 'refused')
            if how not in ('compiled', 'part', 'refused') and count[how] <= 5: print(name, how, more)
            # what is known beforehand of the sources here: all of programs/ compiles, nothing in refused/ does without --partial
            if name.startswith('programs/') and how != 'compiled' or name.startswith('refused/') and how == 'compiled': bad.append('%s: %s' % (name, how))
    stopped = sum(count.get(k, 0) for k in ('too large for Glon', 'too deep for Glon')); wrong = count.get('DIFFERENT', 0) + count.get('BROKEN', 0)
    if len(own['programs']) < 5 or len(own['refused']) < 4: bad.append('programs/ or refused/ is not complete')
    if not base_is_right(): bad.append('base.glon and ../s1-aot-glon/cells.glon differ')
    if stopped != stops: bad.append('%d sources were not compared, since the compiler in Glon stopped; expected %d (--stops)' % (stopped, stops))
    if done + stopped + wrong != len(jobs): bad.append('sources are missing')
    if made[0] != made[1] and not stopped and not wrong: bad.append('not as many files from one as from the other')
    for b in bad: print('WRONG: ' + b)
    print(', '.join('%s %d' % x for x in sorted(count.items()))); print('%d of %d sources compared; files made: Glon %d, Python %d' % (done, len(jobs), *made)); sys.exit(bool(wrong or bad))


if __name__ == '__main__': main()
