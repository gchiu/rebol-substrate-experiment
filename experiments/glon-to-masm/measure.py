#!/usr/bin/env python3
"""measure.py BUILD WORK [ROUNDS [PROGRAM...]] -- speed, code size and memory of the programs, evaluated and compiled, on the three back ends.
BUILD is a directory made by build.sh.  For the native back end the image of each loaded program is translated by ../s1-aot, as aot.py
does it.  A time is the best of ROUNDS whole processes, less the best that only loads the same files; compiled code repeats the call
TIMES times, to be long enough to measure.  Memory is the most the process had resident."""
import os, re, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..'); A = R + '/experiments/s1-aot'
PROGRAMS = [('fib', 'fib 24', 15), ('gcd', 'sum-gcd 2000 144', 40), ('collatz', 'longest 300', 20), ('primes', 'primes 1500', 20), ('mandelbrot', 'mandelbrot 24 16 60', 20),
            ('nasch', "nasch-init-seed 1 nasch-init loop/range 'i 0 200 [ nasch-step ] nasch-seed", 20)]      # the traffic simulation: 200 steps
PLACE = {'nasch': R + '/demo/shop/demos/nasch.glon'}
RUNTIME = ['glon.c', 'r0_s1_runtime.c', 'r0_s1_session.c', 'r0_s1_show.c']


def cc(out, profile, *more):
    subprocess.run(['cc', '-std=gnu17', '-fwrapv', '-w', '-I.', '-O2', '-DGLON_MODULE_LOOP', '-include', profile + '/glon_profile.h', *more, '-o', out], cwd=R, check=True)


def once(cmd):
    """Seconds, and the last line it printed"""
    t = time.perf_counter(); p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); t = time.perf_counter() - t; assert p.returncode == 0, p.stdout
    return t, p.stdout.decode('latin-1').split('\n')[-2]


def peak(cmd):
    """KB: the peak of the process itself, read until it ends.  (What wait4 says has the parent's size in it.)"""
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); most = 0
    while p.poll() is None:
        try: m = re.search(r'VmHWM:\s+(\d+)', open('/proc/%d/status' % p.pid).read()); it = os.readlink('/proc/%d/exe' % p.pid)
        except OSError: break
        if m and it == os.path.realpath(cmd[0]): most = max(most, int(m[1]))
        time.sleep(.0002)
    p.wait(); return most


def main():
    build, work = map(os.path.abspath, sys.argv[1:3]); rounds = int(sys.argv[3]) if sys.argv[3:] else 3; only = sys.argv[4:]; os.makedirs(work, exist_ok=True)
    P = build + '/profile'; frozen = '-DS1_FROZEN_SOURCE="%s/s1_profile.c"' % P; dump = [frozen, A + '/code_dump.c']; lib = work + '/glon-lib'
    if not os.path.exists(lib): os.symlink(build + '/run/glon-lib', lib)
    cc(work + '/frozen', P, *RUNTIME, P + '/s1_profile.c'); cc(work + '/fast', P, *RUNTIME, frozen, 'experiments/s1-fast/s1_fast.c')
    cc(work + '/dump', P, *RUNTIME, *dump); cc(work + '/evaluator', P, A + '/evaluator.c', *RUNTIME[1:], *dump)
    image = lambda name, *cmd: subprocess.run(cmd, env=dict(os.environ, S1_DUMP='%s/%s.txt' % (work, name)), check=True, stdout=subprocess.DEVNULL)
    image('evaluator', work + '/evaluator')
    print('| program | call | back end | evaluated | compiled | times faster | memory, evaluated | memory, compiled |\n|---|---|---|---|---|---|---|---|'); sizes = []
    for name, call, times in PROGRAMS:
        if only and name not in only: continue
        source = PLACE.get(name, '%s/programs/%s.glon' % (H, name)); masm = '%s/%s.masm.glon' % (work, name)
        r = subprocess.run([sys.executable, H + '/reference.py', source, masm, '--partial'], capture_output=True, text=True, check=True); cells = int(re.search(r'(\d+) cells', r.stdout)[1])
        files = {'evaluated': [source], 'compiled': [source, H + '/support.glon', H + '/link.glon', masm]}
        calls = {'none': '[ 0 ]', 'evaluated': '[ %s ]' % call, 'compiled': '[ %s ]' % ' '.join([call] * times)}
        for k, v in calls.items(): open('%s/%s.%s.glon' % (work, name, k), 'w').write(v + '\n')
        image(name, work + '/dump', *files['compiled'], '%s/%s.none.glon' % (work, name))
        subprocess.run([sys.executable, A + '/translate.py', '%s/%s.h' % (work, name), '--evaluator', work + '/evaluator.txt', '%s=%s/%s.txt' % (name, work, name)], check=True, stdout=subprocess.DEVNULL)
        cc('%s/%s.native' % (work, name), P, *RUNTIME, frozen, '-DS1_AOT_BLOCKS="%s/%s.h"' % (work, name), A + '/s1_aot.c')
        for back, glon in [('frozen S1', work + '/frozen'), ('fast', work + '/fast'), ('native', '%s/%s.native' % (work, name))]:
            took, memory, said = {}, {}, set()
            for how in files:
                run = [once([glon, *files[how], '%s/%s.%s.glon' % (work, name, how)]) for _ in range(rounds)]
                load = min(once([glon, *files[how], '%s/%s.none.glon' % (work, name)])[0] for _ in range(rounds))
                took[how] = (min(x[0] for x in run) - load) / (times if how == 'compiled' else 1); memory[how] = peak([glon, *files[how], '%s/%s.%s.glon' % (work, name, how)]); said |= {x[1] for x in run}
            assert len(said) == 1, said
            print('| %s | %s | %s | %.1f ms | %.2f ms | %.0f | %.2f MB | %.2f MB |' % (name, call, back, took['evaluated'] * 1e3, took['compiled'] * 1e3, took['evaluated'] / took['compiled'], memory['evaluated'] / 1024, memory['compiled'] / 1024), flush=True)
        sizes.append((name, cells, len(re.sub(r';;.*', '', open(source).read()).replace('[', ' [ ').replace(']', ' ] ').split()), os.path.getsize(source), os.path.getsize(masm)))
    print('\n| program | code, cells | source, tokens | source, bytes | compiled file, bytes |\n|---|---|---|---|---|')
    for s in sizes: print('| %s | %d | %d | %d | %d |' % s)


if __name__ == "__main__": main()
