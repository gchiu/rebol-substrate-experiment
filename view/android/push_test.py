#!/usr/bin/env python3
"""GL-ANDROID-PUSH: the connection of push against a stand-in for an ntfy server on this computer. No device, no network.

    python view/android/push_test.py [--faults [WORD]]     needs a JDK 17 or newer

--faults also breaks the code on purpose, in copies, and expects a failure each time; with WORD,
only those where the code has it.
"""
import sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from net_test import HERE, call, certificate, signed

NAMES = ('Fetch', 'PushTransport', 'NtfyStream', 'Json', 'Push')
FAULTS = [
    ('Push', '|| m.time < begun() - EARLY', '', 'missed'),
    ('NtfyStream', 'if ("1".equals(', 'if ("x".equals(', 'missed'),
    ('NtfyStream', 'setInstanceFollowRedirects(false)', 'setInstanceFollowRedirects(true)', 'waits'),
    ('NtfyStream', 'if (!key.isEmpty())', 'if (false)', 'missed'),
    ('NtfyStream', 'if (code != 200)', 'if (code >= 500)', 'waits'),
    ('NtfyStream', 'if (line.size() > LINE)', 'if (false)', 'refused'),
    ('NtfyStream', 'e.getClass().getSimpleName()', 'e + address', 'refused'),
    ('NtfyStream', 'c.setReadTimeout(silentMillis)', 'c.setReadTimeout(0)', 'silent'),
    ('NtfyStream', 'if (!ID.matcher(id).matches()) return null;', '', 'refused'),
    ('NtfyStream', 'if (connection != null) connection.disconnect();', '', 'waits'),
    ('Json', 'if (depth > DEEP)', 'if (false)', 'refused'),
    ('Push', 'boolean known = seen.contains(m.id) ||', 'boolean known =', 'missed'),
    ('Push', '|| !m.mark.isEmpty() && seen.contains(m.mark)', '', 'missed'),
    ('Push', 'KEPT = 1000;', 'KEPT = 60;', 'missed'),
    ('Push', 'else out.show(m);', 'if (!known) { keep("since", m.id, "seen", String.join(" ", seen) + " " + m.id); out.show(m); }', 'silent'),
    ('Push', 'keep("since", m.id, "seen"', 'keep("sinc", m.id, "seen"', 'missed'),
    ('Push', 'wait = Math.min(wait * 2, longest)', 'wait = first', 'waits'),
    ('Push', 'Math.min(wait * 2, longest)', 'wait * 2', 'waits'),
    ('Push', '!stopped && !hurry && (left', '!stopped && (left', 'waits'),
    ('Push', 'now - last > GAP', 'false', 'waits'),
    ('Push', 'clock.getAsLong() - alive > silent', 'false', 'silent'),
    ('Push', 'if (dead) networkChanged();', 'networkChanged();', 'silent'),
]


def build(d, source, name):
    out = d / name
    out.mkdir()
    for n, s in source.items():
        (out / f'{n}.java').write_text(s, encoding='utf-8')
    r = call('javac', '--release', '17', '-encoding', 'UTF-8', '--add-modules', 'jdk.httpserver', '-d', out, *(out / f'{n}.java' for n in source), HERE / 'push_test/PushTest.java')
    if r.returncode:
        return 99, r.stdout + r.stderr
    return 0, ''


def run(d, name, part):
    out = d / name
    r = call('java', '-Xmx128m', '-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', f'-Djavax.net.ssl.trustStore={d / "trust.p12"}', '-Djavax.net.ssl.trustStorePassword=testing', '-cp', out,
             'org.glon.view.PushTest', *(d / f'{n}.p12' for n in ('good', 'stranger', 'other', 'expired')), part)
    return r.returncode, r.stdout + r.stderr


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    source = {n: (HERE / f'java/org/glon/view/{n}.java').read_text(encoding='utf-8') for n in NAMES}
    for n, a, _, _ in FAULTS:
        assert source[n].count(a) == 1, (n, a, source[n].count(a))
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        certificate(d, 'good', 'dns:localhost', True)
        certificate(d, 'stranger', 'dns:localhost', False)
        certificate(d, 'other', 'dns:elsewhere.example', True)
        certificate(d, 'ca', 'dns:ca.example', True, '-ext', 'bc:c')
        signed(d, 'expired', '-startdate', '-10d', '-validity', '5')
        code, said = build(d, source, 'whole')
        print(said, end='')
        with ThreadPoolExecutor(4) as pool:
            if not code:
                for c, said in pool.map(lambda p: run(d, 'whole', p), ('missed', 'silent', 'waits', 'refused')):
                    print(said.strip(), flush=True)
                    code |= c
            if code == 0 and '--faults' in sys.argv:
                chosen = [f for f in FAULTS if sys.argv[-1] == '--faults' or sys.argv[-1] in f[1]]

                def broken(k):
                    n, a, b, part = chosen[k]
                    c, s = build(d, {**source, n: source[n].replace(a, b)}, f'fault{k}')
                    return (c, s) if c else run(d, f'fault{k}', part)
                found = 0
                for (n, a, _, _), (c, s) in zip(chosen, pool.map(broken, range(len(chosen)))):
                    found += c == 1
                    if c != 1:
                        print(f'NOT NOTICED ({c}) {s[:300]}', n, a, flush=True)
                    code |= c != 1
                print(f'{found} of {len(chosen)} faults noticed')
    sys.exit(code)


if __name__ == '__main__':
    main()
