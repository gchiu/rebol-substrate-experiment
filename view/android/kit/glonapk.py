#!/usr/bin/env python3
"""Make an Android application from Glon source. Nothing is compiled.

    python glonapk.py APP.app                          a test package, for phones
    python glonapk.py APP.app --for universal          for phones, emulators and Chromebooks
    python glonapk.py APP.app --release --key FILE     a package for other people
    python glonapk.py newkey FILE --name "Your Name"   your own signing key, once

README.md, beside this file, describes APP.app and the key. This needs a Java
runtime and, from the Android SDK, build-tools and one platform (android.jar).
They are found through JAVA_HOME and ANDROID_HOME, or in their usual places.
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from xml.sax.saxutils import escape

KIT = Path(__file__).resolve().parent
WIN = os.name == 'nt'
EXE = '.exe' if WIN else ''
FIELDS = ('name', 'id', 'version', 'build', 'icon', 'source', 'main', 'file', 'services')
TARGETS = {'phone': ['arm64-v8a'], 'emulator': ['x86_64'], 'universal': ['arm64-v8a', 'x86_64']}
KEY_FILES = ('.keystore', '.jks', '.p12', '.pfx', '.pem', '.key')


class Problem(Exception):
    """Something the developer can put right; shown without a traceback."""


# ---- the application's description ------------------------------------------

class App:
    """name, ident, version, build, icon, files {place in the package: source}, apps [[name, place, service ...]]"""


def near(word, words):
    close = difflib.get_close_matches(word, words, 1)
    return f' Did you mean "{close[0]}"?' if close else f' There are: {", ".join(words)}.'


def place(text, where):
    """A path inside the package: relative, forward slashes, nothing above it."""
    p = PurePosixPath(text.replace('\\', '/'))
    if p.is_absolute() or '..' in p.parts or ':' in text or not p.parts or not re.fullmatch(r'[\x21-\x7e]+', str(p)):
        raise Problem(f'{where}: "{text}" cannot be a place in the package. Use a relative path without "..", '
                      'spaces or accents, or give one with: file "SOURCE" as PLACE')
    return str(p)


def number(version, where):
    m = re.fullmatch(r'(\d{1,4})(?:\.(\d{1,3}))?(?:\.(\d{1,3}))?(?:-[A-Za-z0-9.]+)?', version)
    n = int(m[1]) * 1000000 + int(m[2] or 0) * 1000 + int(m[3] or 0) if m else 0
    if not 0 < n <= 2100000000:
        raise Problem(f'{where}: version "{version}" must look like 1.0 or 1.2.3 (above 0, up to 2099, each later part up to 999)')
    return n


def describe(path):
    path = Path(path)
    if not path.is_file():
        raise Problem(f'{path}: no such file')
    services = json.loads((KIT / 'services.json').read_text())
    library = {p.relative_to(KIT / 'glon').as_posix().lower() for p in (KIT / 'glon').rglob('*') if p.is_file()}
    seen, extra, sources = {}, [], []
    try:
        lines = path.read_text(encoding='utf-8-sig').splitlines()
    except UnicodeDecodeError:
        raise Problem(f'{path}: not UTF-8 text')
    for n, line in enumerate(lines, 1):
        where = f'{path.name}, line {n}'
        try:
            lex = shlex.shlex(line, posix=True)
            lex.whitespace_split, lex.escape, lex.quotes = True, '', '"'
            word = list(lex)
        except ValueError:
            raise Problem(f'{where}: a quotation mark is not closed')
        if not word:
            continue
        field, values = word[0], word[1:]
        if field not in FIELDS:
            raise Problem(f'{where}: "{field}" is not known.{near(field, FIELDS)}')
        if field == 'file':
            if len(values) not in (1, 3) or len(values) == 3 and values[1] != 'as':
                raise Problem(f'{where}: write  file SOURCE  or  file SOURCE as PLACE')
            extra.append((where, values[0], values[2] if len(values) == 3 else None))
            continue
        if field == 'source':
            if len(values) != 1:
                raise Problem(f'{where}: write one source on a line:  source FILE.glon')
            sources.append((where, values[0]))
            continue
        if field in seen:
            raise Problem(f'{where}: "{field}" is there twice')
        if field != 'services' and len(values) != 1:
            raise Problem(f'{where}: "{field}" takes one value; put quotation marks round one with spaces')
        seen[field] = (where, values)
    for field in ('name', 'id', 'version', 'main'):
        if field not in seen:
            raise Problem(f'{path.name}: "{field}" is missing')

    app, one = App(), lambda f: (seen[f][0], seen[f][1][0])
    where, app.name = one('name')
    if not app.name.strip() or len(app.name) > 50:
        raise Problem(f'{where}: the name must have 1 to 50 characters')
    where, app.ident = one('id')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+', app.ident) or len(app.ident) > 150:
        raise Problem(f'{where}: id "{app.ident}" must be two or more words joined by dots, each starting with a letter '
                      'and with only letters, digits and _ , such as nz.example.mytasks')
    where, app.version = one('version')
    app.build = number(app.version, where)
    if 'build' in seen:
        where, text = one('build')
        if not re.fullmatch(r'[1-9]\d{0,9}', text) or int(text) > 2100000000:
            raise Problem(f'{where}: build must be a whole number from 1 to 2100000000')
        app.build = int(text)

    def source(where, text):
        p = path.parent / text
        if not p.is_file():
            raise Problem(f'{where}: there is no file {p}')
        return p
    app.icon = None
    if 'icon' in seen:
        app.icon = source(*one('icon'))
        head = app.icon.read_bytes()[:24]
        if head[:8] != b'\x89PNG\r\n\x1a\n' or len(head) < 24:
            raise Problem(f'{seen["icon"][0]}: the icon must be a PNG picture')
        w, h = int.from_bytes(head[16:20], 'big'), int.from_bytes(head[20:24], 'big')
        if w != h:
            raise Problem(f'{seen["icon"][0]}: the icon must be square; this one is {w} x {h}')
    app.files, taken = {}, {}

    def put(where, text, to):
        src = source(where, text)
        if src.suffix.lower() in KEY_FILES:
            raise Problem(f'{where}: {text} looks like a key. Everything in a package can be read by anybody')
        to = place(to if to else f'app/{text}', where)
        low = to.lower()
        if low in library:
            raise Problem(f'{where}: {to} belongs to the Glon library')
        if low.startswith('view/data/'):
            raise Problem(f'{where}: view/data/ is for what the application saves: an update would put {src.name} over it. '
                          'Leave out the "as", and let the application read the file from app/')
        if low in taken:
            raise Problem(f'{where}: {to} is there twice')
        taken[low] = 1
        app.files[to] = src
        return to
    code = []       # loaded in this order: the sources as listed, then main
    for field, (where, text) in [('source', x) for x in sources] + [('main', one('main'))]:
        if not text.endswith('.glon') or ',' in text:
            raise Problem(f'{where}: {field} must be a .glon file, without a comma in its name')
        code.append(put(where, text, None if '..' not in text else f'app/{Path(text).name}'))
    for where, text, to in extra:
        put(where, text, to)
    where, wanted = seen.get('services', ('', []))
    for s in wanted:
        if s not in services:
            raise Problem(f'{where}: there is no service "{s}".{near(s, list(services))}')
    app.apps = [['main', ','.join(code), *dict.fromkeys(wanted)]]
    return app


# ---- Glon source without its comments ----------------------------------------

SPACE = b' \t\n\v\f\r'


def tokens(src):
    """Glon source as its reader takes it: [(token, separator before it)], or None.

    The host first cuts every ;; to the end of its line, wherever it is; the
    reader then takes strings, brackets, and words up to white space or a
    bracket. (One ; is an ordinary letter.) None: these two could disagree, as
    for ;; in a string or a quotation mark in a word.
    """
    out, i, n, gap = [], 0, len(src), b''
    if b'\0' in src:
        return None
    while i < n:
        c = src[i:i + 1]
        if c in SPACE:
            gap = b'\n' if c == b'\n' or gap == b'\n' else b' '
            i += 1
        elif src.startswith(b';;', i):
            end = src.find(b'\n', i)
            i = n if end < 0 else end
        else:
            j = i + 1
            if c == b'"':
                j = src.find(b'"', j) + 1
                if not j or b';;' in src[i:j]:
                    return None
            elif c not in b'[]':
                while j < n and src[j:j + 1] not in SPACE + b'[]' and not src.startswith(b';;', j):
                    j += 1
                if b'"' in src[i:j]:
                    return None
            out.append((src[i:j], gap))
            i, gap = j, b''
    return out


def without_comments(src):
    """The same tokens on the same lines, without comments, indents and empty lines; or src itself."""
    found = tokens(src)
    if not found:
        return src
    small = b''.join((gap if k else b'') + t for k, (t, gap) in enumerate(found)) + b'\n'
    again = tokens(small)
    return small if again and [t for t, _ in again] == [t for t, _ in found] else src


# ---- tools ------------------------------------------------------------------

def run(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], text=True, capture_output=True, encoding='utf-8', errors='replace', **kw)
    if r.returncode:
        raise Problem(f'{Path(str(cmd[0])).name} failed:\n{r.stdout}{r.stderr}')
    return r.stdout


def java_home():
    for j in (os.environ.get('JAVA_HOME'), 'D:/Program Files/Android/Android Studio/jbr',
              'C:/Program Files/Android/Android Studio/jbr', '/opt/android-studio/jbr'):
        if j and (Path(j) / 'bin' / f'java{EXE}').is_file():
            return Path(j) / 'bin'
    if shutil.which('java'):
        return Path(shutil.which('java')).resolve().parent
    raise Problem('no Java runtime found: install one, or set JAVA_HOME')


def android():
    env = os.environ
    for d in (env.get('ANDROID_HOME'), env.get('ANDROID_SDK_ROOT'), Path(env.get('LOCALAPPDATA', '/none')) / 'Android/Sdk',
              Path.home() / 'Android/Sdk', Path.home() / 'Library/Android/sdk'):
        if d and Path(d).is_dir():
            sdk = Path(d)
            break
    else:
        raise Problem('no Android SDK found: install it, or set ANDROID_HOME')

    def newest(folder, wanted):
        found = [p for p in (sdk / folder).glob('*') if (p / wanted).is_file()]
        if not found:
            raise Problem(f'the Android SDK in {sdk} has no {folder} with {wanted}')
        return max(found, key=lambda p: [int(n) for n in re.findall(r'\d+', p.name)])
    tools, platform = newest('build-tools', f'aapt2{EXE}'), newest('platforms', 'android.jar')
    for d, least in (tools, 35), (platform, 36):
        have = re.search(r'\d+', d.name)
        if have and int(have[0]) < least:
            raise Problem(f'{d.parent.name} {d.name} in {sdk} is too old: install {least} or newer')
    return tools, platform / 'android.jar'


# ---- the package ------------------------------------------------------------

def check_kit():
    kit = json.loads((KIT / 'kit.json').read_text())
    for name, want in kit['files'].items():
        p = KIT / name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != want:
            raise Problem(f'this kit is damaged: {name} is missing or was changed')
    return kit


def android_text(s):
    """a string resource: Android's own escapes, then XML's"""
    s = re.sub(r'(["\'\\])', r'\\\1', s)
    return escape('\\' + s if s[0] in '@?' else s)


def manifest(app, work):
    services = json.loads((KIT / 'services.json').read_text())
    used = sorted({s for a in app.apps for s in a[2:]})
    text = (KIT / 'AndroidManifest.xml').read_text()
    for mark, k in (('PERMISSIONS', 0), ('COMPONENTS', 1)):
        lines = sorted({line for s in used for line in services[s][k]}, reverse=True)
        text = text.replace(f'<!--{mark}-->', '\n    '.join(lines))
    text = text.replace('"BUILD"', f'"{app.build}"').replace('"VERSION"', f'"{app.version}"').replace('"ID.', f'"{app.ident}.')
    text = text.replace('ICON', 'android:icon="@drawable/icon"' if app.icon else '')
    (work / 'AndroidManifest.xml').write_text(text, encoding='utf-8')
    shutil.copytree(KIT / 'res', work / 'res')
    strings = work / 'res/values/strings.xml'
    strings.write_text(strings.read_text().replace('APP_NAME', android_text(app.name)), encoding='utf-8')
    if app.icon:
        (work / 'res/drawable-nodpi').mkdir()
        shutil.copyfile(app.icon, work / 'res/drawable-nodpi/icon.png')


def package(app, out, release=False, key=None, alias=None, password=None, target='phone'):
    """Writes the signed package; returns its signer's fingerprint."""
    kit = check_kit()
    (bt, jar), java = android(), java_home()
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        manifest(app, work)
        aapt = bt / f'aapt2{EXE}'
        run(aapt, 'compile', '--dir', work / 'res', '-o', work / 'res.zip')
        run(aapt, 'link', *([] if release else ['--debug-mode']), '-I', jar, '--manifest', work / 'AndroidManifest.xml',
            '--rename-manifest-package', app.ident, '-o', work / 'base.apk', work / 'res.zip')
        listing = []
        with zipfile.ZipFile(work / 'base.apk') as base, zipfile.ZipFile(work / 'unsigned.apk', 'w') as z:
            def add(name, data, kind=zipfile.ZIP_DEFLATED):
                z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, kind)
            for i in base.infolist():
                add(i.filename, base.read(i), i.compress_type)
            add('classes.dex', (KIT / 'classes.dex').read_bytes())
            glon = {n[5:]: KIT / n for n in kit['files'] if n.startswith('glon/')}
            for to, src in [*glon.items(), *app.files.items()]:
                data = src.read_bytes()
                if to.endswith('.glon'):        # only here: the kit's and the developer's files stay as they are
                    data = without_comments(data)
                listing.append(f'{hashlib.sha256(data).hexdigest()} {to}\n')
                add(f'assets/glon/{to}', data)
            add('assets/glon-licence.txt', b'\n'.join((KIT / n).read_bytes() for n in ('NOTICE', 'LICENSE')))
            add('assets/files.txt', ''.join(listing))
            add('assets/apps.txt', ''.join(' '.join(a) + '\n' for a in app.apps))
            for n in kit['files']:
                if n.startswith('lib/') and n.split('/')[1] in TARGETS[target]:
                    add(n, (KIT / n).read_bytes(), zipfile.ZIP_STORED)
        run(bt / f'zipalign{EXE}', '-f', '-P', '16', '4', work / 'unsigned.apk', work / 'aligned.apk')
        signer = [java / f'java{EXE}', '--enable-native-access=ALL-UNNAMED', '-jar', bt / 'lib/apksigner.jar']
        sign = [*signer, 'sign', '--v1-signing-enabled', 'false', '--v2-signing-enabled', 'true',
                '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false', '--ks', key, '--out', work / 'signed.apk']
        if alias:
            sign += ['--ks-key-alias', alias]
        if not release:
            run(*sign, '--ks-pass', 'pass:android', work / 'aligned.apk')
        elif password:
            run(*sign, '--ks-pass', f'file:{password}', work / 'aligned.apk')
        else:       # apksigner asks for the password itself: it never passes through here
            print(f'Signing with {key}', flush=True)
            if subprocess.run([str(c) for c in [*sign, work / 'aligned.apk']]).returncode:
                raise Problem('not signed: see the message above. No package was written')
        said = run(*signer, 'verify', '--print-certs', work / 'signed.apk')
        shutil.copyfile(work / 'signed.apk', out)
    return re.search(r'certificate SHA-256 digest: (\w+)', said)[1], 'CN=Glon debug' in said


# ---- keys -------------------------------------------------------------------

def test_key(path):
    if not path.exists():
        run(java_home() / f'keytool{EXE}', '-genkeypair', '-keystore', path, '-storepass', 'android', '-keypass', 'android',
            '-alias', 'debug', '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000', '-dname', 'CN=Glon debug')
    return path


def in_git(path):
    return any((d / '.git').exists() for d in path.resolve().parents)


def new_key(path, name, password):
    path = Path(path)
    if path.exists():
        raise Problem(f'{path} exists already. It is not replaced: without the old key you could not update your applications')
    if not path.parent.is_dir():
        raise Problem(f'there is no folder {path.parent}')
    if in_git(path):
        raise Problem(f'{path} would be inside a Git repository, where a key can be published by mistake. Choose another folder')
    cmd = [java_home() / f'keytool{EXE}', '-genkeypair', '-keystore', path, '-storetype', 'PKCS12', '-alias', 'app',
           '-keyalg', 'RSA', '-keysize', '4096', '-validity', '10950', '-dname', 'CN=' + re.sub(r'([,+"\\<>;=#])', r'\\\1', name)]
    if password:
        run(*cmd, '-storepass:file', password)
    else:           # keytool asks for the password itself: it never passes through here
        print('Choose a password for the key (6 characters or more). It is asked for twice.', flush=True)
        if subprocess.run([str(c) for c in cmd]).returncode or not path.exists():
            raise Problem('no key was made')
    print(f'{path}: made. Copy it, and keep its password, somewhere safe: Android accepts an update of an application '
          'only with the same key, and nobody can make this key again.')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    if sys.argv[1:2] == ['newkey']:
        a.add_argument('newkey')
        a.add_argument('key')
        a.add_argument('--name', required=True, help='shown in the certificate, which is public')
        a.add_argument('--password-file', help='instead of being asked')
        a = a.parse_args()
        return new_key(a.key, a.name, a.password_file)
    a.add_argument('--version', action='version', version=f'Glon Android kit {json.loads((KIT / "kit.json").read_text())["version"]}')
    a.add_argument('app', help='the description, APP.app')
    a.add_argument('-o', '--out', help='the package to write')
    a.add_argument('--for', dest='target', choices=TARGETS, default='phone',
                   help='phone: 64-bit ARM (the default); emulator: 64-bit Intel and AMD; universal: both')
    a.add_argument('--release', action='store_true', help='for other people: not debuggable, signed with your key')
    a.add_argument('--key', help='your key file, for --release')
    a.add_argument('--alias', help='which key, if the file has several')
    a.add_argument('--password-file', help='instead of being asked')
    a.add_argument('--test-key', default=KIT / 'test.keystore', help=argparse.SUPPRESS)
    a = a.parse_args()
    if a.release and not a.key:
        raise Problem('--release needs --key FILE. Make one with: glonapk.py newkey FILE --name "Your Name"')
    if a.key and not a.release:
        raise Problem('--key is for --release')
    if a.key and not Path(a.key).is_file():
        raise Problem(f'there is no key file {a.key}')
    app = describe(a.app)
    out = Path(a.out or Path(a.app).with_name(f'{Path(a.app).stem}-{app.version}{"" if a.target == "phone" else "-" + a.target}{"" if a.release else "-test"}.apk'))
    if not out.parent.is_dir():
        raise Problem(f'there is no folder {out.parent}')
    signer, is_test = package(app, out, a.release, a.key or test_key(Path(a.test_key)), a.alias, a.password_file, a.target)
    if a.release and is_test:
        out.unlink()
        raise Problem(f'{a.key} is a test key, whose password is public. Make your own with newkey')
    print(f'{out}: {out.stat().st_size:,} bytes; {app.name}, {app.ident}, version {app.version} (build {app.build})')
    print(f'for {a.target}: {" and ".join(TARGETS[a.target])}, Android 11 or newer')
    print(f'services: {" ".join(app.apps[0][2:]) or "none"}; {len(app.files)} files of its own')
    print(f'signed with {"your key" if a.release else "a test key, for testing only"}: {signer}')


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):     # a console may lack the letters of an application's name
        stream.reconfigure(errors='backslashreplace')
    try:
        main()
    except Problem as e:
        sys.exit(f'glonapk: {e}')
