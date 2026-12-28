#!/usr/bin/env python3
"""Build the Android package of Glon/View (INTENT-ANDROID-1). No Gradle.

    python view/android/build.py [--package intent|services] [--abi arm64-v8a,x86_64] [--profile desktop-4m]

Needs an Android SDK (platform, build-tools, NDK), a JDK 17 or newer, and a
POSIX sh for scripts/glon-profile.sh. They are found through ANDROID_HOME,
JAVA_HOME and SH, or in their usual places. Writes
view/build/android/glon-PACKAGE-debug.apk, signed with a debug key made there
on the first build. Nothing is downloaded.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / 'view' / 'build' / 'android'
WIN = os.name == 'nt'
MIN_API = 30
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


def native(t, abi, profile):
    """One shared library: the runtime, View, its host and the Android backend."""
    prof = OUT / 'profile' / profile
    prof.mkdir(parents=True, exist_ok=True)
    run(t['sh'], 'scripts/glon-profile.sh', f'profiles/{profile}.profile', prof.relative_to(ROOT).as_posix(), cwd=ROOT)
    core = ['r0_s1_g1a_live.c', 'r0_s1_g1a.c', 'r0_s1_show.c', 'r0_s1_session.c', 'r0_s1_runtime.c']
    view = ['gv_glon_host.c', 'gv_host.c', 'gv_view.c', 'gv_table.c', 'gv_backend_headless.c']
    src = [ROOT / f for f in core] + [prof / 's1_profile.c'] + [ROOT / 'view/src' / f for f in view] \
        + [HERE / 'src/gv_backend_android.c']
    lib = OUT / 'lib' / abi / 'libglonview.so'
    lib.parent.mkdir(parents=True, exist_ok=True)
    run(t['clang'], f'--target={TRIPLE[abi]}{MIN_API}', '-std=c17', '-O2', '-fPIC', '-shared',
        # signed char and wrapping integers, as on the desktops the runtime is tested on
        '-fsigned-char', '-fwrapv', '-Wall', '-D_GNU_SOURCE', f'-ffile-prefix-map={ROOT.as_posix()}=.',
        '-include', prof / 'glon_profile.h', f'-I{ROOT}', f'-I{ROOT / "view/include"}', f'-I{prof}',
        '-o', lib, *src, '-Wl,-soname,libglonview.so', '-Wl,--no-undefined', '-Wl,-z,max-page-size=16384',
        '-Wl,--build-id=none', '-s', '-lm', '-ldl', '-llog', '-ljnigraphics')
    return lib


# GL-ANDROID-1: a package asks Android only for what the services of its own
# applications need. apps/PACKAGE.txt: "name path service ..." per application
PACKAGES = {'intent': ('org.glon.view', 'Glon Intent'), 'services': ('org.glon.services', 'Glon Services')}
PERMIT = '<uses-permission android:name="android.permission.ACCESS_{}_LOCATION" />'
GPS = '<uses-feature android:name="android.hardware.location{}" android:required="false" />'
NEEDS = {   # service: (lines for the manifest, lines for its application)
    'clipboard': ([], []),
    'photo': ([], []),
    'share': ([], ['<provider android:name=".SharedImage" android:authorities="ID.shared" '
                   'android:exported="false" android:grantUriPermissions="true" />']),
    'location': ([PERMIT.format('COARSE'), GPS.format('')], []),
    'location-precise': ([PERMIT.format('COARSE'), PERMIT.format('FINE'), GPS.format(''), GPS.format('.gps')], []),
}


def app_list(name):
    return [line.split() for line in (HERE / f'{name}.txt').read_text().splitlines() if ' ' in line]


def manifest(name, work):
    ident, label = PACKAGES[name]
    used = sorted({s for a in app_list(name) for s in a[2:]})
    text = (HERE / 'AndroidManifest.xml').read_text()
    for mark, k in (('PERMISSIONS', 0), ('COMPONENTS', 1)):
        text = text.replace(f'<!--{mark}-->', '\n    '.join(sorted({line for s in used for line in NEEDS[s][k]}, reverse=True)))
    out = work / 'AndroidManifest.xml'
    out.write_text(text.replace('"ID.', f'"{ident}.').replace('"LABEL"', f'"{label}"'))
    return out, ident


def glon_files(name):
    """The Glon sources the Intent loader names, the applications and their data."""
    host = (ROOT / 'view/src/gv_glon_host.c').read_text(encoding='utf-8')
    body = host[host.index('static int gv_glon_host_load_desktop_vid('):]
    body = body[:body.index('};')]
    names = re.findall(r'^\s*"([^"]+\.glon)"', body, re.M)
    names += ['view/glon/intent_fold.glon', 'view/glon/services.glon']
    names += [a[1] for a in app_list(name)] + ['view/data/members-seed.tsv']
    names += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / 'view/images').iterdir()) if p.suffix in ('.png', '.jpg')]
    return list(dict.fromkeys(names))


def package(t, libs, name):
    work = OUT / 'apk' / name
    shutil.rmtree(work, ignore_errors=True)
    (work / 'classes').mkdir(parents=True)
    man, ident = manifest(name, work)
    bt, bat = t['bt'], '.bat' if WIN else ''
    run(bt / f'aapt2{t["exe"]}', 'compile', '--dir', HERE / 'res', '-o', work / 'res.zip')
    run(bt / f'aapt2{t["exe"]}', 'link', '--debug-mode', '-I', t['jar'], '--manifest', man,
        '--rename-manifest-package', ident, '-o', work / 'base.apk', work / 'res.zip')
    run(t['java'] / f'javac{t["exe"]}', '--release', '11', '-Xlint:-options', '-encoding', 'UTF-8', '-classpath', t['jar'],
        '-d', work / 'classes', *sorted((HERE / 'java').rglob('*.java')))
    env = dict(os.environ, JAVA_HOME=str(t['java'].parent), PATH=f'{t["java"]}{os.pathsep}{os.environ["PATH"]}')
    run(bt / f'd8{bat}', '--release', '--min-api', MIN_API, '--lib', t['jar'], '--output', work,
        *sorted((work / 'classes').rglob('*.class')), env=env)

    names, listing = glon_files(name), []
    unsigned = work / 'unsigned.apk'
    with zipfile.ZipFile(work / 'base.apk') as base, zipfile.ZipFile(unsigned, 'w', zipfile.ZIP_DEFLATED) as z:
        def add(name, data, kind=zipfile.ZIP_DEFLATED):
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, kind)
        for i in base.infolist():
            add(i.filename, base.read(i), i.compress_type)
        add('classes.dex', (work / 'classes.dex').read_bytes())
        for n in names:
            data = (ROOT / n).read_bytes()
            listing.append(f'{hashlib.sha256(data).hexdigest()} {n}')
            add(f'assets/glon/{n}', data)
        add('assets/files.txt', '\n'.join(listing) + '\n')
        add('assets/apps.txt', (HERE / f'{name}.txt').read_bytes())
        for abi, lib in libs.items():
            add(f'lib/{abi}/{lib.name}', lib.read_bytes(), zipfile.ZIP_STORED)
    aligned, apk = work / 'aligned.apk', OUT / f'glon-{name}-debug.apk'
    run(bt / f'zipalign{t["exe"]}', '-f', '-P', '16', '4', unsigned, aligned)
    key = OUT / 'debug.keystore'
    if not key.exists():
        run(t['java'] / f'keytool{t["exe"]}', '-genkeypair', '-keystore', key, '-storepass', 'android', '-keypass', 'android',
            '-alias', 'debug', '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000', '-dname', 'CN=Glon debug')
    run(bt / f'apksigner{bat}', 'sign', '--ks', key, '--ks-pass', 'pass:android', '--out', apk, aligned, env=env)
    return apk, len(names)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--package', default='intent', choices=PACKAGES)
    a.add_argument('--abi', default='arm64-v8a,x86_64')
    a.add_argument('--profile', default='desktop-4m')
    a = a.parse_args()
    t = tools()
    libs = {abi: native(t, abi, a.profile) for abi in a.abi.split(',')}
    apk, n = package(t, libs, a.package)
    for abi, lib in libs.items():
        print(f'{abi}: {lib.stat().st_size:,} bytes')
    print(f'{apk}: {apk.stat().st_size:,} bytes, {n} Glon files')


main()
