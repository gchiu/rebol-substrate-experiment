#!/usr/bin/env python3
"""GL-ANDROID-1 acceptance: the four services on an emulator (1080x2400, 420 dpi).

    GLON_PKG=org.glon.services python view/android/accept_services.py [clipboard|share|photo|permission|approximate|precise|settle|failures|gps|interrupt|killed ...]

Installs nothing. Clears the test package's data, adds one picture to the
emulator's gallery and gives it a made-up location: for an emulator only.
"""
import os
import sys
os.environ['GLON_PKG'] = 'org.glon.services'
from device import *
from PIL import Image, ImageChops

COPY, PASTE, SHARE = (141, 407), (372, 407), (674, 407)
PICK, SHARE_PHOTO = (241, 507), (657, 507)
ROUGHLY, PRECISELY, STOP = (169, 1215), (484, 1215), (771, 1215)
NOTE_BOX, PHOTO_BOX = (45, 206, 1030, 340), (100, 570, 660, 980)
COARSE, FINE = 'android.permission.ACCESS_COARSE_LOCATION', 'android.permission.ACCESS_FINE_LOCATION'
bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{more}]' if more and not ok else ''), flush=True)
    if not ok: bad.append(what)


def press(at, wait=.6): sh('input tap %d %d' % at); time.sleep(wait)


def said():
    """(number, status) of each ended request; location/status looks for nothing and is left out"""
    return re.findall(r'service (\d+) (?!location status)[a-z-]+ [a-z]+: (\w+)', sh('logcat -d -s glon'))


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
    im = Image.new('RGB', (3000, 2000), (200, 30, 40)); im.paste((30, 60, 200), (0, 0, 1500, 2000)); exif = im.getexif(); exif[0x010F] = 'Glon test camera'
    exif.get_ifd(0x8825).update({1: 'S', 2: (41.0, 17.0, 11.0), 3: 'E', 4: (174.0, 46.0, 34.0)}); im.save(p, quality=90, exif=exif)
    assert Image.open(p).getexif().get_ifd(0x8825), 'the test photo has no place'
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
    press((900, 300), 1.2); text('XYZ', .5); key('KEYCODE_BACK', wait=1)
    b = shot('sv-typed'); check('the note was changed', differ(a, b, NOTE_BOX) > .0005)
    press(PASTE); check('paste', answered(2) == 'ok')
    press((900, 2100), .5); c = shot('sv-pasted')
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
    e = Image.open(p).getexif(); check('without its place, camera or anything else', not dict(e) and not e.get_ifd(0x8825) and b'Glon test camera' not in r, str(dict(e)))
    check('no larger than a screen needs', max(Image.open(p).size) == 1600, str(Image.open(p).size))
    press(SHARE_PHOTO); check('it can be shared', on_top('(?i)chooser|resolver') and answered(3) == 'ok'); time.sleep(5); shot('sv-share-photo')
    key('KEYCODE_BACK', wait=1)
    press(PICK, 1.5); choose(); check('a second photo', answered(4) == 'ok'); time.sleep(.8)
    files = sh(f'run-as {PKG} ls files/glon/view/data/received'); check('replaces the first', files.count('photo-') == 1 and n not in files, files)
    check('the shared address is closed to others', 'Permission Denial' in sh(f'content read --uri content://{PKG}.shared/view/images/landscape.jpg 2>&1')
          or 'not exported' in sh(f'content read --uri content://{PKG}.shared/view/images/landscape.jpg 2>&1'))
    check('no errors in the log', *clean())


MOCK = ('fused', 'network', 'gps')


def mock(on=MOCK):
    """sources under this test's control, new ones: they remember nothing. on: those that are switched on"""
    # switching location off is what makes Android forget
    sh('appops set 2000 android:mock_location allow; cmd location set-location-enabled false; sleep .3; cmd location set-location-enabled true')
    sh('; '.join(f'cmd location providers remove-test-provider {p}; cmd location providers add-test-provider {p}; '
                 f'cmd location providers set-test-provider-enabled {p} {str(p in on).lower()}' for p in MOCK))
    own_window()


def own_window():
    """close what Play services says about location being off"""
    time.sleep(.6)
    for _ in range(3):
        if re.search(r'mCurrentFocus=.*(org.glon.services|launcher|null)', sh('dumpsys window | grep mCurrentFocus')): return
        key('KEYCODE_BACK', wait=.6)


def unmock(): sh('; '.join(f'cmd location providers remove-test-provider {p}' for p in MOCK))


def fix(source, metres=20): sh(f'cmd location providers set-test-provider-location {source} --location -41.286500,174.776200 --accuracy {metres}')


def how():
    """what the last location was, without the place"""
    a = re.findall(r'location: (from .*)', sh('logcat -d -s glon'))
    return a[-1].strip() if a else ''


def allow(level):
    sh(f'pm revoke {PKG} {FINE}; pm revoke {PKG} {COARSE}')
    if level: sh(f'pm grant {PKG} {COARSE}')
    if level == 'precise': sh(f'pm grant {PKG} {FINE}')


def permission():
    sh(f'pm clear {PKG}; pm reset-permissions {PKG}'); mock()
    try:
        start('services', clear=True)
        press(ROUGHLY); check('the permission is asked for only now', on_top('(?i)permission')); time.sleep(.5); shot('sv-permission')
        press(find('(?i)deny_button|don.t allow') or (1, 1)); check('no: denied', answered(1) == 'denied'); time.sleep(.5); shot('sv-denied')
        press(ROUGHLY); press(find('(?i)allow_foreground|while using') or (1, 1), .4); fix('fused')
        check('approximate allowed: found', answered(2) == 'ok' and ', approximate,' in how(), how())
        # precise is asked for again; keeping approximate is an answer too
        mock(); press(PRECISELY); check('precise is another question', on_top('(?i)permission')); time.sleep(.5); shot('sv-permission-precise')
        press(find('(?i)no_upgrade|keep approx|deny_button|don.t allow') or (1, 1), .4); fix('fused')
        check('kept approximate: an approximate location, and it says so', answered(3) == 'ok' and ', approximate,' in how(), how())
        check('no errors in the log', *clean())
    finally:
        unmock()


def approximate():
    start('services', clear=True); allow('approximate'); mock()
    try:
        start('services'); press(ROUGHLY, 1); fix('fused'); check('found', answered(1) == 'ok', how()); time.sleep(33)
        # GL-ANDROID-1.1: here the first version always timed out
        t = time.time(); press(ROUGHLY, .3); got = answered(2, 5); time.sleep(.5); shot('sv-remembered')
        check('33 s later: the remembered one, with its age', got == 'ok' and time.time() - t < 6 and 'remembered' in how() and int(re.search(r'(\d+) s old', how())[1]) >= 33, how())
        mock(('gps',)); press(ROUGHLY, 1); fix('gps'); check('only GPS is on: found by GPS', answered(3) == 'ok' and how().startswith('from gps'), how())
        check('no errors in the log', *clean())
    finally:
        unmock()


def precise():
    start('services', clear=True); allow('precise'); mock()
    try:
        start('services'); press(PRECISELY, 1); fix('gps', 12); check('found', answered(1) == 'ok' and 'precise, 12 m' in how(), how()); time.sleep(.5); shot('sv-precise')
        mock(); press(PRECISELY, .6); fix('network', 100); time.sleep(2.2); shot('sv-waiting')
        check('a rough one is not the end', len(said()) == 1); fix('gps', 15)
        check('a better one is', answered(2) == 'ok' and '15 m' in how(), how())
        mock(); fix('fused', 100); t = time.time(); press(PRECISELY, 1); check('a rough remembered one is not enough', len(said()) == 2)
        fix('network', 900); time.sleep(1.5); press(STOP, .8); shot('sv-stopped-best')
        check('stopped: no answer from Android, the best so far stays on the screen', [x[1] for x in said()] == ['ok', 'ok', 'stopped'], str(said()))
        check('no errors in the log', *clean())
    finally:
        unmock()


def settle():
    start('services', clear=True); allow('precise'); mock()
    try:
        start('services'); t = time.time(); press(PRECISELY, .6); fix('fused', 100); time.sleep(1); fix('network', 900); got = answered(1, 68); time.sleep(.5); shot('sv-rough')
        check('only rough ones in 60 s: the best of them', got == 'ok' and '100 m' in how() and 58 < time.time() - t < 66, f'{how()} {time.time() - t:.0f} s')
        check('no errors in the log', *clean())
    finally:
        unmock()


def gps():
    """the emulator's own GPS, no test source: satellites and all, but still a made-up place"""
    unmock(); start('services', clear=True); allow('precise')
    sh('cmd location set-location-enabled false; sleep .3; cmd location set-location-enabled true'); own_window()
    start('services'); press(PRECISELY, 1); adb('emu', 'geo', 'fix', '174.7762', '-41.2865')
    check("the emulator's GPS answers", answered(1, 30) == 'ok' and 'precise' in how(), how()); time.sleep(.5); shot('sv-gps')
    check('no errors in the log', *clean())


def failures():
    start('services', clear=True); allow('precise'); mock()
    try:
        start('services'); press(PRECISELY, 1.5); press(STOP, .8); shot('sv-stopped')
        check('stopped', 'location-precise trace: stopped' in sh('logcat -d -s glon'))
        n = len(said()); fix('gps'); fix('fused'); time.sleep(1); check('a late location changes nothing', len(said()) == n)
        sh('cmd location set-location-enabled false'); time.sleep(.5); own_window(); press(ROUGHLY)
        check('location switched off: unavailable', answered(n + 1) == 'unavailable'); shot('sv-off')
        mock(()); time.sleep(.5); press(ROUGHLY); check('no source on: unavailable', answered(n + 2) == 'unavailable'); time.sleep(.4); shot('sv-no-source')
        mock(('gps',)); time.sleep(.3); press(PRECISELY, 1); sh('cmd location providers set-test-provider-enabled gps false')
        check('the last source goes off meanwhile: unavailable', answered(n + 3) == 'unavailable')
        mock(); t = time.time(); press(ROUGHLY); got = answered(n + 4, 26); time.sleep(.5); shot('sv-timeout')
        check('nothing within 20 s: timeout', got == 'timeout' and 17 < time.time() - t < 25, f'{got} {time.time() - t:.0f} s')
        check('no errors in the log', *clean())
    finally:
        unmock(); sh('cmd location set-location-enabled true')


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



for name in sys.argv[1:] or ['clipboard', 'share', 'photo', 'permission', 'approximate', 'precise', 'settle', 'failures', 'gps', 'interrupt', 'killed']:
    print(f'-- {name}'); globals()[name]()
print('FAILED: ' + ', '.join(bad) if bad else 'all passed')
sys.exit(bool(bad))
