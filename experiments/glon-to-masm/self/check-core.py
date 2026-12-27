#!/usr/bin/env python3
"""check-core.py BOOT -- is nothing of the compiler's core left to the evaluator?  BOOT is what bootstrap.sh made; $GLON as there.
1. The functions of driver.glon, which the evaluator runs, are those of `interpreted`, no more and no fewer.
2. In a Glon that has loaded the compiled compiler, each function of the core IS its stub or g2m/sealed: the five cells of it are the same.  So the body that
   the file read.glon or another gave it is gone, and whoever calls it, driver.glon or the evaluator, comes to compiled code or to an error.
3. Each of these must be noticed: a function of the core that is not sealed; one more in driver.glon; a call of a function that only the core calls; a value
   that compiled code is not for; another meaning of + ."""
import os, re, subprocess, sys, tempfile
S = os.path.dirname(os.path.abspath(__file__)); H = os.path.dirname(S)
PARTS = 'base read function constant leave expression settle write rest compile'.split()


def text(p): return open(p, encoding='latin-1').read()
def functions(t): return re.findall(r'(?m)^\s*([a-z0-9]+/[^\s";:]+|[a-z]+): func \[', re.sub(r';;.*', '', t))
def driver_is_as_listed(t): return sorted(functions(t)) == sorted(text(S + '/interpreted').split())


def load(d, more, before=()):
    """what a Glon says that has loaded the compiled compiler in d, and then `more`"""
    with tempfile.TemporaryDirectory() as w:
        fs = [w + '/%d.glon' % i for i in range(len(before) + len(more))]
        for f, t in zip(fs, [*before, *more]): open(f, 'w', encoding='latin-1').write(t)
        n = len(before); at = [H + '/support.glon', H + '/link.glon', H + '/modules/arena-heap.glon', d + '/arena.glon', H + '/modules/modules.glon', d + '/words.module', *(d + '/%s.glon' % p for p in PARTS)]
        p = subprocess.run([os.environ['GLON'], '--io-root', w, *at, *fs[:n], d + '/core.module', *fs[n:]], capture_output=True, encoding='latin-1', timeout=100)
    return p.returncode, p.stdout + p.stderr


def bodies(d, masm):
    """how many functions of the core are their stub, are g2m/sealed, and the number of others, whose places are said"""
    names = functions(text(os.path.dirname(d) + '/core.glon')); stubs = {f: s for f, s in re.findall(r'(?m)^g2m/seal \S+ :(\S+) :(\S+)$', masm)}
    ask = """[ same?: func [ x y ] [ i: 0 ok: 1 loop/while [ < i 5 ] [ either g2m/same-cell? + g2m/at :x i + g2m/at :y i [ none ] [ ok: 0 ] i: + i 1 ] ok ]
seen: func [ x stub name ] [ either same? :x :g2m/sealed [ print 900001 ] [ either same? :x :stub [ print 900002 ] [ print 900003 print name ] ] ]
%s none ]""" % '\n'.join('seen :%s :%s %d' % (n, stubs[n] if stubs.get(n, 'g2m/sealed') != 'g2m/sealed' else 'g2m/sealed', i) for i, n in enumerate(names))
    parts = [ask]
    if len(names) > 60:                                          # a block has 511 forms at most
        head, lines = ask.split('\n')[:2], ask.split('\n')[2:-1] + [ask.split('\n')[-1].replace(' none ]', '')]
        parts = ['\n'.join(head) + ' none ]'] + ['[ %s none ]' % '\n'.join(lines[i:i + 60]) for i in range(0, len(lines), 60)]
    code, said = load(d, parts); return code, said.count('900002'), said.count('900001'), said.count('900003'), len(names), said


def main():
    if len(sys.argv) != 2 or 'GLON' not in os.environ: sys.exit(__doc__)
    boot = os.path.abspath(sys.argv[1]); d = boot + '/compiler-2'; masm = text(boot + '/stage-2.glon'); bad = []

    def expect(what, ok, said=''):
        print('%s %s' % ('ok ' if ok else 'BAD', what), flush=True)
        if not ok: bad.append(what); print(str(said)[-600:])
    driver = text(H + '/driver.glon'); expect('the evaluator runs the %d functions in `interpreted`' % len(functions(driver)), driver_is_as_listed(driver))
    code, stub, sealed, other, n, said = bodies(d, masm)
    expect('of %d functions of the core %d are compiled code that driver.glon may call, %d are closed to it, %d are as they were' % (n, stub, sealed, other), code == 0 and other == 0 and stub + sealed == n and stub > 0, said)

    # faults that must be noticed
    expect('noticed: one more function in driver.glon', not driver_is_as_listed(driver + '\nc/more: func [] [ none ]\n'))
    line = re.search(r'(?m)^g2m/seal \S+ :(\S+) :g2m/sealed\n', masm); less = masm.replace(line[0], '', 1); p = tempfile.mkdtemp(); open(p + '/core.glon', 'w', encoding='latin-1').write(text(boot + '/core.glon')); open(p + '/masm.glon', 'w', encoding='latin-1').write(less)
    q = subprocess.run([S + '/make-compiled', p + '/masm.glon', p + '/compiler'], capture_output=True, text=True); assert q.returncode == 0, q.stderr
    r = bodies(p + '/compiler', less); expect('noticed: %s is not sealed' % line[1], r[0] == 0 and r[3] == 1, r[-1])
    inner = [f for f, s in re.findall(r'(?m)^g2m/seal \S+ :(\S+) :(\S+)$', masm) if s == 'g2m/sealed'][0]
    code, said = load(d, ['[ %s 1 1 none ]' % inner]); expect('noticed: driver.glon calls %s, which only the core calls' % inner, code != 0 and 'g2m sealed 0' in said, said)
    code, said = load(d, ["[ m/looked none none none ]"]); expect('noticed: m/looked gets no number', code != 0 and 'g2m sealed 0' in said, said)
    code, said = load(d, ['[ none ]'], ['[ was: :+ +: func [ a b ] [ was a b ] none ]']); expect('noticed: + has another meaning', code != 0 and 'g2m redefined +' in said, said)
    print('all right' if not bad else '%d WRONG' % len(bad)); sys.exit(bool(bad))


main()
