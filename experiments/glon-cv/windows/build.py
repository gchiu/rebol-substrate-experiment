#!/usr/bin/env python3
"""build.py -- build the portable Windows x64 package of both applications.

    pip install ziglang==0.13.0 zstandard
    python3 experiments/glon-cv/windows/build.py [WORKDIR]

Runs on Linux or WSL, in a clone of the repository that has the commits HOST
and HEAD.  Needs git, sh and the network (conda.anaconda.org), no root and no
Windows.  Writes WORKDIR/glon-cv-windows-x64/ and the zip beside it; WORKDIR
defaults to build/glon-cv-windows.  BUILD.md says what goes in and why.
"""
import hashlib, io, json, os, shutil, struct, subprocess, sys, tarfile, urllib.request, zipfile
import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
NAME = 'glon-cv-windows-x64'
# the project's Windows port of the host (branch ci/gv-port-1-windows-demo), and
# the one change made to it: what this branch changed in VIEW since BASE, the
# pixel surfaces (view/PIXEL-SURFACE.md)
HOST = '80fd6a0162b60ebbdb76f2e0b4038924c934d732'
BASE = 'c3868d6236b1463a26291822ac20380f675b8deb'
VIEW = ['view/include', 'view/src', 'view/glon']
APPS = 'experiments/glon-cv'
STAMP = (2026, 12, 24, 0, 0, 0)          # every file's time in the zip
EXE = 'glon_demo_4m.exe'
# view/Makefile's own list for build/glon_demo_4m
SOURCES = '''tests/glon_demo.c src/gv_glon_host.c src/gv_platform.c src/gv_host.c src/gv_host_x11.c src/gv_host_webkit.c
    src/gv_view.c src/gv_table.c src/gv_backend_headless.c src/gv_backend_sdl.c src/gv_native_win32.c ../r0_s1_g1a_live.c
    ../r0_s1_g1a.c ../r0_s1_show.c ../r0_s1_session.c ../r0_s1_runtime.c ../build/profile/desktop-4m/s1_profile.c'''.split()
INCLUDE = ['include/SDL2', 'include/cairo', 'include/pango-1.0', 'include/harfbuzz', 'include/glib-2.0', 'lib/glib-2.0/include', 'include']
LIBS = ['SDL2', 'cairo', 'jpeg', 'pangocairo-1.0', 'pango-1.0', 'gobject-2.0', 'glib-2.0']
# the Glon files the applications load besides their own (measured with strace)
LOADED = ['view/glon', 'demo/shop/case.glon', 'demo/shop/list.glon', 'demo/shop/strings.glon', 'demo/shop/strings-ext.glon',
          'demo/shop/strings-text.glon', 'jupyter/prelude.glon']
LAUNCHERS = {'Contour.cmd': ('contour_app.glon', 840, 610), 'Hough.cmd': ('hough_app.glon', 930, 480)}


def run(*cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def fetch(cache):
    """The locked packages, each checked against its SHA-256."""
    os.makedirs(cache, exist_ok=True)
    for line in open(os.path.join(HERE, 'packages.lock')):
        if line.startswith('#'):
            continue
        want, url = line.split()
        path = os.path.join(cache, url.rsplit('/', 1)[1])
        if not os.path.exists(path):
            with urllib.request.urlopen(url) as r, open(path + '.part', 'wb') as f:
                shutil.copyfileobj(r, f)
            os.replace(path + '.part', path)
        if hashlib.sha256(open(path, 'rb').read()).hexdigest() != want:
            sys.exit('build: wrong SHA-256: ' + path)
        yield path, url


def unpack(path, dest):
    """A .conda file is a zip of two zstd tar files: the files, and info/."""
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith('.tar.zst'):
                data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(z.read(n))).read()
                tarfile.open(fileobj=io.BytesIO(data)).extractall(dest, filter='data')


def imports(path):
    """The DLL names a PE32+ file imports, delay-loaded ones too."""
    d = open(path, 'rb').read()
    u32 = lambda o: struct.unpack_from('<I', d, o)[0]
    pe = u32(0x3c)
    nsec, opt = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
    secs = [struct.unpack_from('<IIII', d, pe + 24 + opt + 40 * i + 8) for i in range(nsec)]

    def at(rva):
        for vsize, va, rsize, raw in secs:
            if va <= rva < va + max(vsize, rsize):
                return rva - va + raw
        sys.exit('build: bad address in ' + path)
    names = []
    for entry, size, field in ((1, 20, 12), (13, 32, 4)):
        rva = u32(pe + 24 + 112 + 8 * entry)
        o = at(rva) if rva else None
        while o is not None and u32(o + field):
            s = at(u32(o + field))
            names.append(d[s:d.index(b'\0', s)].decode())
            o += size
    return names


def compile_host(src, sdk, out):
    run('sh', '../scripts/glon-profile.sh', '../profiles/desktop-4m.profile', '../build/profile/desktop-4m', cwd=src + '/view')
    run(sys.executable, '-m', 'ziglang', 'cc', '-target', 'x86_64-windows-gnu', '-std=c17', '-O2', '-s', '-fno-sanitize=undefined',
        '-Wno-everything', '-Iinclude', '-I..', *['-I%s/%s' % (sdk, i) for i in INCLUDE], '-DSDL_MAIN_HANDLED',
        '-include', '../build/profile/desktop-4m/glon_profile.h', '-o', out, *SOURCES,
        *['%s/lib/%s.lib' % (sdk, x) for x in LIBS], '-lgdi32', '-Wl,--subsystem,windows', '-Wl,--stack,2097152',
        cwd=src + '/view')
    # the link time is the only thing in the file that differs between builds
    with open(out, 'r+b') as f:
        d = f.read(64)
        f.seek(struct.unpack_from('<I', d, 0x3c)[0] + 8)
        f.write(bytes(4))


def bundle(exe, bindir, packages):
    """Copies the DLLs exe needs, directly or not; answers the packages used."""
    where = {}
    for name, p in packages.items():
        for sub in ('Library/bin', '.'):
            for f in os.listdir(os.path.join(p, sub)) if os.path.isdir(os.path.join(p, sub)) else []:
                if f.lower().endswith('.dll'):
                    where.setdefault(f.lower(), (name, os.path.join(p, sub, f)))
    todo, seen, used, system = [exe], set(), {}, set()
    while todo:
        for dll in imports(todo.pop()):
            k = dll.lower()
            if k in seen:
                continue
            seen.add(k)
            if k in where:
                name, path = where[k]
                shutil.copyfile(path, os.path.join(bindir, os.path.basename(path)))
                used.setdefault(name, []).append(os.path.basename(path))
                todo.append(path)
            else:
                system.add(k)
    return used, sorted(system)


def licences(used, packages, urls, out):
    text = ['Third-party libraries in bin\\, from conda-forge (https://conda-forge.org).', 'Their licence texts are in the folders here.', '']
    for name in sorted(used):
        p = packages[name]
        about = json.load(open(p + '/info/about.json'))
        index = json.load(open(p + '/info/index.json'))
        shutil.copytree(p + '/info/licenses', os.path.join(out, name))
        text += ['%s %s' % (name, index['version']), '  files    ' + ', '.join(sorted(used[name])), '  licence  ' + str(index.get('license')),
                 '  package  ' + urls[name]]
        rec = [f for f in ('meta.yaml', 'rendered_recipe.yaml', 'recipe.yaml') if os.path.exists(p + '/info/recipe/' + f)]
        src = []
        for l in open(p + '/info/recipe/' + rec[0], encoding='utf8') if rec else []:
            l = l.strip().lstrip('- ')
            if l.startswith('url:') and l[4:].strip() not in src:
                src.append(l[4:].strip())
        text += ['  source   ' + (s or '?') for s in src if s.startswith('http') and '//conda.anaconda.org/' not in s] or ['  source   ' + str(about.get('dev_url') or about.get('home'))]
        text.append('')
    open(out + '/THIRD-PARTY.txt', 'w', newline='\r\n', encoding='utf8').write('\n'.join(text))


def main(work):
    work = os.path.abspath(work)
    src, sdk, dist = work + '/source', work + '/sdk', os.path.join(work, NAME)
    for d in (src, sdk, work + '/packages', dist):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    head = run('git', '-C', ROOT, 'log', '-1', '--format=%H', '--', APPS, *VIEW, stdout=subprocess.PIPE, text=True).stdout.strip()
    if run('git', '-C', ROOT, 'status', '--porcelain', '--', APPS, *VIEW, stdout=subprocess.PIPE, text=True).stdout:
        print('build: WARNING: uncommitted changes are not in the package')
    # the host at HOST; the applications at the last commit that changed them
    for commit, paths in ((HOST, []), (head, [APPS])):
        tar = run('git', '-C', ROOT, 'archive', commit, *paths, stdout=subprocess.PIPE).stdout
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(src, filter='data')

    change = run('git', '-C', ROOT, 'diff', BASE, head, '--', *VIEW, stdout=subprocess.PIPE).stdout
    # (src may lie inside the clone: git must not look for a repository above it)
    run('git', 'apply', '-', cwd=src, input=change, env=dict(os.environ, GIT_CEILING_DIRECTORIES=work))

    packages, urls = {}, {}
    for path, url in fetch(work + '/cache'):
        name = os.path.basename(path).rsplit('-', 2)[0]
        packages[name], urls[name] = '%s/packages/%s' % (work, name), url
        unpack(path, packages[name])
        for sub in ('include', 'lib'):
            if os.path.isdir('%s/Library/%s' % (packages[name], sub)):
                shutil.copytree('%s/Library/%s' % (packages[name], sub), '%s/%s' % (sdk, sub), dirs_exist_ok=True)

    os.makedirs(dist + '/bin')
    compile_host(src, sdk, '%s/bin/%s' % (dist, EXE))
    used, system = bundle('%s/bin/%s' % (dist, EXE), dist + '/bin', packages)
    os.makedirs(dist + '/licenses')
    licences(used, packages, urls, dist + '/licenses')
    shutil.copyfile(src + '/ci/licenses/MINGW-W64-RUNTIME.txt', dist + '/licenses/MINGW-W64-RUNTIME.txt')
    shutil.copyfile(src + '/' + APPS + '/BSL-License.txt', dist + '/licenses/REDCV-BSL-License.txt')

    for p in LOADED + [APPS]:
        s, d = os.path.join(src, p), os.path.join(dist, 'glon', p)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        (shutil.copytree if os.path.isdir(s) else shutil.copyfile)(s, d)
    for name, (app, w, h) in LAUNCHERS.items():
        open(os.path.join(dist, name), 'w', newline='\r\n').write('''@echo off
rem Glon CV experiment.  The window closes with its X or Esc.
setlocal
set "SDL_VIDEODRIVER="
cd /d "%%~dp0glon"
start "" "..\\bin\\%s" --root . --vocab-vid --app %s/%s --width %d --height %d
''' % (EXE, APPS, app, w, h))
    shutil.copyfile(HERE + '/BUILD.md', dist + '/BUILD.md')
    readme = open(HERE + '/README.txt', encoding='utf8').read().replace('@HOST@', HOST).replace('@APPS@', head)
    open(dist + '/README.txt', 'w', newline='\r\n', encoding='utf8').write(readme)

    files = sorted(os.path.relpath(os.path.join(d, f), dist) for d, _, fs in os.walk(dist) for f in fs)
    sums = ''.join('%s  %s\n' % (hashlib.sha256(open(os.path.join(dist, f), 'rb').read()).hexdigest(), f) for f in files)
    open(dist + '/SHA256SUMS.txt', 'w').write(sums)
    out = '%s/%s.zip' % (work, NAME)
    with zipfile.ZipFile(out, 'w') as z:
        for f in sorted(files + ['SHA256SUMS.txt']):
            i = zipfile.ZipInfo(NAME + '/' + f, STAMP)
            i.compress_type, i.external_attr, i.create_system = zipfile.ZIP_DEFLATED, 0o644 << 16, 3
            z.writestr(i, open(os.path.join(dist, f), 'rb').read(), compresslevel=9)
    print('Windows supplies: ' + ' '.join(system))
    print('%s  %s  (%d files, %d DLLs)' % (hashlib.sha256(open(out, 'rb').read()).hexdigest(), out, len(files) + 1, sum(map(len, used.values()))))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'build', 'glon-cv-windows'))
