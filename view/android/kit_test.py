#!/usr/bin/env python3
"""GL-ANDROID-2: the kit's own checks. No device; the kit must be built (build.py --package kit).

Works on a copy of the kit in a temporary folder, with throwaway keys.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILT = HERE.parent / 'build/android/glon-android-kit'
bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{more}]' if more and not ok else ''), flush=True)
    if not ok:
        bad.append(what)


def tool(*a, kit=None):
    r = subprocess.run([sys.executable, str((kit or KIT) / 'glonapk.py'), *map(str, a)], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    return r.returncode, r.stdout + r.stderr


GOOD = dict(name='"Test"', id='nz.example.test', version='1.0', main='a.glon')


def refuse(what, want, more='', **change):
    d = Path(tempfile.mkdtemp(dir=TMP))
    (d / 'a.glon').write_text('[ ]')
    (d / 'a.txt').write_text('x')
    (d / 'my.jks').write_text('x')
    (d / 'wide.png').write_bytes(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\0\x02\0\0\0\x01')
    lines = [f'{k} {v}' for k, v in {**GOOD, **change}.items() if v is not None]
    (d / 't.app').write_text('\n'.join(lines) + '\n' + more, encoding='utf-8')
    code, said = tool(d / 't.app')
    return what, code == 1 and want in said and 'Traceback' not in said and not list(d.glob('*.apk')), said[-300:]


def refusals():
    jobs = [
        ('a missing field', '"id" is missing', dict(id=None)),
        ('a bad id', 'two or more words', dict(id='tally')),
        ('an id with a hyphen', 'two or more words', dict(id='nz.my-app')),
        ('an id with a part that starts with a digit', 'two or more words', dict(id='nz.1app.x')),
        ('a bad version', 'must look like', dict(version='one')),
        ('version 0', 'must look like', dict(version='0.0')),
        ('a bad build', 'whole number', dict(build='0')),
        ('no source file', 'there is no file', dict(main='b.glon')),
        ('a source that is not Glon', '.glon file', dict(main='a.txt')),
        ('a source that is missing', 'there is no file', dict(more='source b.glon\n')),
        ('a source that is not Glon, as source', 'source must be a .glon file', dict(more='source a.txt\n')),
        ('two sources on a line', 'one source on a line', dict(more='source a.glon b.glon\n')),
        ('main as a source too', 'there twice', dict(more='source a.glon\n')),
        ('no icon file', 'there is no file', dict(icon='i.png')),
        ('an icon that is not PNG', 'PNG', dict(icon='a.txt')),
        ('an icon that is not square', 'square', dict(icon='wide.png')),
        ('an unknown service, with a suggestion', 'Did you mean "clipboard"', dict(services='clipbord')),
        ('an unknown line, with a suggestion', 'Did you mean "version"', dict(more='verson 1\n')),
        ('a line twice', 'twice', dict(more='name "B"\n')),
        ('an open quotation mark', 'not closed', dict(name='"Test')),
        ('a name of two words without marks', 'quotation marks', dict(name='My App')),
        ('a missing extra file', 'there is no file', dict(more='file none.txt\n')),
        ('a place outside the package', 'cannot be a place', dict(more='file a.txt as ../a.txt\n')),
        ('an absolute place', 'cannot be a place', dict(more='file a.txt as /a.txt\n')),
        ('replacing the Glon library', 'belongs to the Glon library', dict(more='file a.txt as VIEW/glon/intent.glon\n')),
        ('a file where the application saves', 'an update would put', dict(more='file a.txt as view/data/a.txt\n')),
        ('a key as a file', 'looks like a key', dict(more='file my.jks\n')),
    ]
    with ThreadPoolExecutor(4) as pool:
        for r in pool.map(lambda j: refuse(f'refused: {j[0]}', j[1], **j[2]), jobs):
            check(*r)


def parts(apk):
    with zipfile.ZipFile(apk) as z:
        return {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}


def compiled(p):
    return {n: h for n, h in p.items() if n == 'classes.dex' or n.startswith('lib/')}


def badging(apk):
    sys.path.insert(0, str(KIT))
    import glonapk
    return subprocess.run([str(glonapk.android()[0] / f'aapt2{glonapk.EXE}'), 'dump', 'badging', str(apk)],
                          capture_output=True, text=True, encoding='utf-8').stdout


def tree(apk):
    sys.path.insert(0, str(KIT))
    import glonapk
    return subprocess.run([str(glonapk.android()[0] / f'aapt2{glonapk.EXE}'), 'dump', 'xmltree', '--file', 'AndroidManifest.xml', str(apk)],
                          capture_output=True, text=True, encoding='utf-8').stdout


def packages():
    """three applications from one kit"""
    apps = {n: TMP / f'{n}.apk' for n in ('tasks', 'services', 'tally', 'notes', 'online', 'push')}
    tool(HERE / 'apps/tasks.app', '-o', TMP / 'first.apk')       # makes the kit's test key
    again = TMP / 'tally2.apk'
    jobs = [(HERE / f'apps/{n}.app', p) for n, p in apps.items()] + [(KIT / 'example/tally.app', again)]
    with ThreadPoolExecutor(2) as pool:
        for (src, _), (code, said) in zip(jobs, pool.map(lambda j: tool(j[0], '-o', j[1]), jobs)):
            check(f'{src.parent.name}/{src.name} is packaged', code == 0, said[-300:])
    p = {n: parts(a) for n, a in apps.items()}
    check('all six have the same compiled parts', sorted(compiled(p['tally'])) == ['classes.dex', 'lib/arm64-v8a/libglonview.so'] and
          compiled(p['tasks']) == compiled(p['services']) == compiled(p['tally']) == compiled(p['notes']) == compiled(p['online']) == compiled(p['push']))
    with zipfile.ZipFile(apps['notes']) as z:
        check('sources in the order given, main last', z.read('assets/apps.txt') == b'main app/notes_store.glon,app/notes_edit.glon,app/notes.glon\n')
    check('the same description gives the same package', again.read_bytes() == apps['tally'].read_bytes())
    lib = {f'assets/{f.relative_to(KIT).as_posix()}' for f in (KIT / 'glon').rglob('*') if f.is_file()}
    own = {n: sorted(x[12:] for x in p[n] if x.startswith('assets/glon/') and x not in lib) for n in p}
    check('only their own files', own == {'tasks': ['app/tasks.glon'], 'tally': ['app/tally.glon', 'view/images/tally.png'],
                                          'notes': ['app/notes.glon', 'app/notes_edit.glon', 'app/notes_store.glon'],
                                          'online': ['app/online.glon'], 'push': ['app/push.glon'],
                                          'services': ['app/services.glon', 'view/images/landscape.jpg']}, str(own))
    kinds = {'phone': apps['notes'], 'emulator': TMP / 'e.apk', 'universal': TMP / 'u.apk'}
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda k: tool(HERE / 'apps/notes.app', '--for', k, '-o', kinds[k]), ('emulator', 'universal')))
    k = {n: parts(a) for n, a in kinds.items()}
    libs = {n: sorted(x.split('/')[1] for x in v if x.startswith('lib/')) for n, v in k.items()}
    check('phone, emulator and universal packages have their processors', libs == {'phone': ['arm64-v8a'], 'emulator': ['x86_64'],
          'universal': ['arm64-v8a', 'x86_64']}, str(libs))
    check('and are otherwise the same', len({str(sorted((n, h) for n, h in v.items() if not n.startswith('lib/'))) for v in k.values()}) == 1)
    code, said = tool(HERE / 'apps/notes.app', '--for', 'tablet')
    check('an unknown kind of package is refused', code == 2 and 'universal' in said, said)
    check('no old-style signature files', not any(x.startswith('META-INF/') for v in k.values() for x in v))
    sys.path.insert(0, str(KIT))
    import glonapk
    with zipfile.ZipFile(apps['notes']) as z:
        inside = {x[12:]: z.read(x) for x in z.namelist() if x.startswith('assets/glon/')}
        listed = dict(reversed(line.split(' ', 1)) for line in z.read('assets/files.txt').decode().splitlines())
    kept = {f.relative_to(KIT / 'glon').as_posix(): f.read_bytes() for f in (KIT / 'glon').rglob('*') if f.is_file()}
    kept.update({f'app/{f.name}': f.read_bytes() for f in (HERE / 'apps').glob('notes*.glon')})
    check('sources are packaged without comments, and nothing else is changed', kept.keys() == inside.keys() and all(
        inside[n] == (glonapk.without_comments(d) if n.endswith('.glon') else d) for n, d in kept.items()))
    check('the kit keeps its comments', b';;' in kept['view/glon/intent.glon'] and b';;' not in inside['view/glon/intent.glon'])
    check('the list of files matches what is packaged', listed == {n: hashlib.sha256(d).hexdigest() for n, d in inside.items()})
    b = {n: badging(a) for n, a in apps.items()}
    check('identity', all(s in b['tally'] for s in ("name='nz.example.tally'", "versionCode='1000000'", "versionName='1.0'", "label='Tally 数'")), b['tally'][:300])
    asks = {n: sorted(set(re.findall(r"uses-permission: name='([^']+)", t))) for n, t in b.items()}
    where = [f'android.permission.ACCESS_{x}_LOCATION' for x in ('COARSE', 'FINE')]
    net = ['android.permission.ACCESS_NETWORK_STATE', 'android.permission.INTERNET']
    push = sorted(net + [f'android.permission.{x}' for x in ('POST_NOTIFICATIONS', 'FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_SPECIAL_USE', 'RECEIVE_BOOT_COMPLETED')])
    inside = {n: tree(a) for n, a in apps.items()}
    check('only the package with push has its service and receiver', {n: [x in t for x in ('PushService"', 'PushService$Wake"', 'BOOT_COMPLETED', 'SPECIAL_USE')] for n, t in inside.items()} ==
          {n: [n == 'push'] * 4 for n in apps}, str({n: 'PushService' in t for n, t in inside.items()}))
    check('others cannot start the service', inside['push'].count('exported(0x01010010)=false') == 2, inside['push'][-1500:])
    check('no Google Play services, no Firebase', not any(re.search('firebase|com.google.android', t, re.I) for t in inside.values()))
    check('permissions only where a service needs them', asks == {'online': net, 'push': push, 'tasks': [], 'tally': [], 'notes': [], 'services': where}, str(asks))
    check('test packages can be inspected', all('application-debuggable' in t for t in b.values()))
    d = TMP / 'odd'; d.mkdir(); (d / 'a.glon').write_text('[ ]')
    (d / 'o.app').write_text('name @Graham\'s\nid nz.example.odd\nversion 1\nmain a.glon\n')
    code, said = tool(d / 'o.app', '-o', d / 'o.apk')
    check('a name with an apostrophe and @', code == 0 and "label='@Graham's'" in badging(d / 'o.apk'), said)
    (d / 'o.app').write_text('name "<b> & \\n"\nid nz.example.odd\nversion 1\nmain a.glon\n')
    code, said = tool(d / 'o.app', '-o', d / 'o.apk')
    check('a name with < & and a backslash', code == 0 and r'<b> & \\n' in badging(d / 'o.apk'), said + badging(d / 'o.apk')[:200])


def release():
    word, other = TMP / 'pw.txt', TMP / 'pw2.txt'
    word.write_text('throwaway-test-1\n'); other.write_text('something-else\n')
    k1, k2 = TMP / 'one.p12', TMP / 'two.p12'
    src = HERE / 'apps/tally.app'
    code, said = tool('newkey', k1, '--name', 'Test, "Person" + 1', '--password-file', word)
    check('a key is made', code == 0 and k1.exists(), said)
    before = k1.read_bytes()
    code, said = tool('newkey', k1, '--name', 'x', '--password-file', word)
    check('a key is never replaced', code == 1 and 'not replaced' in said and k1.read_bytes() == before, said)
    code, said = tool('newkey', HERE / 'k.p12', '--name', 'x', '--password-file', word)
    check('no key inside a Git repository', code == 1 and 'Git repository' in said and not (HERE / 'k.p12').exists(), said)
    tool('newkey', k2, '--name', 'Two', '--password-file', word)
    out = [TMP / f'r{i}.apk' for i in range(5)]
    said = [tool(src, '--release', '--key', k, '--password-file', w, '-o', o)
            for k, w, o in ((k1, word, out[0]), (k1, word, out[1]), (k2, word, out[2]), (k1, other, out[3]))]
    mark = [re.search(r'your key: (\w{64})', s[1]) for s in said]
    check('a release is signed', said[0][0] == 0 and mark[0], said[0][1])
    check('the same key gives the same signer, another key another', mark[0] and mark[1] and mark[2] and mark[0][1] == mark[1][1] != mark[2][1])
    check('a release cannot be inspected', 'debuggable' not in badging(out[0]) and 'nz.example.tally' in badging(out[0]))
    check('a wrong password writes nothing', said[3][0] == 1 and not out[3].exists() and 'Traceback' not in said[3][1], said[3][1][-300:])
    check('no password is shown', not any('throwaway' in s[1] or 'something-else' in s[1] for s in said))
    code, said = tool(src, '--release')
    check('a release needs a key', code == 1 and 'needs --key' in said, said)
    tool(src, '-o', TMP / 'makes-the-test-key.apk')
    word.write_text('android\n')
    code, said = tool(src, '--release', '--key', KIT / 'test.keystore', '--password-file', word, '-o', out[4])
    check('a release refuses the test key', code == 1 and 'test key' in said and not out[4].exists(), said)


def damage():
    k = TMP / 'damaged'
    shutil.copytree(KIT, k)
    with open(k / 'glon/view/glon/intent.glon', 'a') as f:
        f.write(' ')
    code, said = tool(HERE / 'apps/tally.app', '-o', TMP / 'd.apk', kit=k)
    check('a changed kit is refused', code == 1 and 'damaged' in said and not (TMP / 'd.apk').exists(), said)


with tempfile.TemporaryDirectory() as t:
    TMP = Path(t)
    KIT = TMP / 'a kit'         # a space in its path, outside the repository
    shutil.copytree(BUILT, KIT, ignore=shutil.ignore_patterns('__pycache__', 'test.keystore'))
    for name in sys.argv[1:] or ('refusals', 'packages', 'release', 'damage'):
        globals()[name]()
sys.exit(f'{len(bad)} failed: {bad}' if bad else None)
