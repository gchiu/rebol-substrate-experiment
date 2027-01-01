#!/usr/bin/env python3
"""GL-ANDROID-NET: Fetch.java against TLS servers on this computer. No device, no network.

    python view/android/net_test.py [--faults]     needs a JDK 17 or newer

--faults also breaks Fetch.java on purpose, in a copy, and expects a failure.
"""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
JDKS = (os.environ.get('JAVA_HOME') or '/none', 'D:/Program Files/Android/Android Studio/jbr', 'C:/Program Files/Android/Android Studio/jbr')
BIN = next((Path(j) / 'bin' for j in JDKS if (Path(j) / 'bin').is_dir()), None) or Path(shutil.which('javac') or sys.exit('a JDK was not found (set JAVA_HOME)')).parent
EXE = '.exe' if os.name == 'nt' else ''
FAULTS = [('setInstanceFollowRedirects(false)', 'setInstanceFollowRedirects(true)'), ('LIMIT) return', 'LIMIT * 100) return'),
          ('if (System.nanoTime() > end)', 'if (false)'), ('if (code != 200)', 'if (code >= 500)'), ('if (!key.isEmpty())', 'if (false)'),
          ('.newDecoder().decode(ByteBuffer.wrap(all.toByteArray()))', '.decode(ByteBuffer.wrap(all.toByteArray()))'),
          ('c.getContentLengthLong() != all.size()', 'false'), ('x >= 32 && x != 127', 'true'), ('e.getClass().getSimpleName()', 'e + address'), ('u.getRawUserInfo() != null', 'false'),
          ('if (connection != null) connection.disconnect();', '')]


def call(name, *a):
    return subprocess.run([str(BIN / (name + EXE)), *map(str, a)], capture_output=True, text=True, encoding='utf-8', timeout=100)


def certificate(d, name, san, trusted, *more):
    p = ('-storepass', 'testing')
    r = call('keytool', '-genkeypair', '-keystore', d / f'{name}.p12', '-storetype', 'PKCS12', *p, '-alias', name, '-keyalg', 'EC', '-dname', f'CN={name}', '-ext', f'san={san}', *more)
    assert r.returncode == 0, r.stdout + r.stderr
    if trusted:
        call('keytool', '-exportcert', '-keystore', d / f'{name}.p12', *p, '-alias', name, '-file', d / f'{name}.cer')
        r = call('keytool', '-importcert', '-noprompt', '-keystore', d / 'trust.p12', '-storetype', 'PKCS12', *p, '-alias', name, '-file', d / f'{name}.cer')
        assert r.returncode == 0, r.stdout


def signed(d, name, *more):
    """a certificate for localhost from an authority that is trusted"""
    p = ('-storepass', 'testing', '-storetype', 'PKCS12')
    ca, own = ('-keystore', d / 'ca.p12', '-alias', 'ca'), ('-keystore', d / f'{name}.p12', '-alias', name)
    certificate(d, name, 'dns:localhost', False)
    for args in (('-certreq', *own, '-file', d / f'{name}.csr'),
                 ('-gencert', *ca, '-infile', d / f'{name}.csr', '-outfile', d / f'{name}.cer', '-ext', 'san=dns:localhost', *more),
                 ('-importcert', '-noprompt', '-keystore', d / f'{name}.p12', '-alias', 'ca', '-file', d / 'ca.cer'),
                 ('-importcert', '-noprompt', *own, '-file', d / f'{name}.cer')):
        r = call('keytool', *args, *p)
        assert r.returncode == 0, r.stdout


def run(d, source, name):
    out = d / name
    out.mkdir()
    (out / 'Fetch.java').write_text(source, encoding='utf-8')
    r = call('javac', '--release', '17', '-encoding', 'UTF-8', '--add-modules', 'jdk.httpserver', '-d', out, out / 'Fetch.java', HERE / 'net_test/FetchTest.java')
    if r.returncode:
        return 99, r.stdout + r.stderr
    r = call('java', '-Xmx128m', '-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', f'-Djavax.net.ssl.trustStore={d / "trust.p12"}', '-Djavax.net.ssl.trustStorePassword=testing', '-cp', out,
             'org.glon.view.FetchTest', *(d / f'{n}.p12' for n in ('good', 'stranger', 'other', 'expired', 'current')))
    return r.returncode, r.stdout + r.stderr


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    source = (HERE / 'java/org/glon/view/Fetch.java').read_text(encoding='utf-8')
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        certificate(d, 'good', 'dns:localhost', True)
        certificate(d, 'stranger', 'dns:localhost', False)
        certificate(d, 'other', 'dns:elsewhere.example', True)
        certificate(d, 'ca', 'dns:ca.example', True, '-ext', 'bc:c')
        signed(d, 'current', '-validity', '5')
        signed(d, 'expired', '-startdate', '-10d', '-validity', '5')
        code, said = run(d, source, 'whole')
        print(said.strip())
        if code == 0 and '--faults' in sys.argv:
            def broken(k):
                a, b = FAULTS[k]
                assert source.count(a) == 1, a
                return run(d, source.replace(a, b), f'fault{k}')
            with ThreadPoolExecutor(3) as pool:
                for (a, _), (c, s) in zip(FAULTS, pool.map(broken, range(len(FAULTS)))):
                    print('noticed' if c == 1 else f'NOT NOTICED ({c}) {s[:200] if c == 99 else ""}', a)
                    code |= c != 1
    sys.exit(code)


if __name__ == '__main__':
    main()
