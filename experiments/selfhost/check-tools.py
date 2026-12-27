#!/usr/bin/env python3
"""check-tools.py GLON RUN TRANSLATOR WORK [LEAN] -- do the comparison tools that have no check of their own notice a fault?

GLON and RUN: glon and run/glon of glon-to-masm/build.sh (FAST=1).  TRANSLATOR: what bootstrap.sh of s1-aot-glon made.  LEAN: a directory of lean-setup.sh in which
prove-blocks.sh has run, for the two tools that compare with the Lean model.  ONLY=NAME in the environment: only the tools with that in their name.

Each tool runs a few cases as it is, which must pass, and then with something wrong that both sides or one side can have:
  silent      the program under test ends well and says nothing, on both sides
  stops       it says that it halted, on both sides
  lies        it changes the first number that it prints, only where compiled code is loaded
  wrong       a translator that changes one constant in what it writes
A tool must not pass then, and must not fail only by falling over: a Python traceback is no answer."""
import contextlib, os, re, shutil, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); X = os.path.dirname(H); M = X + '/glon-to-masm/'; A = X + '/s1-aot/'; G = X + '/s1-aot-glon/'
if len(sys.argv) not in (5, 6): sys.exit(__doc__)
glon, runner, native, work = map(os.path.abspath, sys.argv[1:5]); lean = os.path.abspath(sys.argv[5]) if len(sys.argv) > 5 else None; shutil.rmtree(work, True); os.makedirs(work)


def script(name, text): f = '%s/%s' % (work, name); open(f, 'w').write('#!%s\n%s' % (sys.executable, text)); os.chmod(f, 0o755); return f


def spoiled(real, how):
    """a program in the place of `real`, but the real one for image.py and pack.py: a module is made well, and only then does it go wrong"""
    making = 'import os, sys\nif len(sys.argv) > 3 and "g2m-show" in open(sys.argv[3], errors="replace").read(): os.execv(%r, [%r, *sys.argv[1:]])\n' % (real, real)
    return script('%s-%s' % (os.path.basename(os.path.dirname(real)) + '-' + os.path.basename(real), how), making + {
        'silent': 'raise SystemExit(0)\n', 'stops': 'import sys\nsys.stderr.write("[dump] IP=0 SP=0 RP=0\\nglon: ** halted (no SIN!: a machine-level fail-stop)\\n"); sys.exit(3)\n',
        'lies': 'import re, subprocess, sys\np = subprocess.run([%r, *sys.argv[1:]], capture_output=True, text=True, errors="replace"); o = p.stdout\nif any(a.endswith("support.glon") for a in sys.argv):\n'
                '    m = list(re.finditer(r"(?m)^-?\\d+$", o))\n    if m: o = o[:m[0].start()] + str(int(m[0][0]) + 1) + o[m[0].end():]\nsys.stdout.write(o); sys.stderr.write(p.stderr); sys.exit(p.returncode)\n' % real}[how])


def translator(how):
    """in the place of translate.py or translate-glon"""
    body = {'silent': '', 'empty': 'open(sys.argv[1], "w").close()\n', 'wrong': '''p = subprocess.run([sys.executable, %r, *sys.argv[1:]], capture_output=True, text=True); sys.stdout.write(p.stdout)
t = open(sys.argv[1]).read(); n = re.subn(r"\\b1\\b(?=\\);)", "2", t); assert n[1]; open(sys.argv[1], "w").write(n[0])
''' % (A + 'translate.py')}[how]
    return '%s %s' % (sys.executable, script('translator-' + how, 'import re, subprocess, sys\n' + body))


jobs = []
def tool(name, command, faults, env=None):
    jobs.append((name, 'as it is', command(None), env and env(None), True)); jobs.extend((name, f, command(f), env and env(f), False) for f in faults)
def with_glon(real, *a): return lambda how: [a[0], real if how is None else spoiled(real, how), '%s/%s-%s' % (work, os.path.basename(a[0])[:-3], how), *a[1:]]
usual = ['silent', 'stops', 'lies']
tool('fuzz.py', with_glon(runner, M + 'fuzz.py', '12'), usual); tool('tasks.py', with_glon(runner, M + 'tasks.py', '6'), usual)
tool('modules/test.py', with_glon(runner, M + 'modules/test.py', '1'), usual); tool('modules/packed.py', with_glon(runner, M + 'modules/packed.py', '1'), usual)
tool('random_diff.py', lambda how: [A + 'random_diff.py', '5', '64', '16', '-O0'], ['silent', 'empty', 'wrong'], lambda how: {'S1_AOT_TRANSLATE': translator(how) if how else '', 'GLON': native})
tool('random_diff.py, no programs', lambda how: [A + 'random_diff.py', '5', '0' if how else '16', '16', '-O0'], ['nothing'])
kept = work + '/kept'
def replay(how):
    d = kept if how in (None, 'silent', 'stops') else '%s-%s' % (kept, how)
    if how in ('no cases', 'half'): shutil.copytree(kept, d); names = sorted(n for n in os.listdir(d) if n != 'all.txt'); [os.remove(d + '/' + n) if os.path.isfile(d + '/' + n) else shutil.rmtree(d + '/' + n) for n in (names if how == 'no cases' else names[::2])]
    return [G + 'replay.py', native if how not in ('silent', 'stops') else spoiled(native, how), d]
p = subprocess.run([sys.executable, G + 'compare.py', native, work + '/for-replay', 'strange', 'refused'], capture_output=True, text=True, env=dict(os.environ, KEEP=kept, FEW='1')); assert p.returncode == 0, p.stdout[-500:] + p.stderr[-500:]
tool('replay.py', replay, ['silent', 'stops', 'no cases', 'half', 'no folder'])
if lean: tool('runtime_diff.py', lambda how: [A + 'runtime_diff.py', lean, '3', '0' if how else '16'], ['nothing']); tool('lean_diff.py', lambda how: [A + 'lean_diff.py', lean, '3', '0' if how else '16', '64', '-O1'], ['nothing'])


one_at_a_time = threading.Lock()


def one(j):
    name, fault, command, env, good = j
    with one_at_a_time if lean in command else contextlib.nullcontext(): return finish(j, command, env, good)            # they write in LEAN


def finish(j, command, env, good):
    try: p = subprocess.run([sys.executable, *command], capture_output=True, text=True, errors='replace', timeout=400, env=dict(os.environ, **(env or {})))
    except subprocess.TimeoutExpired: return j, False, 'no end'
    said = [l for l in (p.stdout + p.stderr).split('\n') if l.strip()]; return j, (p.returncode == 0) == good and 'Traceback' not in p.stderr, 'exit %d: %s' % (p.returncode, (said or ['nothing'])[-1][:170])


jobs = [j for j in jobs if os.environ.get('ONLY', '') in j[0]]; bad = 0
with ThreadPoolExecutor(2) as pool:
    for (name, fault, _, _, good), ok, said in pool.map(one, jobs): bad += not ok; print('%-30s %-10s %-8s %s' % (name, fault, ('passes' if good else 'noticed') if ok else 'WRONG', said), flush=True)
print('%d tools as they are, %d faults; %d wrong' % (sum(j[4] for j in jobs), sum(not j[4] for j in jobs), bad)); sys.exit(bad > 0)
