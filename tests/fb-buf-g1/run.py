#!/usr/bin/env python3
"""Firebird packet construction with the published GLON-BUFFER-01 library.

Usage: run.py <glon> <buf.glon> [--live]

<glon> must be built with MODULES=tcp,firebird,loop (MEM_PROFILE=general or
wider).  <buf.glon> is the published modules/buf.glon from the buffer branch;
it is a dependency of this test, not copied into this repository.

The packet checks compare buf-built Firebird packets with the driver's
bin/xdr + s/+ builders and need no server.  --live also overrides the driver's
packet builders with the buf versions and runs connect -> SELECT 1 -> commit
-> detach against the local oracle (127.0.0.1:3051, /var/tmp/fb5/test.fdb).
"""

import os
import subprocess
import sys

GLON = os.path.abspath(sys.argv[1])
BUF = os.path.abspath(sys.argv[2])
LIVE = "--live" in sys.argv[3:]
ADAPTER = "--adapter" in sys.argv[3:]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "tests", "fb-buf-g1")
LIBS = [os.path.join(ROOT, "glon-lib", n) for n in
        ("strings-ext.glon", "loop.glon", "bin.glon", "tcp.glon", "fb.glon")]
BASE = LIBS + [BUF, os.path.join(ROOT, "modules", "firebird.glon")]
BENCH = BASE + [os.path.join(HERE, "benchlib.glon")]
ADAPT = BASE + [os.path.join(ROOT, "modules", "firebird-buf.glon")]


def run(script, tcp=False, adapter=False):
    args = [GLON]
    if tcp:
        args += ["--allow-tcp", "--tcp-allow-host", "127.0.0.1",
                 "--tcp-allow-port", "3051"]
    args += (ADAPT if adapter else BENCH) + [script]
    p = subprocess.run(args, cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


def main():
    fails = 0
    rc, out, err = run(os.path.join(HERE, "packets.glon"))
    ok = (rc == 0 and "FB-BUF-TESTS PASS" in out and "FAIL " not in out
          and "halted" not in err)
    print(("PASS" if ok else "FAIL"),
          "buffer-built Firebird packets: rc=%d" % rc)
    if not ok:
        fails += 1
        print(out[-3000:])
        print(err[-1000:])

    if LIVE:
        script = "live-adapter.glon" if ADAPTER else "live.glon"
        rc, out, err = run(os.path.join(HERE, script), tcp=True, adapter=ADAPTER)
        ok = (rc == 0 and "BUF-VAL=1" in out and "BUF-COMMITTED" in out
              and "BUF-CLOSED" in out and "halted" not in err)
        print(("PASS" if ok else "FAIL"),
              "live buf-built connect/auth/attach (%s): rc=%d" % (script, rc))
        if not ok:
            fails += 1
            print(out[-2000:])
            print(err[-1000:])

    print("fb-buf: %s" % ("all checks passed" if not fails else "FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
