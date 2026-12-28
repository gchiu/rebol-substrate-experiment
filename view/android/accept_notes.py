#!/usr/bin/env python3
"""GL-ANDROID-3 on an emulator (1080x2400, 420 dpi, gestures): several sources, and Back.

Clears the data of nz.example.notes, which must be installed (build.py --package notes).
"""
import sys
import device as d
from device import *

d.PKG = 'nz.example.notes'
F, NEW, OPEN, ROW1 = 'view/data/notes.txt', (92, 352), (256, 352), (150, 97)
bad = []


def check(what, ok, more=''):
    print(('ok   ' if ok else 'FAIL ') + what + (f'  [{more}]' if more and not ok else ''), flush=True)
    if not ok: bad.append(what)


def ours(): return d.PKG in sh('dumpsys activity activities | grep -m1 topResumedActivity')


def back(wait=1): key('KEYCODE_BACK', wait=wait)


def edge(): sh('input swipe 2 1300 600 1300 200'); time.sleep(1.2)


def again(): sh(f'am start -n {d.PKG}/org.glon.view.GlonActivity'); time.sleep(1.2)


log = start(clear=True)
check('three sources start as one application', 'notes_store.glon,app/notes_edit.glon,app/notes.glon' in log and 'not started' not in log, log[-300:])
tap(*NEW, 1.5)
check('the second screen has the keyboard', keyboard())
text('Milk', 1)
back()
check('Back first closes the keyboard', not keyboard() and ours() and file(F) == '', repr(file(F)))
back()
check('then it is the application\'s: the note is kept', ours() and file(F) == 'Milk\n', repr(file(F)))
tap(*NEW, 1.5); text('Tea', 1); back(); edge()
check('the edge gesture does the same', ours() and file(F) == 'Milk\nTea\n', repr(file(F)))
back()
check('on the first screen Back leaves', not ours())
again()
check('and the application comes back', ours())
tap(*ROW1, .8); tap(*OPEN, 1.5); text('y', 1); back()
sh('settings put system accelerometer_rotation 0; settings put system user_rotation 1'); time.sleep(2)
back()
check('Back works after turning the screen', ours() and file(F) in ('Milky\nTea\n', 'yMilk\nTea\n'), repr(file(F)))
sh('settings put system user_rotation 0'); time.sleep(2)
tap(*NEW, 1.5); text('Bread', .8); back()
key('KEYCODE_HOME', wait=1); again()
if keyboard(): back()        # Android opens it again for the field with the caret
back()
check('and after Home', ours() and file(F).endswith('Tea\nBread\n'), repr(file(F)))
tap(*NEW, 1.5); back()
sh('input keyevent KEYCODE_BACK KEYCODE_BACK'); time.sleep(1.5)
check('two quick Backs return once and then leave, or are taken once', file(F).count('\n') == 3, repr(file(F)))
check('no error', not re.search(r'FATAL|gv-glon|uncaught|Exception', sh('logcat -d -s glon AndroidRuntime')), sh('logcat -d -s glon AndroidRuntime')[-400:])
sys.exit(f'{len(bad)} failed: {bad}' if bad else None)
