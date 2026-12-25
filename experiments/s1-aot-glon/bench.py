#!/usr/bin/env python3
"""bench.py BOOT WORK [TIMES] -- time and memory of translate.py and of the translator in Glon, for one translation.
BOOT is the directory bootstrap.sh made, WORK the one compare.py made (its recipes and profiles).  Best of TIMES
(5; frozen S1 and the fast interpreter 2).  Memory is the most the process had resident.  The C must be the same each time."""
import os, shutil, subprocess, sys, tempfile, time
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.abspath(H + '/../s1-aot'); R = os.path.abspath(H + '/../..')
boot, work = (os.path.abspath(a) for a in sys.argv[1:3]); times = int(sys.argv[3]) if len(sys.argv) > 3 else 5
F = ['-std=gnu17', '-fwrapv', '-w', '-I.', '-O2', '-DGLON_MODULE_FILE', '-DGLON_MODULE_LOOP', '-pthread', '-include', boot + '/profile/glon_profile.h',
     'glon.c', 'r0_s1_runtime.c', 'r0_s1_session.c', 'r0_s1_show.c', 'glon_io_file.c', 'glon_io_file_posix.c', 'glon_io_file_cli.c',
     '-DS1_FROZEN_SOURCE="%s/profile/s1_profile.c"' % boot]


def build(name, *more):
    subprocess.run([os.environ.get('CC', 'cc'), *F, *more, '-o', boot + '/' + name], cwd=R, check=True); return boot + '/' + name


# A process counts the memory of the one that started it as its own, so a small one starts them.
START = r"""
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
int main(int n, char **a) {
    struct timespec s, e; struct rusage u; int st;
    clock_gettime(CLOCK_MONOTONIC, &s);
    pid_t p = fork();
    if (!p) { freopen("/dev/null", "w", stdout); execv(a[1], a + 1); _exit(127); }
    wait4(p, &st, 0, &u); clock_gettime(CLOCK_MONOTONIC, &e);
    printf("%d %.6f %ld", st, (e.tv_sec - s.tv_sec) + (e.tv_nsec - s.tv_nsec) / 1e9, u.ru_maxrss);
}"""
subprocess.run([os.environ.get('CC', 'cc'), '-w', '-x', 'c', '-', '-o', boot + '/start'], input=START, text=True, check=True)


def run(cmd):
    """Seconds, and KB resident at the most"""
    status, t, kb = subprocess.run([boot + '/start', *cmd], capture_output=True, text=True).stdout.split()
    if status != '0': sys.exit('stopped: %s' % cmd)
    return float(t), int(kb)


glon = [('frozen S1', boot + '/translate-frozen', 2), ('fast interpreter', build('translate-fast', A + '/../s1-fast/s1_fast.c'), 2),
        ('native evaluator', build('translate-evaluator', '-DS1_AOT_BLOCKS="%s/ev/server-https.h"' % work, A + '/s1_aot.c'), times),
        ('native, all', boot + '/translate-glon', times)]
jobs = [(n, work + '/' + n + '/evaluator.txt', [(a, '%s/%s/%s.txt' % (work, n, a)) for a in apps]) for n, apps in
        [('fib', ['fib']), ('json', ['json']), ('glon', ['latex', 'deflate'])]] + [('translator', boot + '/evaluator.txt', [('translator', boot + '/translator.txt')])]
print('%-12s %-18s %10s %8s %9s' % ('translated', 'by', 'seconds', '/Python', 'MB'))
for name, ev, apps in jobs:
    with tempfile.TemporaryDirectory() as d:
        for i, f in enumerate([ev, *(f for _, f in apps)]): shutil.copy(f, '%s/%d.txt' % (d, i))
        with open(d + '/job.glon', 'w') as f:
            f.write('aot/translate "out.h" reduce [ "evaluator" %s ] reduce [ %s ]\n' % (
                ' '.join('"%s"' % n for n, _ in apps), ' '.join('"%d.txt"' % i for i in range(len(apps) + 1))))
        py = [sys.executable, A + '/translate.py', d + '/py.h', '--evaluator', ev, *('%s=%s' % a for a in apps)]
        t = [run(py) for _ in range(times)]; subprocess.run([sys.executable, H + '/reference.py', *py[2:]], check=True, stdout=subprocess.DEVNULL); base = min(x for x, _ in t)
        print('%-12s %-18s %10.3f %8s %9.1f' % (name, 'translate.py', base, '', max(m for _, m in t) / 1024))
        for how, program, n in glon:
            t = []
            for _ in range(n):
                t.append(run([program, '--io-root', d, '--allow-file-read', '--allow-file-write',
                              *('%s/%s.glon' % (H, x) for x in ('cells', 'text', 'blocks', 'write', 'translate')), d + '/job.glon']))
                if open(d + '/out.h', 'rb').read() != open(d + '/py.h', 'rb').read(): sys.exit('not the same C: ' + name)
            s = min(x for x, _ in t)
            print('%-12s %-18s %10.3f %8.1f %9.1f' % ('', how, s, s / base, max(m for _, m in t) / 1024), flush=True)
