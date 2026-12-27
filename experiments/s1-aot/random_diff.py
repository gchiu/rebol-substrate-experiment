#!/usr/bin/env python3
"""random_diff.py SEED COUNT [BATCH [FLAGS...]] -- random programs, translated, against frozen S1.
Each program runs three times (diff_driver.c).
Programs are translated BATCH at a time (default 8), half of them made to change their
own code.  FLAGS go to the C compiler ($CC, such as "cc -m32" for cells of 32 bits), -O1 if
none are given.  The translator is translate.py, or the one in $S1_AOT_TRANSLATE: with GLON set, "sh ../s1-aot-glon/translate-glon"."""
import concurrent.futures as cf, os, shlex, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
seed, count = int(sys.argv[1]), int(sys.argv[2]); batch = int(sys.argv[3]) if len(sys.argv) > 3 else 8
flags = sys.argv[4:] or ['-O1']; cc = [*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu17', '-w', '-I' + R]
T = tempfile.mkdtemp(prefix='s1aot-')


def sh(*a, ok=(0,), **k):
    p = subprocess.run(a, capture_output=True, text=True, **k)
    if p.returncode not in ok: sys.exit('%s: %d\n%s' % (' '.join(a)[:300], p.returncode, (p.stdout + p.stderr)[-2000:]))
    return p.stdout


sh(*cc, '-O2', '-c', H + '/diff_driver.c', '-o', T + '/d.o')
open(T + '/none.h', 'w').close()
sh(*cc, '-O1', T + '/d.o', H + '/../s1-fast/s1_fast.c', '-o', T + '/make')


def one(i):
    b = '%s/%d' % (T, i)
    with open(b + '.p', 'w') as f: f.write(sh(T + '/make', 'make', str(seed * 1000003 + i), str(batch), str(i & 1)))
    sh(*(shlex.split(os.environ.get('S1_AOT_TRANSLATE', '')) or [sys.executable, H + '/translate.py']), b + '.h', '--programs', b + '.p')
    sh(*cc, *flags, '-DS1_AOT_COUNT', '-DS1_AOT_BLOCKS="%s.h"' % b, H + '/s1_aot.c', '-fdata-sections', '-c', '-o', b + '.o')
    # M by itself, with nothing mapped on either side: an access outside M cannot go unnoticed
    sh('objcopy', '--rename-section', '.bss.M=.s1m', b + '.o')
    sh(*cc, *flags, '-no-pie', '-Wl,--section-start=.s1m=0x40000000', b + '.o', T + '/d.o', '-o', b + '.x')
    out = sh(b + '.x', b + '.p', ok=(0, 1)).splitlines()
    if len(out) == 1:
        for e in '.p', '.h', '.o', '.x': os.remove(b + e)
    return i, out


tot = [0] * 6; shown = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for i, out in ex.map(one, range(-(-count // batch))):
        tot = [a + int(x) for a, x in zip(tot, out[-1].split()[1:])]
        for l in out[:-1]:
            shown += 1
            if shown <= 8: print('batch %d (%s/%d): %s' % (i, T, i, l))
print('%d runs compared (%d more do not end); %d programs died of a signal, %d of them outside M with only IP one apart; %d blocks of native code ran; %d DIFFERENT' % tuple(tot))
all_ = 3 * batch * -(-count // batch)
if tot[0] + tot[1] != all_ or not tot[0] or not tot[4]: sys.exit('of %d runs %d are missing, or no native code ran: %s is kept' % (all_, all_ - tot[0] - tot[1], T))
if not tot[5]: shutil.rmtree(T)
sys.exit(tot[5] != 0)
