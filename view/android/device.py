"""Drive the installed package through adb, as a finger would. Positions are dp."""
import os, re, subprocess, time
from pathlib import Path
ADB = Path(os.environ.get('ANDROID_HOME') or Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk') / 'platform-tools/adb'
PKG = os.environ.get('GLON_PKG', 'org.glon.view')


# These tests clear data and change settings: an emulator only, never a phone
# that happens to be connected as well
SERIAL = os.environ.get('ANDROID_SERIAL', 'emulator-5554')
if not SERIAL.startswith('emulator-'): raise SystemExit(f'{SERIAL} is not an emulator: these tests are not for a person\'s device')


def adb(*a, raw=False):
    r = subprocess.run([str(ADB), '-s', SERIAL, *map(str, a)], capture_output=True, timeout=60)
    return r.stdout if raw else r.stdout.decode('utf-8', 'replace').replace('\r', '')


def sh(cmd): return adb('shell', cmd)


DENSITY = int(re.findall(r'\d+', sh('wm density'))[-1]) / 160


def start(app=None, clear=False):
    if clear: sh(f'pm clear {PKG}')
    sh(f'am force-stop {PKG}; logcat -c')
    sh(f'am start -W -n {PKG}/org.glon.view.GlonActivity' + (f' --es app {app}' if app else ''))
    for _ in range(60):
        log = sh('logcat -d -s glon AndroidRuntime')
        if ' dp: files' in log or 'not started' in log: break
        time.sleep(.25)
    time.sleep(1)
    return log


# y is measured from the application's top edge: the status bar is above it
def top():
    m = re.search(r'statusBars[^\n]*?frame=\[0,0\]\[\d+,(\d+)\]', sh('dumpsys window | grep -i "type=statusBars"'))
    return int(m[1]) if m else 0


def px(x, y): return round(x * DENSITY), round(y * DENSITY) + TOP


def tap(x, y, wait=.5): sh('input tap %d %d' % px(x, y)); time.sleep(wait)


def swipe(x0, y0, x1, y1, ms=300, wait=.8): sh('input swipe %d %d %d %d %d' % (*px(x0, y0), *px(x1, y1), ms)); time.sleep(wait)


def text(s, wait=.5): sh("input text '%s'" % s.replace(' ', '%s')); time.sleep(wait)


def key(*k, wait=.4): sh('input keyevent ' + ' '.join(k)); time.sleep(wait)


def file(name): return sh(f'run-as {PKG} cat files/glon/{name} 2>/dev/null')


def keyboard(): return 'mInputShown=true' in sh('dumpsys input_method')


def shot(name):
    p = Path(__file__).resolve().parent.parent / 'build/android/shots' / f'{name}.png'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(adb('exec-out', 'screencap', '-p', raw=True))
    return p


GBOARD = 'com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME'     # the keyboard whose keys accept.py presses
TOP = top()
