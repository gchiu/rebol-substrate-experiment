#!/usr/bin/env python3
"""GL-ANDROID-2 on an emulator (1080x2400, 420 dpi): packages of the kit run, save, and update only with their own key.

Installs and removes nz.example.tally and org.glon.tasks. Throwaway keys, in a temporary folder.
"""
import sys
import tempfile
import device as d
from device import *
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / 'build/android/glon-android-kit/glonapk.py'
TALLY, TASKS = 'nz.example.tally', 'org.glon.tasks'
ADD, COPY = (240, 552), (612, 552)
bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{more}]' if more and not ok else ''), flush=True)
    if not ok: bad.append(what)


def press(at, wait=.7): sh('input tap %d %d' % at); time.sleep(wait)


def make(*a):
    if a[0] != 'newkey': a += ('--for', 'emulator')
    r = subprocess.run([sys.executable, str(KIT), *map(str, a)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode: sys.exit(r.stdout + r.stderr)


def install(apk):
    r = subprocess.run([str(ADB), '-s', SERIAL, 'install', '-r', str(apk)], capture_output=True, text=True, timeout=60)
    return r.stdout + r.stderr


def count(name):
    """the picture of the line "Count: N" """
    return Image.open(shot(name)).convert('L').crop((0, 370, 700, 460))


def same(a, b): return ImageChops.difference(a, b).getextrema()[1] < 8


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    (t / 'pw').write_text('throwaway-test-1\n')
    for k in 'ab': make('newkey', t / f'{k}.p12', '--name', k, '--password-file', t / 'pw')
    text = (HERE / 'apps/tally.app').read_text(encoding='utf-8')
    for f in ('tally.glon', 'tally.png'): (t / f).write_bytes((HERE / 'apps' / f).read_bytes())
    for n in ('1.0', '1.1'): (t / f'{n}.app').write_text(text.replace('1.0', n), encoding='utf-8')
    sign = lambda k: ('--release', '--key', t / f'{k}.p12', '--password-file', t / 'pw')
    make(t / '1.0.app', '-o', t / 'test.apk')
    make(t / '1.0.app', '-o', t / 'a10.apk', *sign('a'))
    make(t / '1.1.app', '-o', t / 'a11.apk', *sign('a'))
    make(t / '1.1.app', '-o', t / 'b11.apk', *sign('b'))
    make(HERE / 'apps/tasks.app', '-o', t / 'tasks.apk')

    for p in (TALLY, TASKS): adb('uninstall', p)
    d.PKG = TASKS
    check('the task list installs', 'Success' in install(t / 'tasks.apk'))
    start()
    press((380, 238), 1.2); text_ = 'Milk'; sh(f'input text {text_}'); key('KEYCODE_ENTER', wait=1)
    check('it saves without any sample data', file('view/data/tasks.tsv') == '0\tMilk\n', file('view/data/tasks.tsv'))

    d.PKG = TALLY
    check('the new application installs', 'Success' in install(t / 'test.apk'))
    check('and starts', 'dp: files' in start())
    for _ in range(3): press(ADD)
    check('it counts and saves', file('view/data/tally.txt') == '3\n', repr(file('view/data/tally.txt')))
    press(COPY)
    check('its service answers', 'clipboard write: ok' in sh('logcat -d -s glon'), sh('logcat -d -s glon')[-300:])
    check('a release cannot replace a test package', 'UPDATE_INCOMPATIBLE' in install(t / 'a10.apk'))
    adb('uninstall', TALLY)

    check('the release installs', 'Success' in install(t / 'a10.apk'))
    check('the release starts', 'dp: files' in start())
    zero = count('kit-0')
    for _ in range(2): press(ADD)
    two = count('kit-2')
    check('the release counts', not same(zero, two))
    check('nobody can look into it', 'not debuggable' in sh(f'run-as {TALLY} ls 2>&1'))
    check('another key cannot update it', 'UPDATE_INCOMPATIBLE' in install(t / 'b11.apk'))
    check('its own key can', 'Success' in install(t / 'a11.apk') and 'versionName=1.1' in sh(f'dumpsys package {TALLY}'))
    start()
    check('and what it saved is kept', same(two, count('kit-2b')))
    check('an older version is refused', 'VERSION_DOWNGRADE' in install(t / 'a10.apk'))
    for p in (TALLY, TASKS): adb('uninstall', p)
sys.exit(f'{len(bad)} failed: {bad}' if bad else None)
