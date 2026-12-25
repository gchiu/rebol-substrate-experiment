#!/usr/bin/env python3
"""runtime_apps.py WORK OUT PLACES TURNS [SEED] [RECIPE...] -- runtime_diff.py's comparison on real Glon programs.

Builds each recipe (default: all) in OUT/NAME with s1_aot.c made to say where it is (said.py), and runs each of its
applications twice: with all its blocks, and with those of Glon's evaluator only, so that the
application's own masm is interpreted between them.  A run has too many turns to follow all in Lean, so PLACES are
drawn from it, a quarter each: any turn, turns at `enter`, turns in the interpreter, and calls of s1_run, with the
first.  There the C writes down all of M and the tables;
Runtime.lean's `turn` goes on from that for TURNS turns, or until s1_run returns.  At every turn the
position, IP and SP must be the same, after every frozen turn native[] and covered[], and at the end also all of
M and what was printed.  WORK is a directory made by lean-setup.sh, in which prove-blocks.sh has run."""
import collections, concurrent.futures as cf, glob, os, random, subprocess, sys, tempfile
import aot, said
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
SAID = r'''
#include <unistd.h>
#include <string.h>
static FILE *say; static char *at_; static long id_, left_ = -1, length_, from_[2];
static struct { char *next; long due, count; } kinds[4];     /* t any turn, e at `enter`, i in the interpreter, r s1_run called */
static void place(int start) {                  /* where in the program's output */
    fflush(stdout); fflush(stderr);
    for (int i = 0; i < 2; i++) {
        long now = lseek(i + 1, 0, SEEK_CUR);
        if (start) from_[i] = now; else fprintf(say, "%c %ld %ld\n", "OD"[i], from_[i], now);
    }
}
static void counted(void) { fprintf(say, "T %ld %ld %ld %ld %ld\n", kinds[0].count, kinds[1].count, kinds[2].count, kinds[3].count, (long)MEM_CELLS); fclose(say); }
static void first(void) {
    say = fopen(getenv("SAY_TO"), "w"); at_ = getenv("SAY_AT"); length_ = atol(getenv("SAY_TURNS"));
    atexit(counted);
    for (int k = 0; k < 4; k++) { char *c = kinds[k].next = strchr(at_, "teir"[k]); kinds[k].due = c ? atol(c + 1) : -1; }
}
/* SAY_AT: t123,t200,e5, ... each kind in the order in which they come */
static int wanted(int k) {
    if (kinds[k].count++ != kinds[k].due) return 0;
    char *c = kinds[k].next = strchr(kinds[k].next + 1, "teir"[k]); kinds[k].due = c ? atol(c + 1) : -1;
    return 1;
}
static void window(char kind, int n, cell ip, cell sp) {
    fprintf(say, "W %ld %c %d %lld %lld %ld\n", id_++, kind, n, (long long)ip, (long long)sp, length_);
    for (int i = 0; i < CODE_END; i++) {
        if (native[i]) fprintf(say, "n %d %d\n", i, native[i]);
        if (covered[i]) fprintf(say, "c %d %d\n", i, covered[i]);
        if (i >= CODE_BASE && seen[i]) fprintf(say, "s %d %lld\n", i, (long long)seen[i]);
    }
    for (long i = 0; i < MEM_CELLS; i++) if (M[i]) fprintf(say, "%ld %lld\n", i, (long long)M[i]);
    fprintf(say, "E\n");
    place(1); left_ = length_;
}
static void state(char what, cell ip, cell sp) {
    fprintf(say, "%c %lld %lld %llu %llu\n", what, (long long)ip, (long long)sp, (unsigned long long)tables(), (unsigned long long)memory());
    place(0); left_ = -1;
}
static void said(char at, int n, cell ip, cell sp) {
    if (left_ == 0) state('Z', ip, sp);
    int due = wanted(0);
    if (at == 'E') due |= wanted(1); else if (at == 'N') due |= wanted(2);
    if (due && left_ < 0) window(at, n, ip, sp);
    if (left_ < 0) return;
    left_--;
    if (at == 'G') fprintf(say, "G %d %lld %lld\n", n, (long long)ip, (long long)sp);
    else if (at == 'E') fprintf(say, "E %lld %lld %llu\n", (long long)ip, (long long)sp, (unsigned long long)tables());
    else fprintf(say, "%c %lld %lld\n", at, (long long)ip, (long long)sp);
}
static void begins(cell start) {
    if (!say) first();
    if (wanted(3)) window('B', 0, start, 0);
}
static void ends(void) { if (left_ >= 0) state('X', IP, SP); }
'''
W, OUT, places, turns = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
rest = sys.argv[5:]; seed = int(rest.pop(0)) if rest and rest[0].isdigit() else 1
recipes = rest or sorted(glob.glob(H + '/recipes/*.aot')); L = W + '/research/formal-verification/lean'
os.makedirs(OUT, exist_ok=True)
open(OUT + '/said.c', 'w').write(said.text(SAID))


def build(name):
    """Two directories, each with blocks.h and the program"""
    r = aot.recipe(name); out = '%s/%s' % (OUT, os.path.basename(name)[:-4]); os.makedirs(out, exist_ok=True)
    print('%s: translation %s' % (os.path.basename(name), aot.translation(r, out)), flush=True)
    s1, inc = aot.s1_of(r, out)
    only = out + '-evaluator'; os.makedirs(only, exist_ok=True)
    aot.sh([sys.executable, H + '/translate.py', only + '/blocks.h', '--evaluator', out + '/evaluator.txt'])
    text = [open(d + '/blocks.h').read().split('\n#else\n')[1] for d in (out, only)]
    both = (out, only) if text[0] != text[1] else (out,)           # fib has no masm of its own
    for d in both:
        aot.sh([*aot.HOSTCC, *aot.FLAGS, '-I' + H, '-O2', *r['flags'], *inc, *r['source'], '-DS1_FROZEN_SOURCE="%s"' % s1,
                '-DS1_AOT_BLOCKS="%s/blocks.h"' % d, OUT + '/said.c', '-o', d + '/said'])
        aot.libraries(d)
    return [(d, name, args) for d in both for name, args in r['app']]


def run(out, name, args, at):
    b = '%s/%s' % (out, name)
    with open(b + '.out', 'w') as o, open(b + '.err', 'w') as e:
        p = subprocess.run([out + '/said', *args], cwd=R, stdout=o, stderr=e, env=dict(os.environ, S1_AOT_REPORT='0', SAY_TO=b + '.say', SAY_AT=at, SAY_TURNS=str(turns)))
    if p.returncode: sys.exit('%s ended with %d' % (b, p.returncode))
    return b


def lean(job):
    """One window: the C's text of it, and the program's output; what Lean says, and whether it is the same"""
    b, cells, head, state, want = job
    p = subprocess.run(['lean', '--run', H + '/lean/TraceRuntime.lean', str(cells), '64', '64', os.path.dirname(b) + '/blocks.h'], cwd=L, input=head + state,
                       capture_output=True, text=True, env=dict(os.environ, LEAN_PATH='%s/blocks:%s/.lake/build/lib/lean' % (W, L)))
    if p.returncode: sys.exit('lean: ' + p.stderr[-1000:])
    got = p.stdout.splitlines()[1:]
    k = next((k for k, (u, v) in enumerate(zip(want, got)) if u != v), None)
    if k is None and len(want) != len(got): k = min(len(want), len(got))
    return collections.Counter(l[0] for l in want), None if k is None else '%s, %s, turn %d: C %s, Lean %s' % (b, head.strip(), k, want[k:k + 1], got[k:k + 1])


def compare(app, pool):
    b = run(*app, '')                                       # how long is it?
    *lengths, cells = map(int, open(b + '.say').read().split()[-5:])
    draw = random.Random(seed); at = []
    for k, n in zip('teir', lengths):
        some = draw.sample(range(n), min(n, places // 4))
        at += [k + str(x) for x in sorted({0, *some} if k == 'r' else some)]
    run(*app, ','.join(at))
    out, err = open(b + '.out', 'rb').read(), open(b + '.err', 'rb').read()
    jobs, head, state, want = [], None, [], None
    for l in open(b + '.say'):
        if l[0] == 'W': head, state, want = l, [], None
        elif want is None and head:
            state.append(l)
            if l == 'E\n': want = []
        elif l[0] in 'OD' and head:
            x, y = map(int, l.split()[1:]); text = (out if l[0] == 'O' else err)[x:y]
            if l[0] == 'D': text = b''.join(t for t in text.splitlines(True) if t[:4] != b's1: ')
            want.append(l[0] + ' ' + text.hex())
            if l[0] == 'D': jobs.append((b, cells, head, ''.join(state), want)); head = None
        elif head: want.append(l.strip())
    seen, bad = collections.Counter(), []
    for c, x in pool.map(lean, jobs): seen += c; bad += [x] if x else []
    starts = {tuple(l.split()[-2:-1]) for *_, want in jobs for l in want if l[0] in 'GJ'}
    print('  %-8s %-14s of %d turns (%d at enter, %d in the interpreter, %d calls of s1_run) followed %d from %d places: enter %d, jump %d, GO %d, interpreter %d; %d returns, %d targets; %d DIFFERENT'
          % (app[1], 'evaluator only' if app[0].endswith('-evaluator') else 'all blocks', *lengths, sum(seen[k] for k in 'EJGN'), len(jobs),
             seen['E'], seen['J'], seen['G'], seen['N'], seen['X'], len(starts), len(bad)), flush=True)
    for x in bad[:4]: print('  DIFFERENT ' + x[:600])
    os.remove(b + '.say')
    return len(bad)


bad = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as pool:
    for name in recipes:
        for app in build(name): bad += compare(app, pool)
sys.exit(bad != 0)
