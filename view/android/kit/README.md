# Glon Android kit

Makes an Android application (an APK) from Glon source. You need no Java, Kotlin
or C, and nothing is compiled: the compiled parts are in this folder and are the
same in every application.

Experimental. For Android 11 and later, on arm64 phones and x86_64 emulators.

## What you need

- Python 3.9 or later, and a Java runtime (17 or later).
- From the Android SDK: build-tools and one platform. Android Studio installs
  both. If they are not found, set `ANDROID_HOME` and `JAVA_HOME`.

## An application

A folder with your Glon source and a description, `tally.app`:

```text
name      "Tally"
id        nz.example.tally
version   1.0
icon      tally.png
main      tally.glon
file      tally.png as view/images/tally.png
services  clipboard
```

```sh
python glonapk.py example/tally.app
```

writes `example/tally-1.0-test.apk`, for phones. Install it with `adb install`, or copy it to the phone.

| `--for` | Runs on | |
|---|---|---|
| `phone` | 64-bit ARM: phones and tablets | the default, and the smallest |
| `emulator` | 64-bit Intel and AMD: most emulators, some Chromebooks | `...-emulator-test.apk` |
| `universal` | both | `...-universal-test.apk`, larger by the second processor's part |

All three are the same application otherwise, and one can update another if
their key is the same. If you do not know what somebody has, give them
`universal`. "Not compatible" or `INSTALL_FAILED_NO_MATCHING_ABIS` means the
package is for another processor.

| Line | |
|---|---|
| `name` | under the icon; any letters |
| `id` | yours for ever: Android knows the application by it. Usually a web address you own, backwards |
| `version` | `1.0` or `1.2.3`. Raise it for each update |
| `main` | the application's Glon source; with several, the last one |
| `source` | optional, one line each: another Glon source. They are loaded in the order of their lines, then `main` |
| `icon` | optional: a square PNG, best 192 x 192 or larger |
| `file` | optional, one line each: another file to include. Without `as`, `pic.png` becomes `app/pic.png`, and that is the name your Glon code uses |
| `services` | optional: `clipboard` `photo` `share` `location` `location-precise`. Only these are given to the application, and only their permissions are asked for |
| `build` | optional: Android's own whole number, which must rise. Otherwise it is worked out from `version` |

`#` starts a comment. Files an application saves go in `view/data/`, and only
pictures under `view/` can be shared.

## Several source files

```text
source   notes_store.glon
source   notes_edit.glon
main     notes.glon
```

They share one set of names, as if they were one file: what one defines, the
others can use when they run. So begin a file's names with something of its own
(`no/save`, `ne/open`). Each file is a block of its own, `[ ... ]`, of at most
512 items.

## Typing

Fields need nothing from you: suggestions, correction, swiping, Chinese input,
emoji, selection, and copy and paste work in every `field`, `area` and
`password`. `on-change` hears one change for each step of the keyboard; while a
word is composed or corrected, that is the whole word again. An `on-change` that
puts another text into its own field ends what is being composed.

## The Back button

At the start Back leaves the application, as Android's own does. When a second
screen opens, ask for Back, and give it up when the first screen is there again:

```text
back/on func [] [ ... ]     ;; from now on Back calls this
back/off                    ;; Back leaves the application again
```

If the keyboard is open, Back closes it first. `example/notes.app` shows both
subjects: a list, a second screen, and Back that keeps what was written.

Write a screen's layout outside any function, as in `notes_edit.glon`. Inside
one, `note:` names a variable of the function, not a field.

Everything in a package, your source included, can be read by whoever has it.
Comments, indents and empty lines are left out of the package's copy of each
`.glon` file; your own files are not touched. A file is packaged as it is
if Glon could read the shorter copy differently, as with `;;` inside a string,
which Glon takes for a comment even there.

## For other people: your own key

A test package is signed with a test key and can be inspected with developer
tools. It is not for other people. Make your own key **once**, in a folder of
your own outside any Git repository:

```sh
python glonapk.py newkey D:/keys/my-apps.p12 --name "Your Name"
```

The name is public: it is in every package. `keytool` asks for a password, and
the letters are not shown as you type. Then, for each version:

```sh
python glonapk.py tally.app --release --key D:/keys/my-apps.p12
```

- **Keep a second copy of the key file, and its password, somewhere safe.**
  Android accepts an update only if it is signed with the same key. Nobody can
  replace a lost key; you would have to publish under a new `id`.
- Whoever has the key and its password can sign updates as you.
- The password goes straight to Java's `keytool` and Android's `apksigner`. This
  program neither sees nor keeps it. (`--password-file` is for automatic
  builds; protect that file like the key.)
- An application signed with the test key cannot be updated to yours. Remove
  it first; what it saved is removed with it.

## Not yet

- Google Play's format (AAB). The package can be given to people directly.
- Word of it when Android is about to close the application: save at each change.
- Screen readers.
- The Glon source is not checked here. A mistake shows when the application
  starts. **One inside a button's or Back's function shows nothing**: the button
  does nothing, and the error is in `intent/last-error`.
