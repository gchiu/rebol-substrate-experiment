# GCS-8 Android checkpoint

Baseline commit: `55db5d4` on `glon-gcs8-android`.

Status: paused after the OpenCode crash; minimal raylib baseline and the GCS-7
application both build and run on the existing `emulator-5554` x86_64 device.

## Device

- Medium Phone API 37.0, Android 17, x86_64
- `emulator-5554`, 2400x1080 display, density 420
- ADB: `C:\Users\anon_\AppData\Local\Android\Sdk\platform-tools\adb.exe`
- No emulator was launched by this checkpoint.

## Recovered work

The experiment directory was uncommitted but intact. It contained:

- `android/` — copied GCS-6 raylib/OpenKTG host, core sources, JNI bridge and
  NativeActivity project.
- `assets/` — the three GCS-7 scenes, session prelude and host components.
- `build/raylib-x86_64/libraylib.a` — raylib 5.5 Android x86_64 static library.
- `build/minimal-apk/` — minimal APK packaging script and signed APK.
- Empty `dist/`, `evidence/`, `tests/` and `tools/` directories.

`build/raylib-src/` was recreated from raylib 5.5 after `/tmp` was lost on
reboot. It is a build input only.

## Blockers found and fixed

1. The recovered minimal APK had no `classes.dex` and stored the native library
   as `lib\x86_64\libmain.so`, so Android rejected it with
   `INSTALL_FAILED_INVALID_APK: code is missing`.
   `build/minimal-apk/build.bat` now adds `classes.dex` and uses the APK path
   `lib/x86_64/libmain.so`.
2. Linking with `-u ANativeActivity_onCreate` alone did not extract
   `android_native_app_glue.o` from `libraylib.a`; the app failed with
   `undefined symbol: ANativeActivity_onCreate`. Both native builds now extract
   and link the glue object explicitly.
3. `r0_s1_g1a.h` and `r0_s1_g1a_live.h` were missing from `android/core/`.
   They were copied unchanged from the GCS-7 source tree.
4. `FLAG_MSAA_4X_HINT` makes the emulator return `EGL_BAD_CONFIG` and the app
   rendered a black surface with repeated `EGL_BAD_SURFACE`. The host now uses
   `HOST_MSAA_FLAG`, which is `0` on Android and remains `FLAG_MSAA_4X_HINT`
   elsewhere. No Glon, scene or material source changed.
5. Reinstalling over the previously installed minimal app failed with a debug
   signature mismatch. Uninstall the old package when the signing key changes.

## Build

```bat
D:\repos\glon-worktrees\glon-gcs8-android\experiments\glon-gcs8-android\build\build-x86_64.bat
```

This builds both APKs:

- `build/minimal-apk/glon-gcs8-minimal.apk`
- `build/gcs7-apk/glon-gcs8-gcs7.apk`

The GCS-7 APK contains all three scenes, the prelude and host components.

## Install and run

```bat
adb uninstall com.glon.gcs8
adb install build\gcs7-apk\glon-gcs8-gcs7.apk
adb shell am start -n com.glon.gcs8/.NativeLoader
```

Select a scene at launch:

```bat
adb shell am start -n com.glon.gcs8/.NativeLoader --es scene scenes\clean.gcs
adb shell am start -n com.glon.gcs8/.NativeLoader --es scene scenes\worn.gcs
adb shell am start -n com.glon.gcs8/.NativeLoader --es scene scenes\ai-session.gcs
```

The default is `scenes/ai-session.gcs`. `NativeLoader` logs asset failures to
logcat instead of silently swallowing them.

## Verification

- Minimal baseline: raylib 5.5 initializes an OpenGL ES 3.1 context, renders,
  and stays focused (`evidence/android/minimal.png`).
- GCS-7 clean: loads eight 256x256 OpenKTG textures, renders, Glon ~0.343 ms
  (`evidence/android/clean.png`, `evidence/android/clean.logcat`).
- GCS-7 worn: loads eight textures, renders, Glon ~0.329 ms
  (`evidence/android/worn.png`, `evidence/android/worn.logcat`).
- GCS-7 ai-session: loads eight textures, renders, Glon ~1.389 ms
  (`evidence/android/ai-session.png`, `evidence/android/ai-session.logcat`).
- No `AndroidRuntime` fatal exception and no `EGL_BAD_SURFACE` after the MSAA
  change. A 20-second ai-session soak remained alive with none of those errors
  (`evidence/android/ai-session-soak.*`).
- `BASELINE-HASHES.txt` still verifies every Glon source, scene, prelude,
  component and catalogue entry. The only intentional mismatch is
  `android/glon_raylib_host.c`; see `ADAPTATION-HASHES.txt`.
- Desktop regression run: 27 suites and 849 individual checks passed before the
  known long IDM simulator exceeded the 180-second test timeout. No failure was
  reported before that point. The separate `gc-worklist-overflow-test` passed,
  `build-primer.py --check` passed, and `check-frozen-s1.sh` passed.

## Known limitations

- Only the x86_64 APK is built. The emulator is x86_64; an arm64 build has not
  been produced or tested.
- Parked by design: no touchscreen navigation, no in-app scene selector and no
  ARM64 APK. Scene selection currently uses the `scene` intent extra.
- The host still uses desktop keyboard/mouse input semantics.
- The build is a manual NDK/build-tools batch pipeline, not a Gradle project.
- The Huawei MatePad Paper HMW-W09 has not been tested; its Android
  compatibility level is unverified. No physical-device claim is made.
- Non-fatal warnings remain: a const-qualifier discard in the copied multi-room
  parser and raylib's startup `VAO ... re-load` warning.
