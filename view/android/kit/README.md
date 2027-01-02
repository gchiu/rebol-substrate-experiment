# Glon Android kit

Makes an Android application (an APK) from Glon source. No Java, Kotlin or C to
write, and nothing is compiled: no Java compiler, no Android NDK. The compiled
parts are in this folder and are the same in every application.

Experimental. Applications run on Android 11 and later.

## 1. Install

1. **Python** 3.9 or later.
2. **Java** 17 or later, to run Android's tools. A runtime (JRE) is enough.
3. **From the Android SDK:** build-tools 35 or later and platform 36 or later.
   Android Studio has both, and Java. Without it, with Google's command-line tools:

   ```sh
   sdkmanager "build-tools;36.0.0" "platforms;android-36"
   ```
4. **This folder**, unpacked anywhere.

If something is not found, set `JAVA_HOME` and `ANDROID_HOME`.

## 2. Try it: Tally and Notes

```sh
python glonapk.py example/tally.app
python glonapk.py example/notes.app
```

These write `example/tally-1.0-test.apk` and `example/notes-1.1-test.apk`. Copy
one to a phone and open it, or use `adb install FILE`.

- **Tally**, one source file: a picture, buttons, a saved count, the clipboard.
- **Notes**, three source files: a list, a second screen, the Back button, typing.

## 3. Your own application

Copy an example to a folder of your own, and describe it in an `.app` file:

```text
name      "Tally"
id        nz.example.tally
version   1.0
icon      tally.png
main      tally.glon
file      tally.png as view/images/tally.png
services  clipboard
```

| Line | |
|---|---|
| `name` | under the icon; any letters |
| `id` | yours for ever: Android knows the application by it. Usually a web address you own, backwards |
| `version` | `1.0` or `1.2.3`. Raise it for each update |
| `main` | the application's Glon source; with several, the last one |
| `source` | optional, one line each: another Glon source. They are loaded in the order of their lines, then `main` |
| `icon` | optional: a square PNG, best 192 x 192 or larger |
| `file` | optional, one line each: another file to include. Without `as`, `pic.png` becomes `app/pic.png`, and that is the name your Glon code uses |
| `services` | optional: `clipboard` `clock` `https` `push` `photo` `share` `location` `location-precise`. Only these are given to the application, and only their permissions are asked for |
| `build` | optional: Android's own whole number, which must rise. Otherwise it is worked out from `version` |

`#` starts a comment. `python glonapk.py --help` lists the options.

| `--for` | Runs on |
|---|---|
| `phone`, the default | 64-bit ARM: phones and tablets |
| `emulator` | 64-bit Intel and AMD: most emulators, some Chromebooks |
| `universal` | both, and larger. Use it if you do not know |

"Not compatible" or `INSTALL_FAILED_NO_MATCHING_ABIS` means the package is for
another processor. The three are otherwise the same, and one can update another.

## 4. For other people: your own key

A test package is signed with a test key and can be inspected. It is not for
other people. Make your own key **once**, in a folder outside any Git repository:

```sh
python glonapk.py newkey D:/keys/my-apps.p12 --name "Your Name"
```

The name is public: it is in every package. You are asked for a password; the
letters are not shown. Then, for each version:

```sh
python glonapk.py tally.app --release --key D:/keys/my-apps.p12
```

- **Keep a second copy of the key, and its password, somewhere safe.** Android
  accepts an update only with the same key, and nobody can replace a lost one.
- Whoever has the key and its password can sign updates as you.
- The password goes straight to Java's `keytool` and Android's `apksigner`.
  (`--password-file` is for automatic builds; protect that file like the key.)
- **Updates keep what the application saved** if `id` and key are the same and
  `version` is higher. A test package cannot be updated to a release: remove
  it first, and what it saved goes with it.

## Writing the source

- **Files.** Save in `view/data/`: updates leave it alone, so a package may not
  put files there. Read a starting file from `app/`. Only pictures under `view/`
  can be shared.
- **Several sources** share one set of names, so begin a file's names with
  something of its own (`no/save`, `ne/open`). Each file is one block, `[ ... ]`,
  of at most 512 items.
- **Layouts** go outside functions, as in `notes_edit.glon`. Inside one, `note:`
  names a variable of the function, not a field.
- **Typing** needs nothing from you: suggestions, swiping, Chinese input, emoji,
  copy and paste work in every `field`, `area` and `password`. `on-change` hears
  one change for each step of the keyboard.
- **The time** (`services clock`): `clock/now func [status d] [ ... ]` answers
  seconds since 1970 and the minutes this place is east of UTC.
- **A small text over HTTPS** (`services https`): your code names an entry and
  never sees where it leads. `https/setup "shop" func [status d] [ ... ]` asks
  the person for its address and key; `https/get "shop" func [status d] [ ... ]`
  answers the text, up to 4,000 bytes. `denied` means no address was given yet,
  `unavailable` that the device has no connection. The package asks for network
  access; no question is shown for it.
- **Messages while the application is closed** (`services push`): without Google
  Play services and without another application. `push/setup "shop" func [status d]
  [ ... ]` asks the person for the address of a topic on an ntfy server, and its
  key; `push/on "shop" func ...` starts to listen, also after the device restarts;
  `push/off` ends it. A message becomes a notification. Your code never gets its
  text: `push/opened func [status name] [ ... ]` says with `'more` that one was
  touched, and you then look for yourself, with `https/get`. While it listens,
  Android shows a second, silent notification. Some makers stop applications to
  save the battery: `push/battery` opens the list where the person can allow it,
  and `push/log` shows what really happened. It is not fit for anything on which
  a life or much money depends.
- **Back** leaves the application, unless you ask for it:

  ```text
  back/on func [] [ ... ]     ;; from now on Back calls this
  back/off                    ;; Back leaves the application again
  ```

## What is in a package

Your source, and anybody who has the package can read it. Its comments and
indents are left out of the package; your own files are not touched. (A file is
packaged as it is if Glon could read the shorter copy differently, as with `;;`
inside a string, which Glon takes for a comment even there.)

## Licence

The kit is under the Apache License 2.0: `LICENSE` and `NOTICE`. What you make
with it is yours, under any licence. Every package carries the two files as
`assets/glon-licence.txt`, as the licence asks; leave them there.

## Not yet

- Google Play's format (AAB). The package can be given to people directly.
- A check of your source. A mistake shows when the application starts, but **one
  inside a button's or Back's function shows nothing**: the button does nothing,
  and the error is in `intent/last-error`.
- Word of it when Android is about to close the application: save at each change.
- Screen readers.
