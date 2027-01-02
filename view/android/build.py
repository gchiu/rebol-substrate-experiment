#!/usr/bin/env python3
"""Build the Android kit of Glon/View, and the test packages from it. No Gradle.

    python view/android/build.py [--package kit|intent|services|tasks|tally|notes|online|push] [--for universal|phone|emulator]
                                 [--abi arm64-v8a,x86_64] [--profile desktop-4m]

The kit (GL-ANDROID-2) is view/build/android/glon-android-kit: everything that
is compiled, and glonapk.py, which makes an application from Glon source with
it. Only this script needs the NDK and a Java compiler.

Needs an Android SDK (platform, build-tools, NDK), a JDK 17 or newer, and a
POSIX sh for scripts/glon-profile.sh. They are found through ANDROID_HOME,
JAVA_HOME and SH, or in their usual places. Writes
view/build/android/glon-PACKAGE-debug.apk, signed with a debug key made there
on the first build. Nothing is downloaded.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / 'view' / 'build' / 'android'
KIT = OUT / 'glon-android-kit'
WIN = os.name == 'nt'
MIN_API = 30
VERSION = '0.3.0'         # the kit's
TRIPLE = {'arm64-v8a': 'aarch64-linux-android', 'x86_64': 'x86_64-linux-android'}


def run(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], text=True, capture_output=True, **kw)
    if r.returncode:
        sys.exit(f'FAILED: {Path(str(cmd[0])).name} {" ".join(map(str, cmd[1:4]))} ...\n{r.stdout}{r.stderr}')
    if r.stderr.strip():
        print(r.stderr.strip())
    return r.stdout


def newest(d, what):
    found = sorted((p for p in d.glob('*') if p.is_dir()),
                   key=lambda p: [int(n) for n in re.findall(r'\d+', p.name)]) if d.is_dir() else []
    if not found:
        sys.exit(f'no {what} in {d}')
    return found[-1]


def first(what, *candidates):
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    sys.exit(f'{what} not found')


def tools():
    env = os.environ
    sdk = first('the Android SDK (set ANDROID_HOME)', env.get('ANDROID_HOME'), env.get('ANDROID_SDK_ROOT'),
                Path(env.get('LOCALAPPDATA', '/none')) / 'Android/Sdk', Path.home() / 'Android/Sdk')
    exe = '.exe' if WIN else ''
    javac = first('a JDK (set JAVA_HOME)', *(Path(j) / 'bin' / f'javac{exe}' for j in (
        env.get('JAVA_HOME') or '/none', 'D:/Program Files/Android/Android Studio/jbr',
        'C:/Program Files/Android/Android Studio/jbr', '/opt/android-studio/jbr')), shutil.which('javac'))
    ndk = newest(newest(sdk / 'ndk', 'NDK') / 'toolchains/llvm/prebuilt', 'NDK toolchain') / 'bin'
    sh = first('sh (set SH)', env.get('SH'), 'C:/Program Files/Git/bin/sh.exe' if WIN else '/bin/sh', shutil.which('sh'))
    return dict(bt=newest(sdk / 'build-tools', 'build-tools'), jar=newest(sdk / 'platforms', 'platform') / 'android.jar',
                clang=ndk / f'clang{exe}', java=javac.resolve().parent, exe=exe, sh=sh)


def make_profile(t, profile):
    prof = OUT / 'profile' / profile
    prof.mkdir(parents=True, exist_ok=True)
    run(t['sh'], 'scripts/glon-profile.sh', f'profiles/{profile}.profile', prof.relative_to(ROOT).as_posix(), cwd=ROOT)
    return prof


def native(t, abi, prof):
    """One shared library: the runtime, View, its host and the Android backend."""
    core = ['r0_s1_g1a_live.c', 'r0_s1_g1a.c', 'r0_s1_show.c', 'r0_s1_session.c', 'r0_s1_runtime.c']
    view = ['gv_glon_host.c', 'gv_host.c', 'gv_view.c', 'gv_table.c', 'gv_backend_headless.c']
    src = [ROOT / f for f in core] + [prof / 's1_profile.c'] + [ROOT / 'view/src' / f for f in view] \
        + [HERE / 'src/gv_backend_android.c']
    lib = OUT / 'lib' / abi / 'libglonview.so'
    lib.parent.mkdir(parents=True, exist_ok=True)
    run(t['clang'], f'--target={TRIPLE[abi]}{MIN_API}', '-std=c17', '-O2', '-fPIC', '-shared',
        # signed char and wrapping integers, as on the desktops the runtime is tested on
        '-fsigned-char', '-fwrapv', '-Wall', '-D_GNU_SOURCE',
        # only what Java calls is visible, so that the linker can drop what nothing uses
        '-fvisibility=hidden', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections', f'-ffile-prefix-map={ROOT.as_posix()}=.',
        '-include', prof / 'glon_profile.h', f'-I{ROOT}', f'-I{ROOT / "view/include"}', f'-I{prof}',
        '-o', lib, *src, '-Wl,-soname,libglonview.so', '-Wl,--no-undefined', '-Wl,-z,max-page-size=16384',
        '-Wl,--build-id=none', '-s', '-lm', '-ldl', '-llog', '-ljnigraphics')
    return lib


# GL-ANDROID-1: a package asks Android only for what its services need
PERMIT = '<uses-permission android:name="android.permission.ACCESS_{}_LOCATION" />'
GPS = '<uses-feature android:name="android.hardware.location{}" android:required="false" />'
NEEDS = {   # service: (lines for the manifest, lines for its application)
    'clipboard': ([], []),
    'clock': ([], []),
    'https': ([f'<uses-permission android:name="android.permission.{p}" />' for p in ('INTERNET', 'ACCESS_NETWORK_STATE')], []),
    'push': ([f'<uses-permission android:name="android.permission.{p}" />' for p in (
        'INTERNET', 'ACCESS_NETWORK_STATE', 'POST_NOTIFICATIONS', 'FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_SPECIAL_USE', 'RECEIVE_BOOT_COMPLETED')],
        ['<service android:name=".PushService" android:exported="false" android:foregroundServiceType="specialUse">'
         '<property android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE" android:value="Receives messages from a server the person chose, without Google Play services" /></service>',
         '<receiver android:name=".PushService$Wake" android:exported="false"><intent-filter><action android:name="android.intent.action.BOOT_COMPLETED" />'
         '<action android:name="android.intent.action.MY_PACKAGE_REPLACED" /></intent-filter></receiver>']),
    'photo': ([], []),
    'share': ([], ['<provider android:name=".SharedImage" android:authorities="ID.shared" '
                   'android:exported="false" android:grantUriPermissions="true" />']),
    'location': ([PERMIT.format('COARSE'), GPS.format('')], []),
    'location-precise': ([PERMIT.format('COARSE'), PERMIT.format('FINE'), GPS.format(''), GPS.format('.gps')], []),
}


def library():
    """The Glon sources that the Intent loader names."""
    host = (ROOT / 'view/src/gv_glon_host.c').read_text(encoding='utf-8')
    body = host[host.index('static int gv_glon_host_load_desktop_vid('):]
    body = body[:body.index('};')]
    names = re.findall(r'^\s*"([^"]+\.glon)"', body, re.M)
    return list(dict.fromkeys(names + ['view/glon/intent_fold.glon', 'view/glon/services.glon', 'view/glon/back.glon', 'view/glon/input.glon']))


def dex(t, work):
    (work / 'classes').mkdir(parents=True)
    run(t['java'] / f'javac{t["exe"]}', '--release', '11', '-Xlint:-options', '-encoding', 'UTF-8', '-classpath', t['jar'],
        '-d', work / 'classes', *sorted((HERE / 'java').rglob('*.java')))
    env = dict(os.environ, JAVA_HOME=str(t['java'].parent), PATH=f'{t["java"]}{os.pathsep}{os.environ["PATH"]}')
    run(t['bt'] / ('d8.bat' if WIN else 'd8'), '--release', '--min-api', MIN_API, '--lib', t['jar'], '--output', work,
        *sorted((work / 'classes').rglob('*.class')), env=env)
    return work / 'classes.dex'


def make_kit(t, libs):
    work = OUT / 'work'
    for d in (work, KIT):
        shutil.rmtree(d, ignore_errors=True)
    parts = {'classes.dex': dex(t, work), 'AndroidManifest.xml': HERE / 'AndroidManifest.xml',
             'res/values/strings.xml': HERE / 'res/values/strings.xml', 'glonapk.py': HERE / 'kit/glonapk.py',
             'README.md': HERE / 'kit/README.md', 'LICENSE': HERE / 'kit/LICENSE', 'NOTICE': HERE / 'kit/NOTICE',
             'glon/view/data/about.txt': HERE / 'kit/about.txt'}
    parts.update({f'lib/{abi}/{lib.name}': lib for abi, lib in libs.items()})
    parts.update({f'glon/{n}': ROOT / n for n in library()})
    parts.update({f'example/{n}': HERE / 'apps' / n for n in (
        'tally.app', 'tally.glon', 'tally.png', 'notes.app', 'notes.glon', 'notes_store.glon', 'notes_edit.glon', 'notes.png')})
    for name, src in parts.items():
        (KIT / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, KIT / name)
    (KIT / 'services.json').write_text(json.dumps(NEEDS, indent=1) + '\n', newline='\n')
    # README, glonapk.py and the example may be changed by a developer
    fixed = [n for n in [*parts, 'services.json'] if not n.startswith(('README', 'glonapk', 'example/'))]
    files = {n: hashlib.sha256((KIT / n).read_bytes()).hexdigest() for n in sorted(fixed)}
    (KIT / 'kit.json').write_text(json.dumps({'kit': 1, 'version': VERSION, 'files': files}, indent=1) + '\n', newline='\n')


def zip_kit():
    """The kit to give away: the same bytes from the same source, and its checksum."""
    name = f'glon-android-kit-{VERSION}'
    out = OUT / f'{name}.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(p for p in KIT.rglob('*') if p.is_file()):
            i = zipfile.ZipInfo(f'{name}/{f.relative_to(KIT).as_posix()}', (2026, 1, 1, 0, 0, 0))
            i.external_attr, i.create_system = 0o644 << 16, 3
            z.writestr(i, f.read_bytes(), zipfile.ZIP_DEFLATED, 9)
    mark = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix('.zip.sha256').write_text(f'{mark}  {out.name}\n', newline='\n')
    print(f'{out}: {out.stat().st_size:,} bytes\nsha256 {mark}')


def application(glonapk, name):
    """What to package: APP.app, or the six Intent demonstrations in one test package."""
    if name != 'intent':
        return glonapk.describe(HERE / 'apps' / f'{name}.app')
    app = glonapk.App()
    app.name, app.ident, app.version, app.build, app.icon = 'Glon Intent', 'org.glon.view', '0.1.7', 1007, None
    app.apps = [line.split() for line in (HERE / 'intent.txt').read_text().splitlines() if ' ' in line]
    names = [a[1] for a in app.apps] + ['view/data/members-seed.tsv']
    names += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / 'view/images').iterdir()) if p.suffix in ('.png', '.jpg')]
    app.files = {n: ROOT / n for n in names}
    return app


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--package', default='intent', choices=['kit', 'intent', 'services', 'tasks', 'tally', 'notes', 'online', 'push'])
    a.add_argument('--for', dest='target', default='universal', choices=['phone', 'emulator', 'universal'])
    a.add_argument('--abi', default='arm64-v8a,x86_64')
    a.add_argument('--profile', default='desktop-4m')
    a = a.parse_args()
    t = tools()
    prof, abis = make_profile(t, a.profile), a.abi.split(',')
    with ThreadPoolExecutor(2) as pool:
        libs = dict(zip(abis, pool.map(lambda abi: native(t, abi, prof), abis)))
    make_kit(t, libs)
    for abi, lib in libs.items():
        print(f'{abi}: {lib.stat().st_size:,} bytes')
    print(KIT)
    if a.package == 'kit':
        return zip_kit()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(KIT))
    import glonapk
    apk = OUT / f'glon-{a.package}-debug.apk'
    try:
        app = application(glonapk, a.package)
        glonapk.package(app, apk, key=glonapk.test_key(OUT / 'debug.keystore'), target=a.target)
    except glonapk.Problem as e:
        sys.exit(f'glonapk: {e}')
    print(f'{apk}: {apk.stat().st_size:,} bytes, {len(app.files)} files of its own')


main()
