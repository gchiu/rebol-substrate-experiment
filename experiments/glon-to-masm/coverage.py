#!/usr/bin/env python3
"""coverage.py BUILD WORK [PROGRAM...] -- how much of a program really runs compiled: S1 instructions, counted by where they are.  Each program of
measure.py runs its call once evaluated and once compiled, less what only loading the same files takes.  S1 here is the frozen one with a
counter for each cell of code, in WORK."""
import os, re, subprocess, sys
import measure as m


def main():
    build, work = map(os.path.abspath, sys.argv[1:3]); only = sys.argv[3:]; os.makedirs(work, exist_ok=True); P = build + '/profile'; H = m.H; lib = work + '/glon-lib'
    if not os.path.exists(lib): os.symlink(build + '/run/glon-lib', lib)
    s = open(P + '/s1_profile.c').read(); at = s.index('M[IP++]', s.index('void s1_run(cell start) {'))
    s = s[:at] + 'M[(counts[IP < 65536 ? IP : 0]++, IP++)]' + s[at + 7:]; at = s.index('static cell here;')
    s = s[:at] + '#include <stdlib.h>\nstatic long counts[65536];\n' + s[at:] + '''
__attribute__((destructor)) static void tell(void) {
    const char *name = getenv("S1_COUNTS"); FILE *f = name ? fopen(name, "w") : 0; if (!f) return;
    fprintf(f, "%ld\\n", (long)here); for (int i = 0; i < 65536; i++) fprintf(f, "%ld\\n", counts[i]); fclose(f);
}
'''
    open(work + '/counting.c', 'w').write(s); glon = work + '/counting'; m.cc(glon, P, *m.RUNTIME, '-I' + P, work + '/counting.c')

    def count(*files):
        p = subprocess.run([glon, *files], env=dict(os.environ, S1_COUNTS=work + '/counts'), capture_output=True, text=True); assert p.returncode == 0, p.stderr
        c = [int(x) for x in open(work + '/counts')]; return c[0], c[1:], p.stdout.split('\n')[-2]
    none = work + '/none.glon'; open(none, 'w').write('[ 0 ]\n')
    print('| program | functions compiled | S1 instructions, evaluated | compiled | of these in compiled functions | in support.glon | in masm words of the source | in the evaluator and collector | evaluator work left |\n|---|---|---|---|---|---|---|---|---|')
    for name, call, _ in m.PROGRAMS:
        if only and name not in only: continue
        source = m.PLACE.get(name, '%s/programs/%s.glon' % (H, name)); masm = work + '/' + name + '.masm.glon'; run = work + '/' + name + '.call.glon'; open(run, 'w').write('[ %s ]\n' % call)
        r = subprocess.run([sys.executable, H + '/reference.py', source, masm, '--partial'], capture_output=True, text=True, check=True); done = re.search(r'(\d+) of (\d+) functions', r.stdout)
        files = [source, H + '/support.glon', H + '/link.glon', masm]; ends = [count(*files[:k], none)[0] for k in range(5)]      # where the code of each file ends
        a0, a = count(source, none), count(source, run); b0, b = count(*files, none), count(*files, run); assert a[2] == b[2], (a[2], b[2])
        new = lambda x, y, lo, hi: sum(y[1][lo:hi]) - sum(x[1][lo:hi]); whole = new(a0, a, 0, None); total = new(b0, b, 0, None)
        evaluator = new(b0, b, 0, ends[0]); own, support, compiled = new(b0, b, ends[0], ends[1]), new(b0, b, ends[1], ends[3]), new(b0, b, ends[3], None); assert own + support + compiled + evaluator == total
        print('| %s | %s | %s | %s | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %.2f%% |' % (name, '%s of %s' % done.groups() if done else 'all', format(whole, ','), format(total, ','), *(100 * x / total for x in (compiled, support, own, evaluator)), 100 * evaluator / whole), flush=True)


if __name__ == '__main__': main()
