#!/usr/bin/env python3
"""GL-ANDROID-1 acceptance: the four services on an emulator (1080x2400, 420 dpi).

    GLON_PKG=org.glon.services python view/android/accept_services.py [clipboard|share|photo|location|interrupt|killed ...]

Installs nothing. Clears the test package's data, adds one picture to the
emulator's gallery and gives it a made-up location: for an emulator only.
"""
import os
import sys
os.environ['GLON_PKG'] = 'org.glon.services'
from device import *
from PIL import Image, ImageChops

COPY, PASTE, SHARE = (141, 465), (372, 465), (674, 465)
PICK, SHARE_PHOTO, WHERE = (241, 565), (657, 565), (241, 1263)
NOTE_BOX, PHOTO_BOX = (45, 206, 1030, 398), (40, 636, 925, 1190)
COARSE = 'android.permission.ACCESS_COARSE_LOCATION'
bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{more}]' if more and not ok else ''), flush=True)
    if not ok: bad.append(what)


def press(at, wait=.6): sh('input tap %d %d' % at); time.sleep(wait)


def said(): return re.findall(r'service (\d+): (\w+)', sh('logcat -d -s glon'))


def answered(n, seconds=6):
    """the status of the n-th answer since the start, once it is there"""
    end = time.time() + seconds
    while time.time() < end:
        a = said()
        if len(a) >= n: return a[n - 1][1]
        time.sleep(.2)
    return None


def front(): return sh('dumpsys activity activities | grep -m1 topResumedActivity')


def on_top(want, seconds=6):
    end = time.time() + seconds
    while time.time() < end:
        if re.search(want, front()): return True
        time.sleep(.2)
    return False


def find(pattern, seconds=8):
    """the middle of the first thing on the screen whose text, name or id matches"""
    end = time.time() + seconds
    while time.time() < end:
        x = adb('exec-out', 'uiautomator', 'dump', '/dev/tty')
        for node in re.findall(r'<node [^>]*>', x):
            if re.search(pattern, ' '.join(re.findall(r'(?:text|content-desc|resource-id)="([^"]*)"', node))):
                a, b, c, d = map(int, re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node).groups())
                return (a + c) // 2, (b + d) // 2
    return None


def differ(a, b, box):
    x, y = (Image.open(p).convert('L').crop(box) for p in (a, b))
    h = ImageChops.difference(x, y).histogram()
    return sum(h[24:]) / sum(h)


def clean():
    log = sh('logcat -d -s glon AndroidRuntime libc DEBUG')
    return not re.search(r'FATAL|not started|gv-glon|uncaught|signal|Exception', log), log[-400:]


def back_to_app(): return on_top('org.glon.services')


def picture():
    p = Path(__file__).resolve().parent.parent / 'build/android/shots/test-photo.jpg'
    im = Image.new('RGB', (3000, 2000), (200, 30, 40)); im.paste((30, 60, 200), (0, 0, 1500, 2000)); im.save(p, quality=90)
    adb('push', p, '/sdcard/Pictures/glon-test.jpg')
    sh('content call --uri content://media --method scan_volume --arg external_primary'); time.sleep(1.5)


def choose():
    at = find(r'(?i)photo taken|taken on|media item|glon-test')
    if at: press(at, .8)
    # some versions ask once more
    if not back_to_app():
        at = find(r'(?i)^(done|add|select)\b', 2)
        if at: press(at, .8)
    return at


def clipboard():
    start('services', clear=True); a = shot('sv-1')
    press(COPY); check('copy', answered(1) == 'ok')
    press((900, 350), 1.2); text('XYZ', .5); key('KEYCODE_BACK', wait=1)
    b = shot('sv-typed'); check('the note was changed', differ(a, b, NOTE_BOX) > .0005)
    press(PASTE); check('paste', answered(2) == 'ok')
    press((900, 1700), .5); c = shot('sv-pasted')
    check('the Chinese text came back as it was', differ(a, c, NOTE_BOX) < .004, str(differ(a, c, NOTE_BOX)))
    check('no errors in the log', *clean())


def share():
    start('services', clear=True)
    press(SHARE); check('the share list opens', on_top('(?i)chooser|resolver')); time.sleep(1); shot('sv-share-text')
    check('and the application hears ok', answered(1) == 'ok')
    key('KEYCODE_BACK', wait=1); check('back in the application', back_to_app())
    press(SHARE_PHOTO); check('a disabled button asks for nothing', len(said()) == 1)
    check('no errors in the log', *clean())


def photo():
    picture(); start('services', clear=True); a = shot('sv-1')
    press(PICK); check('the photo picker opens', on_top('(?i)photopicker|mediaprovider|documentsui')); time.sleep(1)
    key('KEYCODE_BACK', wait=1)
    if not back_to_app(): key('KEYCODE_BACK', wait=1)
    check('closing it: cancelled', answered(1) == 'cancelled')
    press(PICK, 1.5); at = choose(); check('a photo is chosen', answered(2) == 'ok', f'{at} {front()}')
    time.sleep(1); b = shot('sv-photo'); check('and shown', differ(a, b, PHOTO_BOX) > .3, str(differ(a, b, PHOTO_BOX)))
    files = sh(f'run-as {PKG} ls -l files/glon/view/data/received'); check('one copy is kept', files.count('photo-') == 1, files)
    n = files.split('photo-')[-1].split('.')[0]
    r = adb('exec-out', 'run-as', PKG, 'cat', f'files/glon/view/data/received/photo-{n}.jpg', raw=True)
    p = Path(shot('sv-photo')).with_name('sv-received.jpg'); p.write_bytes(r)
    check('no larger than a screen needs', max(Image.open(p).size) == 1600, str(Image.open(p).size))
    press(SHARE_PHOTO); check('it can be shared', on_top('(?i)chooser|resolver') and answered(3) == 'ok'); time.sleep(5); shot('sv-share-photo')
    key('KEYCODE_BACK', wait=1)
    press(PICK, 1.5); choose(); check('a second photo', answered(4) == 'ok'); time.sleep(.8)
    files = sh(f'run-as {PKG} ls files/glon/view/data/received'); check('replaces the first', files.count('photo-') == 1 and n not in files, files)
    check('the shared address is closed to others', 'Permission Denial' in sh(f'content read --uri content://{PKG}.shared/view/images/landscape.jpg 2>&1')
          or 'not exported' in sh(f'content read --uri content://{PKG}.shared/view/images/landscape.jpg 2>&1'))
    check('no errors in the log', *clean())


def test_provider(on):
    if on:
        sh('appops set 2000 android:mock_location allow'); sh('cmd location set-location-enabled true')
        for p in ('fused', 'network'): sh(f'cmd location providers add-test-provider {p}; cmd location providers set-test-provider-enabled {p} true')
    else:
        for p in ('fused', 'network'): sh(f'cmd location providers remove-test-provider {p}')


def location():
    sh(f'pm clear {PKG}; pm reset-permissions {PKG}'); test_provider(True)
    try:
        start('services', clear=True)
        press(WHERE); check('the permission is asked for only now', on_top('(?i)permission')); time.sleep(.5); shot('sv-permission')
        at = find('(?i)deny_button|don.t allow'); press(at or (1, 1)); check('no: denied', answered(1) == 'denied')
        press(WHERE); at = find('(?i)allow_foreground|while using'); press(at or (1, 1), .3)
        for _ in range(3):
            sh('for p in fused network; do cmd location providers set-test-provider-location $p --location -41.286500,174.776200 --accuracy 1500; done'); time.sleep(.3)
        check('yes: a location', answered(2) == 'ok'); time.sleep(.5); shot('sv-location')
        # Android gives a fix of the last 30 s at once: without one, it has to wait
        test_provider(False); test_provider(True)
        t = time.time(); press(WHERE, .8); press(WHERE); check('stopped by the application', len(said()) == 2 and time.time() - t < 6); shot('sv-stopped')
        sh('cmd location set-location-enabled false'); time.sleep(.5)
        press(WHERE); check('location switched off: unavailable', answered(3) == 'unavailable')
        sh('cmd location set-location-enabled true'); time.sleep(.5)
        t = time.time(); press(WHERE); press((900, 1700), 0)
        got = answered(4, 26); check('nothing within 20 s: timeout', got == 'timeout' and 17 < time.time() - t < 25, f'{got} {time.time() - t:.0f} s'); shot('sv-timeout')
        check('no errors in the log', *clean())
    finally:
        test_provider(False)


def interrupt():
    picture()
    sh('settings put system accelerometer_rotation 0')
    try:
        start('services', clear=True); pid = sh(f'pidof {PKG}')
        press(PICK, 1.5); sh('settings put system user_rotation 1'); time.sleep(2)
        sh('settings put system user_rotation 0'); time.sleep(2); choose()
        check('a photo chosen after turning the picker twice', answered(1) == 'ok')
        # Android removes the activity behind the picker; the process and its request stay
        sh('settings put global always_finish_activities 1')
        press(PICK, 1.5); choose(); check('chosen for a removed activity', answered(2) == 'ok', front())
        time.sleep(1); shot('sv-recreated'); check('in the same process', sh(f'pidof {PKG}') == pid)
        sh('settings put global always_finish_activities 0')
        # leaving for the home screen while a request is open
        press(PICK, 1.5); key('KEYCODE_HOME', wait=1); sh(f'am start -n {PKG}/org.glon.view.GlonActivity'); time.sleep(1.5)
        if not re.search('GlonActivity', front()): key('KEYCODE_BACK', wait=1)
        if not re.search('GlonActivity', front()): key('KEYCODE_BACK', wait=1)
        check('home and back: ended once', answered(3) == 'cancelled' and len(said()) == 3, str(said()))
        # the application's task is thrown away and begun anew, in the same process
        press(PICK, 1.5); sh(f'am start -f 0x10008000 -n {PKG}/org.glon.view.GlonActivity'); time.sleep(2)
        check('a new screen: the old request ends', answered(4) == 'cancelled' and sh(f'pidof {PKG}') == pid, str(said()))
        press(PICK, 1.5); choose(); check('and a photo can be chosen again', answered(5) == 'ok', str(said()))
        check('no errors in the log', *clean())
    finally:
        sh('settings put global always_finish_activities 0; settings put system user_rotation 0')


def killed():
    picture(); start('services', clear=True); pid = sh(f'pidof {PKG}')
    # the process ends while the picker is open: a fresh start, nothing left over
    press(PICK, 1.5); sh(f'run-as {PKG} kill -9 {pid.strip()}'); time.sleep(1); n = len(said()); at = choose()
    if not back_to_app(): sh(f'am start -n {PKG}/org.glon.view.GlonActivity')
    time.sleep(4); shot('sv-killed')
    check('the process ends meanwhile: a clean start, the late photo is dropped', back_to_app() and len(said()) == n and sh(f'pidof {PKG}') not in ('', pid), str(said()))
    press(COPY); check('and it works', len(said()) == n + 1)
    check('no errors in the log', *clean())



for name in sys.argv[1:] or ['clipboard', 'share', 'photo', 'location', 'interrupt', 'killed']:
    print(f'-- {name}'); globals()[name]()
print('FAILED: ' + ', '.join(bad) if bad else 'all passed')
sys.exit(bool(bad))
