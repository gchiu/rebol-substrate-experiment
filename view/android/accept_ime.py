#!/usr/bin/env python3
"""GL-ANDROID-IME on an emulator: every operation of a keyboard, by a test keyboard.

    accept_ime.py --install       builds and installs the test keyboard and Glon Fields
    accept_ime.py [fields|order|notes]  the tests; all without a name

A real keyboard's calls (Android's own interface between two processes), but
not a real keyboard: what Gboard itself does is tested by hand, or by pressing
its keys. Clears the data of nz.example.notes and nz.example.fields.
"""
import base64, os, shutil, subprocess, sys
import device as d
from device import *

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'build/android'
IME = 'org.glon.imetest/.Keys'
F = 'view/data/notes.txt'
bad, count = [], 0


def install():
    sys.path.insert(0, str(OUT / 'glon-android-kit'))
    sys.dont_write_bytecode = True
    import glonapk
    apk = OUT / 'glon-fields-debug.apk'
    glonapk.package(glonapk.describe(HERE / 'ime_test/fields.app'), apk, key=glonapk.test_key(OUT / 'debug.keystore'), target='emulator')
    sdk = ADB.parent.parent
    new = lambda p: sorted(p.iterdir(), key=lambda q: [int(n) for n in re.findall(r'\d+', q.name)])[-1]
    bt, jar, java = new(sdk / 'build-tools'), new(sdk / 'platforms') / 'android.jar', glonapk.java_home()
    work = OUT / 'imetest'
    shutil.rmtree(work, ignore_errors=True)
    (work / 'c').mkdir(parents=True)
    exe = '.exe' if os.name == 'nt' else ''

    def run(*c): subprocess.run([str(x) for x in c], check=True, stdout=subprocess.DEVNULL)
    run(java / f'javac{exe}', '--release', '11', '-Xlint:-options', '-nowarn', '-classpath', jar, '-d', work / 'c', HERE / 'ime_test/Keys.java')
    run(java / f'java{exe}', '-cp', bt / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', 30, '--lib', jar, '--output', work, *(work / 'c').rglob('*.class'))
    run(bt / f'aapt2{exe}', 'compile', '--dir', HERE / 'ime_test/res', '-o', work / 'res.zip')
    run(bt / f'aapt2{exe}', 'link', '-I', jar, '--manifest', HERE / 'ime_test/AndroidManifest.xml', '-o', work / 'k.apk', work / 'res.zip')
    import zipfile
    with zipfile.ZipFile(work / 'k.apk', 'a') as z: z.write(work / 'classes.dex', 'classes.dex')
    run(bt / f'zipalign{exe}', '-f', 4, work / 'k.apk', work / 'a.apk')
    run(java / f'java{exe}', '-jar', bt / 'lib/apksigner.jar', 'sign', '--ks', OUT / 'debug.keystore', '--ks-pass', 'pass:android', work / 'a.apk')
    for a in (apk, work / 'a.apk'): print(adb('install', '-r', a).strip().splitlines()[-1])


def check(what, got, want=True):
    ok = got == want
    print(('ok   ' if ok else 'FAIL ') + what + ('' if ok else f'\n       got  {got!r}\n       want {want!r}'), flush=True)
    if not ok: bad.append(what)


def do(*lines):
    """Make these calls; what the asking ones answered."""
    global count
    count += 1
    code = base64.b64encode('\n'.join('\t'.join(map(str, x)) if isinstance(x, tuple) else x for x in lines).encode()).decode()
    sh(f"am broadcast -a org.glon.imetest.DO -p org.glon.imetest --es n {count} --es do '{code}'")
    for _ in range(40):
        m = re.search(rf' {count} (\S*)\s*$', sh('logcat -d -s imetest'), re.M)
        if m: return base64.b64decode(m[1]).decode().splitlines()
        time.sleep(.1)
    return ['no answer']


def field(): return do(('wait', 250), 'text')[0]
def clear(): do(('menu', 0x0102001f), ('commit', ''))


FIELDS = dict(one=(120, 27), area=(120, 113), secret=(120, 197), fixed=(120, 236), digits=(120, 273))


def fields():
    d.PKG = 'nz.example.fields'
    log = start(clear=True)
    check('Glon Fields starts', 'not started' in log or 'FATAL' in log, False)
    tap(*FIELDS['one'], 1)
    check('one line: the keyboard is there, for corrected text', (keyboard(), do('heard')[0].split('|')[3]), (True, '8001'))
    do(('commit', 'hello world'))
    check('committed text', field(), 'hello world|11|11')
    check('the text around the cursor', do(('select', 6, 11), 'around'), ['hello |world|'])
    do(('commit', 'there'))
    check('a selection is replaced', field(), 'hello there|11|11')
    do(('select', 5, 5), ('commit', ','), ('select', 0, 0), ('commit', 'Oh, '))
    check('inserted in the middle and at the start', field(), 'Oh, hello, there|4|4')
    do(('delete', 4, 5), ('delete', 0, 2))
    check('deleted around the cursor', field(), 'there|0|0')
    clear()
    do(('compose', 't'), ('compose', 'te'), ('compose', 'teh'))
    check('composing is shown and reported', (field(), do('heard')[0].split('|')[1:3]), ('teh|3|3', ['3,3', '0,3']))
    do(('commit', 'the '), ('commit', 'cat '), ('region', 4, 7), ('compose', 'cart'), 'finish')
    check('a finished word is taken up again and corrected', (field(), do('heard')[0].split('|')[2]), ('the cart |8|8', '-1,-1'))
    clear()
    for s in ('n', 'ni', 'nih', 'niha', 'nihao'): do(('compose', s))
    do(('commit', '你好'), ('commit', '，'), ('compose', 'shi'), ('compose', 'shijie'), ('commit', '世界'))
    check('Pinyin: composed, then the characters chosen', field(), '你好，世界|5|5')
    do(('select', 2, 2), ('commit', ' ok 😀'))
    check('Chinese, English and an emoji mixed', field(), '你好 ok 😀，世界|8|8')
    do(('delete-points', 1, 0))
    check('one emoji is one character', field(), '你好 ok ，世界|6|6')
    do(('commit', '👨‍👩‍👧é'), ('key', 67))
    do(('key', 67))
    check('Backspace takes a family of emoji whole', field(), '你好 ok ，世界|6|6')
    do(('select', 0, 0), ('key', 112))
    check('Delete takes one Chinese character', field(), '好 ok ，世界|0|0')
    do(('key', 22), ('commit', 'X'))
    check('a cursor key, then text at once: in the right place', field(), '好X ok ，世界|2|2')
    before = do('heard')[0].split('|')[0]
    clear()
    do('begin', ('commit', 'a'), ('compose', 'b'), ('commit', 'c'), 'end')
    do(*[('commit', c) for c in 'the quick brown fox jumps over the lazy dog'])
    check('forty quick letters, none lost or doubled', field(), 'acthe quick brown fox jumps over the lazy dog|45|45')
    check('our own edits never restart the keyboard', do('heard')[0].split('|')[0], before)
    clear()
    do(('commit', 'copy 世界'), ('menu', 0x0102001f), ('menu', 0x01020021), ('select', 0, 0), ('menu', 0x01020022))
    check('copy and paste', field(), 'copy 世界copy 世界|7|7')
    do(('select', 0, 7), ('menu', 0x01020020))
    check('cut', field(), 'copy 世界|0|0')
    do(('menu', 0x01020022), ('commit', 'a\\nb'))
    check('a line end in one line becomes a space', field(), 'copy 世界a bcopy 世界|10|10')
    clear()
    do(('commit', '界' * 1400))
    check('no more than a field can hold: 1,300 characters of 3 bytes', do(('wait', 400), 'size'), ['1300'])
    clear()

    tap(*FIELDS['area'], 1)
    check('an area: several lines, capitals', do('heard')[0].split('|')[3], '2c001')
    do(('commit', 'one'), ('commit', '\\n'), ('compose', 'tw'), ('commit', 'two'), ('key', 66))
    do(('commit', '三'))
    check('lines', do(('wait', 250), ('select', 0, 9), 'around'), ['|one', 'two', '三|'])
    do(('select', 5, 5), ('delete', 2, 0), ('commit', '\\n'))
    check('a line joined and split', do(('wait', 250), 'around'), ['one', '|null|wo', '三'])

    tap(*FIELDS['secret'], 1)
    do(('commit', 'p世q'))
    check('a password: its kind, and only bullets', (do('heard')[0].split('|')[3], field()), ('81', '•••|3|3'))
    do(('key', 67), ('commit', '😀'), ('select', 0, 3), ('menu', 0x01020021))
    check('and edits count bullets', field(), '•••|0|3')
    tap(*FIELDS['fixed'], 1)
    check('a read-only field has no keyboard', keyboard(), False)
    tap(*FIELDS['digits'], 1)
    do(('compose', '1')); do(('compose', '12'))
    check('an application that empties the field while composing', field(), '|0|0')

    # fingers
    tap(*FIELDS['one'], 1)
    clear(); do(('commit', 'first second third'))
    tap(60, 27, .6)
    at = int(field().split('|')[1])
    check(f'a tap puts the cursor there ({at})', 3 <= at <= 9)
    sh('input tap %d %d; input tap %d %d' % (*px(75, 27), *px(75, 27))); time.sleep(.6)
    check('a double tap selects the word', do(('wait', 250), 'around')[0].split('|')[1], 'second')
    swipe(150, 27, 150, 27, 700, 1)
    check('so does a long press, further on', field().startswith('first second third|') and do('around')[0].split('|')[1] in ('third', 'second'))
    swipe(66, 27, 66, 27, 700, 1)
    check('or beside a word, that word', do('around')[0].split('|')[1] in ('first', 'second'))
    check('and it offers the menu', 'FloatingToolbar' in sh('dumpsys window') or 'Floating' in sh('dumpsys window windows'))
    do(('commit', '好'))
    check('no error', re.findall(r'.*(?:FATAL|gv-glon|uncaught|Exception).*', sh('logcat -d -s glon AndroidRuntime')), [])


def order():
    """Keys and text with nothing between them: each in its turn, every time."""
    d.PKG = 'nz.example.fields'
    start(clear=True)
    LEFT, RIGHT, DEL, ENTER, C = 21, 22, 67, 66, 31

    def often(what, field_, want, *steps, times=12):
        tap(*FIELDS[field_], 1)
        got = {}
        once = [('menu', 0x0102001f), ('commit', ''), *steps, ('wait', 250), ('select', 0, 0), 'around']
        for _ in range(times // 4):
            for g in '/'.join(do(*once * 4)).split('/|null|'):
                g = '|null|' + g.removeprefix('|null|')
                got[g] = got.get(g, 0) + 1
        check(f'{what}, {times} times', got, {f'|null|{want}': times})
    often('arrows, Backspace and text', 'one', 'aYbZ', ('commit', 'ab'), ('key', LEFT), ('commit', 'X'), ('key', DEL),
          ('commit', 'Y'), ('key', RIGHT), ('commit', 'Z'))
    often('a letter as a key, and text', 'one', '1c2c3', ('commit', '1'), ('key', C), ('commit', '2'), ('key', C), ('commit', '3'))
    often('the same inside one batch', 'one', 'aYb', 'begin', ('commit', 'ab'), ('key', LEFT), ('commit', 'XX'), ('key', DEL),
          ('key', DEL), ('commit', 'Y'), 'end')
    often('Chinese being composed, Backspace, text', 'one', '你们', ('compose', '你好'), 'finish', ('key', DEL), ('commit', '们'))
    often('Enter in an area, and text', 'area', 'one/two', ('commit', 'one'), ('key', ENTER), ('commit', 'two'))
    check('no error', re.findall(r'.*(?:FATAL|gv-glon|uncaught|Exception).*', sh('logcat -d -s glon AndroidRuntime')), [])


def notes():
    d.PKG = 'nz.example.notes'
    start(clear=True)

    def new(): tap(92, 352, 1.2)
    def keep(): tap(92, 112, 1); return file(F)
    new()
    for s in ('ni', 'nihao'): do(('compose', s))
    do(('commit', '你好，世界'))
    check('Notes: 你好，世界 is saved', keep(), '你好，世界\n')
    new(); do(('commit', 'Tea 茶 🍵 and 咖啡 ☕'))
    check('and mixed text', keep(), '你好，世界\nTea 茶 🍵 and 咖啡 ☕\n')
    sh(f'am force-stop {d.PKG}'); start()
    tap(150, 97, .6); tap(256, 352, 1.2)
    check('reopened after a restart, unchanged', field(), '你好，世界|5|5')
    do(('select', 3, 5), ('compose', 'pengyou'), ('commit', '朋友'))
    check('and corrected in the middle, once', keep(), '你好，朋友\nTea 茶 🍵 and 咖啡 ☕\n')

    new(); do(('commit', 'half ')); do(('compose', 'wor'))
    sh('settings put system accelerometer_rotation 0; settings put system user_rotation 1'); time.sleep(2)
    check('turning the screen keeps text being composed', field(), 'half wor|8|8')
    do(('compose', 'word'), 'finish')
    sh('settings put system user_rotation 0'); time.sleep(2)
    got = field()
    check('typing goes on in landscape and back', got in ('half word|9|9', 'half worword|12|12') and got, 'half word|9|9')
    key('KEYCODE_HOME', wait=1); sh(f'am start -n {d.PKG}/org.glon.view.GlonActivity'); time.sleep(1.5)
    if not keyboard(): tap(200, 58, 1)
    do(('commit', '!'))
    check('and after another application', field(), 'half word!|10|10')
    key('KEYCODE_BACK', wait=1)
    check('Back closes the keyboard first', (keyboard(), file(F).count('\n')), (False, 2))
    tap(200, 58, 1)
    check('a tap in the field opens it again', keyboard())
    do('action'); time.sleep(.6)
    check('its Done key is the field\'s Enter: kept', file(F).splitlines()[-1], 'half word!')
    check('and the keyboard goes with the field', keyboard(), False)
    check('no error', re.findall(r'.*(?:FATAL|gv-glon|uncaught|Exception).*', sh('logcat -d -s glon AndroidRuntime')), [])


if '--install' in sys.argv: install(); sys.exit()
sh(f'settings put secure show_ime_with_hard_keyboard 1; ime enable {IME}; ime set {IME}')
try:
    for f in ([globals()[a] for a in sys.argv[1:]] or [fields, order, notes]): f()
finally:
    sh(f'settings put system user_rotation 0; ime set {GBOARD}')
sys.exit(f'{len(bad)} failed: {bad}' if bad else None)
