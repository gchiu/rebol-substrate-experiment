#!/usr/bin/env python3
"""density.py BUILD WORK [ROUNDS] -- one line for each program: size, speed on frozen S1 and native, time to load, memory, depth.
For comparing the compiler before and after a change; measure.py has the comparison with the evaluator."""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import measure as m
DEEP = '[\ndeep: func [n] [ either = n 0 [ 0 ] [ + 1 deep - n 1 ] ]\n]\n'


def main():
    build, work = map(os.path.abspath, sys.argv[1:3]); rounds = int(sys.argv[3]) if sys.argv[3:] else 3; os.makedirs(work, exist_ok=True); P = build + '/profile'; H = m.H
    frozen = '-DS1_FROZEN_SOURCE="%s/s1_profile.c"' % P; dump = [frozen, m.A + '/code_dump.c']; lib = work + '/glon-lib'
    if not os.path.exists(lib): os.symlink(build + '/run/glon-lib', lib)
    for name, more in ('frozen', [P + '/s1_profile.c']), ('dump', dump):
        if not os.path.exists(work + '/' + name): m.cc(work + '/' + name, P, *m.RUNTIME, *more)
    if not os.path.exists(work + '/evaluator.txt'):
        m.cc(work + '/evaluator', P, m.A + '/evaluator.c', *m.RUNTIME[1:], *dump); subprocess.run([work + '/evaluator'], env=dict(os.environ, S1_DUMP=work + '/evaluator.txt'), check=True)
    w = lambda n, t: (open(work + '/' + n, 'w').write(t), work + '/' + n)[1]; cells = {}

    def made(source, name):
        masm = '%s/%s.masm.glon' % (work, name); r = subprocess.run([sys.executable, H + '/reference.py', source, masm, '--partial'], capture_output=True, text=True, check=True); cells[name] = int(re.search(r'(\d+) cells', r.stdout)[1])
        return [source, H + '/support.glon', H + '/link.glon', masm]
    size = lambda *files: (subprocess.run([work + '/dump', *files], env=dict(os.environ, S1_DUMP=work + '/i.txt'), check=True, stdout=subprocess.DEVNULL), int(open(work + '/i.txt').readline()))[1]
    none = w('none.glon', '[ 0 ]\n'); print('support.glon and link.glon: %d cells' % (size(H + '/support.glon', H + '/link.glon', none) - size(none)))
    print('| | cells | frozen S1, ms | native, ms | to load, ms | memory, MB |\n|---|---|---|---|---|---|')
    def prepare(p):
        name, call, times = p; files = made(m.PLACE.get(name, '%s/programs/%s.glon' % (H, name)), name); native = '%s/%s.native' % (work, name)
        subprocess.run([work + '/dump', *files, none], env=dict(os.environ, S1_DUMP='%s/%s.txt' % (work, name)), check=True, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, m.A + '/translate.py', native + '.h', '--evaluator', work + '/evaluator.txt', '%s=%s/%s.txt' % (name, work, name)], check=True, stdout=subprocess.DEVNULL)
        m.cc(native, P, *m.RUNTIME, frozen, '-DS1_AOT_BLOCKS="%s.h"' % native, m.A + '/s1_aot.c'); return files, w(name + '.run.glon', '[ %s ]\n' % ' '.join([call] * times)), native
    with ThreadPoolExecutor(4) as pool: ready = list(pool.map(prepare, m.PROGRAMS))
    for (name, call, times), (files, run, native) in zip(m.PROGRAMS, ready):
        took = []
        for glon in work + '/frozen', native:
            load = min(m.once([glon, *files, none])[0] for _ in range(rounds * 3)); took += [(min(m.once([glon, *files, run])[0] for _ in range(rounds)) - load) / times * 1e3, load * 1e3]
        print('| %s | %d | %.2f | %.3f | %.1f | %.2f |' % (name, cells[name], took[0], took[2], took[1], m.peak([work + '/frozen', *files, run]) / 1024), flush=True)
    files = made(w('deep.glon', DEEP), 'deep'); lo, hi = 1, 30000
    while hi - lo > 1:
        mid = (lo + hi) // 2; p = subprocess.run([work + '/frozen', *files, w('d.glon', '[ deep %d ]\n' % mid)], capture_output=True, text=True); good = p.returncode == 0 and p.stdout.split('\n')[-2] == str(mid); lo, hi = (mid, hi) if good else (lo, mid)
    print('| sum | %d | | | | |\n\nrecursion: %d deep' % (sum(cells[p[0]] for p in m.PROGRAMS), lo))


main()
