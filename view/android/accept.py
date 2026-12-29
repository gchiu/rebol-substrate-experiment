#!/usr/bin/env python3
"""INTENT-ANDROID-1 acceptance on a device or emulator (1080x2400, 420 dpi).

    python view/android/accept.py [tasks|members|landscape ...]

Installs nothing; clears the test package's own data. Checks read the files
the applications saved, Android's own state, and the screen's pixels.
"""
import sys
from device import *
from PIL import Image

T, M = 'view/data/tasks.tsv', 'view/data/members.tsv'
bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{more}]' if more and not ok else ''))
    if not ok: bad.append(what)


def differ(a, b, box=None):
    """share of pixels that differ, below the status bar"""
    from PIL import ImageChops
    x, y = (Image.open(p).convert('L') for p in (a, b))
    if x.size != y.size: return 1
    box = box or (0, TOP, x.size[0], x.size[1] - 70)
    h = ImageChops.difference(x.crop(box), y.crop(box)).histogram()
    return sum(h[24:]) / sum(h)


def clean(): 
    log = sh('logcat -d -s glon AndroidRuntime libc DEBUG')
    return not re.search(r'FATAL|not started|gv-glon|uncaught|signal|Exception', log), log[-400:]


def tasks():
    check('starts', 'dp: files' in start('tasks', clear=True))
    check('no keyboard before a touch', not keyboard())
    tap(150, 80, 1.2)
    check('a tap in the field shows the keyboard', keyboard())
    # the on-screen keys themselves (Gboard, this screen size): h i j, delete
    for x, y in ((645, 1892), (808, 1752), (752, 1892), (995, 2034)): sh(f'input tap {x} {y}'); time.sleep(.25)
    tap(356, 80, 1)
    check('on-screen keys, delete, Add', file(T) == '0\thi\n', repr(file(T)))
    for i in range(2, 16): text(f'Task {i}', 0); key('KEYCODE_ENTER', wait=0)
    time.sleep(1.5)
    lines = file(T).splitlines()
    check('15 tasks, in order', lines == ['0\thi'] + [f'0\tTask {i}' for i in range(2, 16)], str(lines))
    key('KEYCODE_BACK', wait=1)
    check('Back hides the keyboard', not keyboard())
    a = shot('t-before'); swipe(180, 330, 180, 150); b = shot('t-after')
    check('a drag scrolls the table', differ(a, b, (40, 420, 990, 1000)) > .01, str(differ(a, b, (40, 420, 990, 1000))))
    check('and changes nothing', file(T).splitlines() == lines)
    tap(150, 300, .6); tap(100, 390, 1)
    done = [i for i, l in enumerate(file(T).splitlines()) if l[0] == '1']
    check('select and Done marks one task', len(done) == 1 and done[0] > 5, str(done))
    # press on Delete, slide off it: nothing may happen; then a real tap
    before = file(T); swipe(260, 390, 260, 600, 700)
    check('sliding off a button cancels it', file(T) == before)
    tap(260, 390, 1); left = file(T).splitlines()
    check('Delete removes that task', len(left) == 14 and not any(l[0] == '1' for l in left), str(left))
    pid = sh(f'pidof {PKG}').strip()
    key('KEYCODE_HOME', wait=1); sh(f'am start -n {PKG}/org.glon.view.GlonActivity'); time.sleep(1.2)
    check('leaving and coming back keeps the session', sh(f'pidof {PKG}').strip() == pid)
    start('tasks'); shot('t-restart')
    tap(150, 156, .6); tap(100, 390, 1)          # the second row
    after = file(T).splitlines()
    check('saved tasks survive the end of the process', len(after) == 14 and [i for i, l in enumerate(after) if l[0] == '1'] == [1], str(after))
    check('no errors in the log', *clean())


def members():
    start('members', clear=True); time.sleep(2)
    # INTENT-FOLD-1: the list and the details under it, not beside it
    a = shot('m-left'); swipe(300, 570, 60, 570); swipe(300, 570, 60, 570)
    check('a wide application fits the width: nothing scrolls sideways', differ(a, shot('m-fits')) < .001)
    swipe(300, 400, 100, 400); swipe(300, 400, 100, 400); b = shot('m-right')
    check('the wide table slides', differ(a, b, (70, 530, 970, 1500)) > .03)
    check('and nothing else does', differ(a, b, (0, 1540, 1080, 2300)) < .001)
    swipe(100, 400, 340, 400); swipe(100, 400, 340, 400); swipe(100, 400, 340, 400)
    check('and back', differ(a, shot('m-back')) < .001)
    tap(180, 85, 1); text('fong s', 3); c = shot('m-search')
    check('search narrows the list', differ(a, c, (70, 530, 970, 1500)) > .02)
    key('KEYCODE_BACK', wait=1)
    tap(150, 202, 1.2); shot('m-select')
    check('no errors in the log', *clean())


def landscape():
    global TOP
    sh('settings put system accelerometer_rotation 0')
    try:
        start('forms', clear=True); p = shot('l-portrait')
        sh('settings put system user_rotation 1'); time.sleep(2.5); q = shot('l-landscape')
        check('rotates', Image.open(q).size == (2400, 1080))
        # Notes, in the lower half: the keyboard must not hide the caret
        sh('input tap 700 560'); time.sleep(2.5); r = shot('l-keyboard')
        check('keyboard in landscape', keyboard())
        text('hello', 1); shot('l-typed')
        key('KEYCODE_BACK', wait=1)
        sh('settings put system user_rotation 0'); time.sleep(2.5); s = shot('l-back')
        check('typed text is still there after rotating back', .0005 < differ(p, s) < .1, str(differ(p, s)))
        check('no errors in the log', *clean())
    finally:
        sh('settings put system user_rotation 0')


sh(f'ime set {GBOARD}')      # an interrupted accept_ime.py leaves its own
for name in sys.argv[1:] or ['tasks', 'members', 'landscape']:
    print(f'-- {name}'); globals()[name]()
print('FAILED: ' + ', '.join(bad) if bad else 'all passed')
sys.exit(bool(bad))
