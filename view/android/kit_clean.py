#!/usr/bin/env python3
"""The kit as another developer meets it: only its zip, in a clean folder.

    kit_clean.py KIT.zip            packages: Tally, Notes, and an application new to the kit
    kit_clean.py KIT.zip --device   also installs them on an emulator: they run, save, and update

Outside the repository, with a home of its own and almost no environment: an
Android SDK that has build-tools and one platform and nothing else (no NDK), and
a Java that has no compiler. Throwaway keys. Windows only so far.
"""
import hashlib, os, re, shutil, struct, subprocess, sys, tempfile, time, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{str(more)[-600:]}]' if more and not ok else ''), flush=True)
    if not ok: bad.append(what)


def png(path, size, rgb):
    """a square of one colour with a white band"""
    row = lambda y: b'\0' + (b'\xff\xff\xff' if size // 3 < y < size // 2 else bytes(rgb)) * size
    part = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + part(b'IDAT', zlib.compress(b''.join(map(row, range(size))))) + part(b'IEND', b''))


# A reading log: three sources, a picture, a list of its own, a saved file, two services
APP = '''name      "Reading log 读书"
id        org.example.reading_log
version   {version}
icon      art/icon.png
source    src/store.glon      # loaded first
source    src/words.glon
main      src/main.glon
file      art/cover.png as view/images/cover.png
file      books.txt
services  clipboard share
'''
STORE = '''[
;; the books read are lines of view/data/read.txt
rl/file: "view/data/read.txt"
rl/n: 0
rl/read: func [name] [ vb/start "file read" vb/i vb/buf 0 vb/s vb/buf vk/sp vb/s vb/buf name vb/end ]
rl/save: func [title] [
    vb/start "file begin" vb/s vb/buf vk/sp vb/s vb/buf rl/file vb/end
    loop/collect 0 rl/n func [k] [ vb/start "file line" vb/s vb/buf vk/sp vb/s-esc vb/buf title 0 s/length title vb/end 0 ]
    vb/start "file commit" vb/i vb/buf 1 vb/end
]
]
'''
WORDS = '''[
rl/title: "{title}"     ;; changed by the update
rl/first: ""
]
'''
MAIN = '''[
rl/f: func [w] [ form/field form/current w ]
rl/show: func [] [ face/set-text rl/f 'count s/+ s/from-int rl/n s/+ " x " rl/first ]
rl/started: 0
rl/loading: 0
rl/on-line: func [value] [
    p: s/find-byte value 0 124
    p: s/find-byte value + p 1 124
    either = rl/loading 1 [ either = s/length rl/first 0 [ rl/first: s/span value + p 1 s/length value ] [ 0 ] ] [ rl/n: + rl/n 1 ]
]
rl/on-done: func [] [ either = rl/loading 1 [ rl/loading: 2  rl/read rl/file ] [ rl/show ] ]
rl/add: func [self event] [ rl/n: + rl/n 1  rl/save rl/first  rl/show ]
rl/copy: func [self event] [ clipboard/write rl/first func [status detail] [ face/set-text rl/f 'said either = status 'ok [ "Copied" ] [ detail ] ] ]
rl/form: layout [
    style big button look [ height 60 ]
    margin 14
    cover: image "view/images/cover.png" 96 96
    title: heading "-"
    count: heading "-"
    across
    add: big 12 "Read it" on-click rl/add
    copy: big 8 "Copy" on-click rl/copy
    return
    said: label 30 ""
]
do-event: [
    either = current-event 'file-line [ rl/on-line current-value ] [
    either = current-event 'file-done [ rl/on-done ] [
        intent/event current-event current-value
        either either = rl/started 0 [ = current-event 'view-build ] [ 0 ] [
            rl/started: 1  rl/loading: 1  face/set-text rl/f 'title rl/title  rl/read "app/books.txt"
        ] [ 0 ]
    ] ]
    widget/flush
]
view rl/form
]
'''


def new_app(d, version, title):
    for s in ('src', 'art'): (d / s).mkdir(parents=True, exist_ok=True)
    (d / 'log.app').write_text(APP.format(version=version), encoding='utf-8')
    (d / 'src/store.glon').write_text(STORE, encoding='utf-8')
    (d / 'src/words.glon').write_text(WORDS.format(title=title), encoding='utf-8')
    (d / 'src/main.glon').write_text(MAIN, encoding='utf-8')
    (d / 'books.txt').write_text('红楼梦\nOne line only is used\n', encoding='utf-8')
    png(d / 'art/icon.png', 192, (150, 40, 40))
    png(d / 'art/cover.png', 96, (40, 90, 150))


def clean_room(tmp):
    """(environment, folder of build-tools): an SDK and a Java that can only package"""
    sdk = Path(os.environ.get('ANDROID_HOME') or Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk')
    new = lambda p: sorted(p.iterdir(), key=lambda q: [int(n) for n in re.findall(r'\d+', q.name)])[-1]
    bt, platform = new(sdk / 'build-tools'), new(sdk / 'platforms')
    shutil.copytree(bt, tmp / 'sdk/build-tools' / bt.name, ignore=shutil.ignore_patterns('renderscript', 'd8*', 'core-lambda*'))
    (tmp / 'sdk/platforms' / platform.name).mkdir(parents=True)
    shutil.copyfile(platform / 'android.jar', tmp / 'sdk/platforms' / platform.name / 'android.jar')
    jdk = next(j for j in (os.environ.get('JAVA_HOME'), 'D:/Program Files/Android/Android Studio/jbr',
                           'C:/Program Files/Android/Android Studio/jbr') if j and Path(j).is_dir())
    shutil.copytree(jdk, tmp / 'jre', ignore=shutil.ignore_patterns('javac*', 'jlink*', 'jshell*', 'src.zip', '*cef*', 'ct.sym', 'locales'))
    (tmp / 'home').mkdir()
    env = dict(SystemRoot=os.environ['SystemRoot'], PATH=os.path.join(os.environ['SystemRoot'], 'System32'),
               TEMP=str(tmp / 'home'), TMP=str(tmp / 'home'), USERPROFILE=str(tmp / 'home'), LOCALAPPDATA=str(tmp / 'home'),
               ANDROID_HOME=str(tmp / 'sdk'), JAVA_HOME=str(tmp / 'jre'),
               JAVA_TOOL_OPTIONS='--limit-modules=java.base,java.logging,java.naming,java.sql,java.xml,jdk.crypto.ec,jdk.unsupported')
    return env, tmp / 'sdk/build-tools' / bt.name


def main(kit_zip, device):
    with tempfile.TemporaryDirectory(prefix='glon kit ') as t:
        t = Path(t).resolve()
        check('the folder is outside any repository', not any((d / '.git').exists() for d in t.parents))
        with zipfile.ZipFile(kit_zip) as z: z.extractall(t)
        kit = next(t.glob('glon-android-kit-*'))
        env, bt = clean_room(t)

        def tool(*a, cwd=kit):
            r = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(kit / 'glonapk.py'), *map(str, a)], cwd=cwd, env=env, capture_output=True,
                               text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout + r.stderr
        java = lambda *a: subprocess.run([str(t / 'jre/bin/java'), *a], env=env, capture_output=True, text=True)
        check('there is no NDK, and no Java compiler', not (t / 'sdk/ndk').exists() and not list((t / 'jre/bin').glob('javac*'))
              and 'jdk.compiler' not in java('--list-modules').stdout and java('-m', 'jdk.compiler/com.sun.tools.javac.Main').returncode)
        code, said = tool('--version')
        check('it says its version', code == 0 and kit.name.rsplit('-', 1)[1] in said, said)

        # the two commands of the guide, one after the other: the first makes the test key
        for a, out in ('tally', 'tally-1.0-test.apk'), ('notes', 'notes-1.1-test.apk'):
            code, said = tool(f'example/{a}.app')
            check(f'the guide\'s {a} is packaged', code == 0 and (kit / 'example' / out).is_file(), said)

        d = t / 'my apps' / 'reading log'
        new_app(d, '1.0', 'Reading log')
        (t / 'pw').write_text('throwaway-test-1\n')
        code, said = tool('newkey', t / 'mine.p12', '--name', 'A Developer', '--password-file', t / 'pw')
        check('a developer\'s own key', code == 0, said)
        sign = ('--release', '--key', t / 'mine.p12', '--password-file', t / 'pw')
        kinds = {'phone': '', 'emulator': '-emulator', 'universal': '-universal'}
        with ThreadPoolExecutor(3) as pool:
            res = list(pool.map(lambda k: (tool('log.app', '--for', k, *sign, cwd=d), tool('log.app', '--for', k, cwd=d)), kinds))
        check('a new application: phone, emulator, universal; test and release', all(c == 0 for r in res for c, _ in r), res)
        apks = {k: d / f'log-1.0{s}.apk' for k, s in kinds.items()}
        libs, dump, inside = {}, {}, {}
        for k, a in apks.items():
            with zipfile.ZipFile(a) as z:
                libs[k] = sorted(n.split('/')[1] for n in z.namelist() if n.startswith('lib/'))
                inside[k] = {n: z.read(n) for n in z.namelist()}
            dump[k] = subprocess.run([str(bt / 'aapt2.exe'), 'dump', 'badging', str(a)], capture_output=True, text=True, encoding='utf-8').stdout
        check('their processors', libs == dict(phone=['arm64-v8a'], emulator=['x86_64'], universal=['arm64-v8a', 'x86_64']), libs)
        check('name, id, version', all(s in v for v in dump.values() for s in (
            "name='org.example.reading_log'", "versionCode='1000000'", "versionName='1.0'", "application-label:'Reading log 读书'")), dump['phone'])
        check('no permission: its services need none; not debuggable', not any('uses-permission' in v or 'debuggable' in v for v in dump.values()))
        p = inside['phone']
        check('its icon and assets, unchanged', p['res/drawable-nodpi-v4/icon.png'][:8] == b'\x89PNG\r\n\x1a\n' and p['assets/glon/view/images/cover.png'] == (d / 'art/cover.png').read_bytes()
              and p['assets/glon/app/books.txt'] == (d / 'books.txt').read_bytes(), sorted(n for n in p if 'glon/view/glon' not in n))
        check('sources in order, main last, and its services', p['assets/apps.txt'] == b'main app/src/store.glon,app/src/words.glon,app/src/main.glon clipboard share\n', p['assets/apps.txt'])
        check('the licence is in it', b'Apache License' in p['assets/glon-licence.txt'] and b'Android Open Source Project' in p['assets/glon-licence.txt'])
        signer = java('--enable-native-access=ALL-UNNAMED', '-jar', str(bt / 'lib/apksigner.jar'), 'verify', '-v', '--print-certs', str(apks['phone'])).stdout
        check('signed by the developer', 'CN=A Developer' in signer and 'v3 scheme (APK Signature Scheme v3): true' in signer, signer)
        own = (str(t), str(t).replace('\\', '/'), os.environ.get('USERNAME', '?') + '\\', 'throwaway')
        check('no path or password of the developer in it', not any(s.encode() in b for s in own for b in p.values()))
        keep = {f.relative_to(kit).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in kit.rglob('*') if f.is_file() and f.suffix not in ('.apk', '.keystore')}
        with zipfile.ZipFile(kit_zip) as z:
            check('the kit itself was not changed by use', keep == {n.split('/', 1)[1]: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}, set(keep))
        if device: on_device(t, kit, d, tool, sign)
    sys.exit(f'{len(bad)} failed: {bad}' if bad else None)


def on_device(t, kit, d, tool, sign):
    import device as v
    from PIL import Image, ImageChops
    LOG, NOTES = 'org.example.reading_log', 'nz.example.notes'

    def install(apk):
        r = subprocess.run([str(v.ADB), '-s', v.SERIAL, 'install', '-r', str(apk)], capture_output=True, text=True, timeout=60)
        return r.stdout + r.stderr
    press = lambda x, y: v.tap(x, y, .8)
    crop = lambda name, box: Image.open(v.shot(name)).convert('L').crop(box)
    same = lambda a, b: ImageChops.difference(a, b).getextrema()[1] < 8
    TITLE, COUNT = (0, 370, 1000, 460), (0, 470, 1000, 560)
    for p in (LOG, NOTES): v.adb('uninstall', p)

    # a test package can be looked into
    v.PKG = LOG
    check('the test package installs and starts', 'Success' in install(d / 'log-1.0-emulator-test.apk') and 'dp: files' in v.start(), v.sh('logcat -d -s glon AndroidRuntime')[-400:])
    v.shot('log-1'); press(*ADD); press(*ADD)
    check('it reads its own list and saves', v.file('view/data/read.txt') == '红楼梦\n红楼梦\n', repr(v.file('view/data/read.txt')))
    press(*COPY)
    check('its service answers', 'clipboard write: ok' in v.sh('logcat -d -s glon'))
    v.adb('uninstall', LOG)

    # the developer's releases
    check('the release installs and starts', 'Success' in install(d / 'log-1.0-emulator.apk') and 'dp: files' in v.start())
    press(*ADD); press(*ADD); press(*ADD)
    title, three = crop('log-r1', TITLE), crop('log-r1', COUNT)
    new_app(d, '1.1', 'My books')
    code, said = tool('log.app', '--for', 'universal', *sign, cwd=d)
    check('an update, 1.1, universal', code == 0 and 'Success' in install(d / 'log-1.1-universal.apk'), said)
    v.start(); v.shot('log-r2')
    check('it runs the new source', 'versionName=1.1' in v.sh(f'dumpsys package {LOG}') and not same(title, crop('log-r2', TITLE)))
    check('and kept what was saved', same(three, crop('log-r2', COUNT)))
    check('no error', not re.search(r'FATAL|gv-glon|uncaught|Exception', v.sh('logcat -d -s glon AndroidRuntime')))
    v.adb('uninstall', LOG)

    # Notes, the kit's example, from its first release to the next
    def notes(version):
        f = kit / 'example/notes.app'
        f.write_text(re.sub(r'(?m)^version.*', f'version  {version}', f.read_text(encoding='utf-8')), encoding='utf-8')
        code, said = tool('example/notes.app', '--for', 'emulator', *sign, '-o', t / f'n{version}.apk')
        return code == 0 and 'Success' in install(t / f'n{version}.apk')
    v.PKG = NOTES
    check('Notes 1.1 as a release', notes('1.1') and 'dp: files' in v.start())
    LIST = (0, 200, 1000, 700)
    empty = crop('n0', LIST)
    v.tap(92, 352, 1.2); v.text('Buy tea', .6); v.key('KEYCODE_BACK', wait=1); v.key('KEYCODE_BACK', wait=1)
    one = crop('n1', LIST)
    check('a note is written', not same(empty, one))
    check('Notes 1.2 updates it', notes('1.2') and 'dp: files' in v.start() and 'versionName=1.2' in v.sh(f'dumpsys package {NOTES}'))
    check('and the note is there', same(one, crop('n2', LIST)))
    v.adb('uninstall', NOTES)


ADD, COPY = (91, 210), (233, 210)
if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), '--device' in sys.argv)
