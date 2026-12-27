#!/usr/bin/env python3
"""aot.py build RECIPE OUT [--cc CC] [--flags FLAGS] [--suffix .exe] [--lean WORK]
aot.py check RECIPE OUT [--suffix .exe]

build: a program with native code for Glon's evaluator and for the masm of its applications.
The translation is always made again from the sources, never kept: a host that writes its
code down is built and runs each application, translate.py makes OUT/blocks.h, and the
program is compiled with it.  Then the program runs each application itself and must say
that its translation is current (not with a cross compiler).

--lean WORK, a directory made by lean-setup.sh: also have Lean compare the translation with the
proved one (prove-blocks.sh, FORMAL.md) before anything is compiled.

check: is the program in OUT still what the sources give?  Makes the translation again, elsewhere,
and compares.  Changes nothing.  Exits 1 and says what is stale.

A RECIPE is a text file; paths are from the repository's root:
  program NAME
  profile NAME                 of profiles/, or default
  source  FILE...              all but s1.c
  flags   FLAG...              for the C compiler
  app     NAME ARGUMENT...     how the program loads an application; one line each, any number"""
import filecmp, os, re, shlex, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../..')
RUNTIME = ['r0_s1_runtime.c', 'r0_s1_session.c', 'r0_s1_show.c']
HOSTCC = shlex.split(os.environ.get('HOSTCC', 'cc'))
FLAGS = ['-std=gnu17', '-fwrapv', '-w', '-I.']


def stop(text): sys.exit('aot: ' + text)


def sh(cmd, env=None, keep=False):
    p = subprocess.run(cmd, cwd=R, env=dict(os.environ, **(env or {})), capture_output=True, text=True, errors='replace')
    if p.returncode and not keep: stop('%s\nended with %d\n%s' % (shlex.join(cmd), p.returncode, (p.stdout + p.stderr)[-2000:]))
    return p


def recipe(name):
    r = {'app': [], 'source': [], 'flags': [], 'profile': ['default']}
    for n, l in enumerate(open(name), 1):
        w = shlex.split(l, comments=True)
        if not w: continue
        if w[0] not in ('program', 'profile', 'source', 'flags', 'app') or len(w) < 2: stop('%s:%d: %s' % (name, n, l.strip()))
        if w[0] == 'app': r['app'].append((w[1], w[2:]))
        elif w[0] in ('source', 'flags'): r[w[0]] += w[1:]
        else: r[w[0]] = w[1:]
    if 'program' not in r or not r['source']: stop(name + ': needs program and source')
    return r


def s1_of(r, work):
    p = r['profile'][0]
    if p == 'default': return R + '/s1.c', []
    d = '%s/profile/%s' % (work, p)
    sh(['sh', 'scripts/glon-profile.sh', 'profiles/%s.profile' % p, d])
    return d + '/s1_profile.c', ['-include', d + '/glon_profile.h']


def translation(r, work):
    """work/blocks.h, from the sources as they are; and what translate.py said"""
    s1, inc = s1_of(r, work)
    dump = ['-DS1_FROZEN_SOURCE="%s"' % s1, H + '/code_dump.c']
    sh([*HOSTCC, *FLAGS, '-O1', *r['flags'], *inc, H + '/evaluator.c', *RUNTIME, *dump, '-o', work + '/evaluator'])
    sh([work + '/evaluator'], {'S1_DUMP': work + '/evaluator.txt'})
    names = []
    if r['app']:
        sh([*HOSTCC, *FLAGS, '-O2', *r['flags'], *inc, *r['source'], *dump, '-o', work + '/host'])
        libraries(work, r['flags'])
        for name, args in r['app']:
            sh([work + '/host', *args], {'S1_DUMP': '%s/%s.txt' % (work, name)})
            names.append('%s=%s/%s.txt' % (name, work, name))
    return sh([sys.executable, H + '/translate.py', work + '/blocks.h', '--evaluator', work + '/evaluator.txt', *names]).stdout.strip()


def libraries(d, flags):
    """Glon's command line looks for glon-lib beside itself; each module that the recipe compiles in reads one or two more"""
    names = ['prelude', 'binding', 'strings', 'strings-ext']
    for f in flags:
        if f.startswith('-DGLON_MODULE_'): names += {'file': ['file', 'file-stream']}.get(f[14:].lower(), [f[14:].lower()])
    sh(['make', '-s', *['glon-lib/%s.glon' % n for n in names]]); os.makedirs(d + '/glon-lib', exist_ok=True)
    for n in names: shutil.copy(R + '/glon-lib/%s.glon' % n, d + '/glon-lib')


def id_in(name):
    m = re.search(rb's1-aot-id:([0-9a-f]{16})', open(name, 'rb').read())
    return m and m.group(1).decode()


def runs(r, program):
    """What the program itself says, application by application"""
    bad = []
    for name, args in r['app'] or [('evaluator', None)]:
        with tempfile.TemporaryDirectory() as d:
            if args is None: continue
            sh([program, *args], {'S1_AOT_REPORT': '1', 'S1_AOT_LOG': d + '/log'})
            log = open(d + '/log').read() if os.path.exists(d + '/log') else 's1-aot: no report\n'
        first = log.split('\n')[0]; print('  %-12s %s' % (name, first.replace('s1-aot: ', '')))
        if 's1-aot: current' != first[:15] or 'nearest to %s:' % name not in log and 'masm: 0' not in log and 'masm:' in log: bad.append(name + '\n' + log)
    return bad


def main():
    a = sys.argv[1:]; opt = {'--cc': 'cc', '--flags': '', '--suffix': '', '--lean': ''}
    for o in opt:
        if o in a: i = a.index(o); opt[o] = a[i + 1]; del a[i:i + 2]
    if len(a) != 3 or a[0] not in ('build', 'check'): sys.exit(__doc__)
    r, out = recipe(a[1]), os.path.abspath(a[2]); program = '%s/%s%s' % (out, r['program'][0], opt['--suffix'])
    with tempfile.TemporaryDirectory(prefix='aot-') as work:
        said = translation(r, work); new = said.split(':')[0]; print('translation ' + said)
        old = out + '/blocks.h'; have = os.path.exists(old)
        same = have and filecmp.cmp(old, work + '/blocks.h', False)
        if a[0] == 'check':
            bad = []
            if not have: bad.append('there is no %s' % old)
            elif not same: bad.append('%s is not what the sources give now' % old)
            built = id_in(program) if os.path.exists(program) else None
            if built != new: bad.append('%s has translation %s; the sources give %s' % (program, built or 'none', new))
            for b in bad: print('STALE: ' + b)
            if bad: sys.exit(1)
            print('current: ' + program); return
        os.makedirs(out, exist_ok=True)
        print('blocks.h ' + ('unchanged' if same else 'made again' if have else 'made'))
        if not same: shutil.copyfile(work + '/blocks.h', old)
        if opt['--lean']: print(sh([H + '/prove-blocks.sh', os.path.abspath(opt['--lean']), old]).stdout.strip())
        s1, inc = s1_of(r, work)
        sh([*shlex.split(opt['--cc']), *FLAGS, '-O2', *shlex.split(opt['--flags']), *r['flags'], *inc, *r['source'],
            '-DS1_FROZEN_SOURCE="%s"' % s1, '-DS1_AOT_BLOCKS="%s"' % old, H + '/s1_aot.c', '-o', program])
        libraries(out, r['flags'])
        if id_in(program) != new: stop('the program does not have the translation just made')
        if shlex.split(opt['--cc']) == HOSTCC:
            bad = runs(r, program)
            if bad: stop('the program does not use its translation: ' + '\n'.join(bad))
        print('built ' + program)


if __name__ == '__main__': main()
