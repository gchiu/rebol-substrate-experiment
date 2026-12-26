#!/usr/bin/env python3
"""windows.py keep BIN KEPT | windows.py check BIN KEPT WORK [PART...] -- the tests on another machine, against what this one did.
BIN has glon (with the file module), run/fast and the same as run/glon, run/frozen and run/native (../s1-aot's, for the traffic simulation).

keep, after fuzz.py and tasks.py have run with SUMS=KEPT/sums: also keeps what the compiler writes for each source, as hashes.
check: the compiler in Glon and in Python must write the same files; and the same random programs, evaluated and compiled, must do the same as
each other, and the same as on the first machine.  Then the simulation's speed.
modules: modules/test.py, packed.py and replace.py on all three, where native.exe has blocks for a module of its own (modules/native.py).
The parts: compiler fuzz frozen glon tasks modules speed; without any, all of them.  Needs sh (Git Bash has it)."""
import glob, hashlib, json, os, re, shutil, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..'); NASCH = R + '/demo/shop/demos/nasch.glon'; EXE = '.exe' if os.name == 'nt' else ''
CALL = "nasch-init-seed 1 nasch-init loop/range 'i 0 200 [ nasch-step ] nasch-seed"
sources = lambda: [f.replace('\\', '/') for f in sorted(glob.glob(H + '/cases/*.glon') + glob.glob(H + '/programs/*.glon') + glob.glob(H + '/refused/*.glon')) + [NASCH]]


def compiled(cmd, f, out, glon):
    if os.path.exists(out): os.remove(out)
    p = subprocess.run([*cmd, f, out, '--partial'], capture_output=True, text=True, env=dict(os.environ, GLON=glon))
    return [hashlib.sha256(open(out, 'rb').read()).hexdigest() if os.path.exists(out) else None, p.stdout.replace('nothing to compile\n', ''), p.returncode]      # Python says that elsewhere


def modules(bin_, kept, work, keep):
    """bin_/run/glon is run/fast once more, where replace.py looks for it.  A machine that is slower chooses other random programs, since those that take too long
    are left out: so the numbers are not compared, but everything else is"""
    bad = 0; run = lambda b: bin_ + '/run/' + b + EXE; jobs = []
    for back, n, k in ('fast', '40', '40'), ('frozen', '4', '4'), ('module-native', '20', '16'): jobs += [(back, 'test.py', [run(back), work + '/m', n, '3000']), (back, 'packed.py', [run(back), work + '/p', k, '3000'])]
    jobs.append(('all', 'replace.py', [bin_, work + '/r', '100', '20', run('frozen'), run('module-native')]))
    for back, test, args in jobs:
        t = time.time(); p = subprocess.run([sys.executable, H + '/modules/' + test, *args], capture_output=True, text=True); said = p.stdout + 'exit %d\n' % p.returncode; bad += p.returncode != 0
        name = kept + '/modules-%s-%s.txt' % (test[:-3], back); print('\nmodules/%s, on %s, %.0f s\n%s%s' % (test, back, time.time() - t, said, p.stderr[-2000:]), flush=True)
        shape = lambda x: re.sub(r' +', ' ', re.sub(r'\d+', '#', re.sub(r'\d+ differ', lambda m: 'none differ' if m[0] == '0 differ' else m[0], x)).replace('.exe', ''))
        if keep: open(name, 'w').write(said)
        elif shape(said) != shape(open(name).read()): bad += 1; print('NOT AS ON THE FIRST MACHINE, which said\n' + open(name).read(), flush=True)
    return bad


def main():
    what, bin_, kept = sys.argv[1], os.path.abspath(sys.argv[2]).replace('\\', '/'), os.path.abspath(sys.argv[3]); work = os.path.abspath(sys.argv[4]).replace('\\', '/') if sys.argv[4:] else kept
    os.makedirs(work + '/sums', exist_ok=True); python, glon = [sys.executable, H + '/reference.py'], [shutil.which('sh'), H + '/glon-to-masm']; out = work + '/out.glon'; bad = 0; parts = sys.argv[5:] or ['compiler', 'fuzz', 'frozen', 'glon', 'tasks', 'modules', 'speed']
    if what == 'keep': json.dump({os.path.basename(f): compiled(python, f, out, '') for f in sources()}, open(kept + '/compiled.json', 'w'), indent=1); os.remove(out); modules(bin_, kept, work, True); return
    want = json.load(open(kept + '/compiled.json')); n = 0
    for f in sources() if 'compiler' in parts else []:
        for who, cmd in ('Glon', glon), ('Python', python):
            got = compiled(cmd, f, out, bin_ + '/glon' + EXE); n += 1
            if got != want[os.path.basename(f)]: bad += 1; print('%s, %s: %s, not %s' % (os.path.basename(f), who, got, want[os.path.basename(f)]), flush=True)
    if n: print('the compiler: %d results, %d not the same' % (n, bad), flush=True)
    env = dict(os.environ, SUMS=work + '/sums', GLON=bin_ + '/glon' + EXE)
    for part, *test in [['fuzz', 'fuzz.py', 'fast', '400', '3000'], ['frozen', 'fuzz.py', 'frozen', '40', '3000'], ['glon', 'fuzz.py', 'fast', '10', '3000', '--compiler', '"%s" "%s"' % tuple(x.replace('\\', '/') for x in glon)], ['tasks', 'tasks.py', 'fast', '300', '6000']]:
        if part not in parts: continue
        for f in glob.glob(work + '/sums/*'): os.remove(f)
        t = time.time(); p = subprocess.run([sys.executable, H + '/' + test[0], bin_ + '/run/' + test[1] + EXE, work + '/w', *test[2:]], capture_output=True, text=True, env=env)
        print('\n%s, on %s, %.0f s, %s\n%s%s' % (test[0], test[1], time.time() - t, 'exit %d' % p.returncode, p.stdout, p.stderr[-2000:])); bad += p.returncode != 0; same = slow = 0
        for f in glob.glob(work + '/sums/*'):
            a, b = open(f).read(), open(kept + '/sums/' + os.path.basename(f)).read()
            if 'slow' in (a, b): slow += 1
            elif a == b: same += 1
            else: bad += 1; print('not as on the first machine: ' + os.path.basename(f))
        if not same: bad += 1; print('nothing was compared: no program was as on the first machine')
        print('as on the first machine: %d programs; too slow to compare: %d' % (same, slow), flush=True)
    if 'modules' in parts: bad += modules(bin_, kept, work, False)
    masm = work + '/nasch.masm.glon'; compiled(python, NASCH, masm, ''); w = lambda n, t: (open(work + '/' + n, 'w').write(t), work + '/' + n)[1]
    files = {'evaluated': [NASCH], 'compiled': [NASCH, H + '/support.glon', H + '/link.glon', masm]}; print('\nthe traffic simulation, 200 steps' if 'speed' in parts else '')
    for back in ('frozen', 'fast', 'native') if 'speed' in parts else ():
        took = {}; said = set()
        for how, times in ('evaluated', 1), ('compiled', 20):
            best = []
            for call in '[ 0 ]', '[ %s ]' % ' '.join([CALL] * times):
                f = w('call.glon', call + '\n'); b = 9e9
                for _ in range(5): t = time.perf_counter(); p = subprocess.run([bin_ + '/run/' + back + EXE, *files[how], f], capture_output=True, text=True); b = min(b, time.perf_counter() - t)
                best.append(b)
            said.add(p.stdout.split('\n')[-2]); took[how] = (best[1] - best[0]) / times * 1e3
        bad += len(said) != 1; print('%-7s evaluated %.1f ms, compiled %.2f ms, %.0f times faster, the answer %s' % (back, took['evaluated'], took['compiled'], took['evaluated'] / took['compiled'], ' and '.join(said)), flush=True)
    print('\nALL THE SAME' if not bad else '\n%d DIFFER' % bad); sys.exit(bad > 0)


if __name__ == '__main__': main()
