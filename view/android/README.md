# INTENT-ANDROID-1: Glon Intent on Android

Status: 28 December 2026, experimental. The Intent library and the existing
Intent applications run on Android **unchanged**.

```text
Intent, VID, View words        the same Glon sources as on a desktop
gv_view, gv_table, gv_glon_host the same C
gv_backend_android.c           new: View's backend and the engine calls (JNI)
Engine.java                    new: the one Glon thread; draws with Android's Canvas
GlonView.java                  new: fingers, keys, frames
TextInput.java                 new: the system's keyboard on Glon's focused field
GlonActivity.java              new: the window, bars, cut-outs
Services.java, SharedImage.java new: system services (GL-ANDROID-1.md)
```

- **No SDL, Cairo or Pango.** View already hands its backend a list of drawing
  commands. Here the list goes to Java in one buffer per frame, and Android
  shapes the text, decodes the pictures and draws.
- **One thread for Glon.** A slow event delays the next frame, never the screen.
- **dp everywhere.** View's pixels are density-independent; Java scales them.
- **Touch.** A tap is a click. A drag scrolls and glides. A finger held still,
  then moved, drags like a mouse button (selecting text, a scrollbar).
- **The keyboard follows the caret**: it appears for an editable text with the
  focus, after a first touch, and the caret is scrolled back into view.
- **A keyboard edits, it does not press keys** (GL-ANDROID-IME): suggestions,
  correction, swiping, Pinyin and emoji work on the text itself. A tap places the
  caret, a double tap or long press selects a word and offers Cut, Copy, Paste.
- **Layouts fold** (INTENT-FOLD-1). In a window narrower than a layout, its rows
  continue on the next lines, side-by-side panels go below each other, and
  fields and tables shrink. A label stays with its field. A table wider than the
  window slides sideways. In a wide window every widget is where it was. The
  code is `view/glon/intent_fold.glon`; `intent/folding: 0` switches it off, and
  desktops do not load it.
- **No permissions** in the Intent package. Files stay in the application's private folder. The Glon
  sources are copied there from the package; an update keeps saved data.

One shared file changed: `gv_glon_host_set_wheel_rows` lets a table move one row
per step for a finger. The desktop keeps three.

## Build and run

```sh
python view/android/build.py        # SDK, NDK, JDK 17+ and sh; no Gradle, no download
adb install -r view/build/android/glon-intent-debug.apk   # for every processor; --for phone is smaller
adb shell am start -n org.glon.view/.GlonActivity --es app members
python view/android/accept.py       # needs Pillow; clears the test package's data
```

`intent` is a test package with six demonstrations, listed in `intent.txt`:
`tasks` (the default, written for a phone), `members`, `forms`, `layout`,
`gallery`, `demo`. A start command can only name one of these.

## Other applications: the kit (GL-ANDROID-2)

`build.py` first makes `view/build/android/glon-android-kit`: the compiled
parts, the Glon library and `glonapk.py`. With that folder an application is
made from its Glon source and a short description, without the NDK, a Java
compiler or this repository. Its guide is `kit/README.md`.

`apps/tasks.app`, `services.app`, `tally.app` and `notes.app` are descriptions;
`--package tasks`, `services`, `tally` or `notes` builds one with the repository's own test key.

```sh
python view/android/build.py --package kit   # also the kit's zip, and its checksum
python view/android/kit_clean.py view/build/android/glon-android-kit-0.1.0.zip   # as another developer; --device: on an emulator too
python view/android/kit_test.py       # descriptions, packages, signing; no device
python view/android/strip_test.py     # comments out of a package, and nothing else
python view/android/accept_kit.py     # an emulator only: runs, saves, updates by key
python view/android/accept_notes.py    # an emulator only: several sources, Back
python view/android/accept_services.py   # an emulator only: org.glon.services
```

**Several sources and Back (GL-ANDROID-3).** The shared loader takes
`a.glon,b.glon,main.glon`. `view/glon/back.glon` has `back/on` and `back/off`;
the host tells Android whether the application wants Back, before it is
pressed, as Android 13's predictive Back needs. Android 11 and 12 use the older
call. Desktops load the words too, and nothing calls them. Back was tested on
Android 17 only.

**Smaller packages (GL-ANDROID-SIZE).** Glon Notes went from 765 KB to 347 KB
for a phone, 610 KB universal. The sources here keep their comments; `glonapk.py`
leaves them out as it packages, token by token, by the rules of Glon's reader.
`view/tests/strip_same.c` gives both copies of a source to that reader and
compares the whole memory afterwards: equal for all 436 sources of the
repository. The native library shows only the 16 functions Java calls, so the
linker drops what nothing uses. Signatures are v2 and v3; v1 is for Android
older than 7.

The six Intent demonstrations still go through `build.py`, because a
description names one application.

## Tested

Emulator, Android 17 (API 37), x86_64, 1080x2400: `accept.py`, 24 of 24 checks.
They cover the on-screen keyboard, 15 tasks added in order, scrolling, selecting,
cancelling a press, deleting, leaving and returning, saved data after the process
ends, a wide application folded with its table sliding, search among 120
members, and rotation with the keyboard open. `forms`, `layout` and `gallery` were also
started and looked at; `demo` was not run.

| | tasks | members (120) |
|---|---|---|
| Glon start | 1.3-1.7 s | 3.3-4.9 s |
| Memory (PSS) | 39 MB | 44 MB |
| Idle processor use | under 0.4% | under 0.3% |

The desktop `make test`, `test-members` and
77 View and Intent cases give the same results with and without the shared
change. On both, `intent-handlers` and `intent3-errors` fail: they did before
this work. Of the other cases, 32 stop at their set-up on both.

## Not tested, or missing

- **Real phones:** tried on one, Android 13 (28 December 2026): the photo picker
  and location work. GPS alone has not been shown there.
- Android 11 to 16 (the package allows 11 and later), tablets, foldables.
- Any keyboard but Gboard. Gboard was tried on an emulator and on that phone,
  with voice dictation there only (GL-ANDROID-IME.md).
- **Accessibility:** a screen reader sees one empty view.
- No "next field" key, no handles to drag the ends of a selection, and no undo.
- A field holds at most 3,900 bytes (1,300 Chinese characters). An area does not
  wrap a long line; it scrolls sideways.
- Folding does not wrap text: a label or heading longer than a line is cut.
- If Android ends the process, unsaved input is lost.
- One application per process; extra windows and embedded X11 or WebKit
  components do not exist here.
- No Google Play format (AAB). Release signing: `kit/README.md`.
