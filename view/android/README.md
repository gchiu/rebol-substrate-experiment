# INTENT-ANDROID-1: Glon Intent on Android

Status: 28 December 2026, experimental. The Intent library and the existing
Intent applications run on Android **unchanged**.

```text
Intent, VID, View words        the same Glon sources as on a desktop
gv_view, gv_table, gv_glon_host the same C
gv_backend_android.c           new: View's backend and the engine calls (JNI)
Engine.java                    new: the one Glon thread; draws with Android's Canvas
GlonView.java                  new: fingers, keyboard, frames
GlonActivity.java              new: the window, bars, cut-outs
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
- **No permissions.** Files stay in the application's private folder. The Glon
  sources are copied there from the package; an update keeps saved data.

One shared file changed: `gv_glon_host_set_wheel_rows` lets a table move one row
per step for a finger. The desktop keeps three.

## Build and run

```sh
python view/android/build.py        # SDK, NDK, JDK 17+ and sh; no Gradle, no download
adb install -r view/build/android/glon-intent-debug.apk
adb shell am start -n org.glon.view/.GlonActivity --es app members
python view/android/accept.py       # needs Pillow; clears the test package's data
```

`apps.txt` names the packaged applications: `tasks` (the default, written for a
phone), `members`, `forms`, `layout`, `gallery`, `demo`. A start command can
only name one of these.

## Tested

Emulator, Android 17 (API 37), x86_64, 1080x2400: `accept.py`, 22 of 22 checks.
They cover the on-screen keyboard, 15 tasks added in order, scrolling, selecting,
cancelling a press, deleting, leaving and returning, saved data after the process
ends, a wide application scrolled sideways, search among 120 members, and
rotation with the keyboard open. `forms`, `layout` and `gallery` were also
started and looked at; `demo` was not run.

| | tasks | members (120) |
|---|---|---|
| Glon start | 1.3-1.7 s | 3.3-4.9 s |
| Memory (PSS) | 39 MB | 44 MB |
| Idle processor use | under 0.4% | under 0.3% |

Package: 737 KB with both processors. The desktop `make test`, `test-members` and
77 View and Intent cases give the same results with and without the shared
change. On both, `intent-handlers` and `intent3-errors` fail: they did before
this work. Of the other cases, 32 stop at their set-up on both.

## Not tested, or missing

- **A real phone.** The ARM64 library is built but has never run.
- Android 11 to 16 (the package allows 11 and later), tablets, foldables.
- Input methods that compose (Chinese, Japanese), and copy and paste.
- **Accessibility:** a screen reader sees one empty view.
- No text suggestions or autocorrection, and no "next field" key.
- Desktop layouts do not fold into one column: they scroll sideways.
- If Android ends the process, unsaved input is lost.
- One application per process; extra windows and embedded X11 or WebKit
  components do not exist here.
- Debug signing only: not for a store.
