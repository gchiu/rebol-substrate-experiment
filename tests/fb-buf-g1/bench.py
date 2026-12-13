#!/usr/bin/env python3
"""GLON-FIREBIRD-WIRE-02 x GLON-BUFFER-01 packet-construction benchmark.

Usage: bench.py <glon> <buf.glon> [label]

The binary must be built with MODULES=tcp,firebird,loop on
MEM_PROFILE=general (or wider).  Times are whole-process wall clock and
include startup; the startup row is the baseline.  Not a gate.
"""

import os
import subprocess
import sys
import tempfile
import time

GLON = os.path.abspath(sys.argv[1])
BUF = os.path.abspath(sys.argv[2])
LBL = sys.argv[3] if len(sys.argv) > 3 else ""
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIBS = [os.path.join(ROOT, "glon-lib", n) for n in
        ("strings-ext.glon", "loop.glon", "bin.glon", "tcp.glon", "fb.glon")]
LIBS += [BUF,
         os.path.join(ROOT, "modules", "firebird.glon"),
         os.path.join(ROOT, "tests", "fb-buf-g1", "benchlib.glon")]

DB = "/var/tmp/fb5/test.fdb"
U = "SYSDBA"
H = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

CASES = [
    ("startup", "x: 0"),
    ("connect s/+ x3000",
     'i: 0 loop/repeat 3000 [ x: fdb/connect-packet "%s" "%s" "%s" i: + i 1 ]' % (DB, U, H)),
    ("connect buf x3000",
     'i: 0 loop/repeat 3000 [ x: fbt/connect "%s" "%s" "%s" i: + i 1 ]' % (DB, U, H)),
    ("4KiB u32be s/+ x20",
     'j: 0 loop/repeat 20 [ x: "" i: 0 loop/repeat 1024 '
     '[ x: s/+ x bin/u32be i i: + i 1 ] j: + j 1 ]'),
    ("4KiB u32be buf x20",
     'j: 0 loop/repeat 20 [ b: buf/make 4096 i: 0 loop/repeat 1024 '
     '[ buf/append b bin/u32be i i: + i 1 ] x: buf/freeze b j: + j 1 ]'),
    ("16KiB u32be s/+ x1",
     'x: "" i: 0 loop/repeat 4096 [ x: s/+ x bin/u32be i i: + i 1 ]'),
    ("16KiB u32be buf x5",
     'j: 0 loop/repeat 5 [ b: buf/make 16384 i: 0 loop/repeat 4096 '
     '[ buf/append b bin/u32be i i: + i 1 ] x: buf/freeze b j: + j 1 ]'),
    ("64KiB single append x50",
     'p: bin/zeros 65536 i: 0 loop/repeat 50 '
     '[ b: buf/make 65536 buf/append b p x: buf/freeze b i: + i 1 ]'),
    ("64KiB byte-by-byte x1",
     'b: buf/make 65536 loop/repeat 65536 [ buf/byte b 7 ] x: buf/freeze b'),
    ("64KiB freeze+hex x5",
     'p: bin/zeros 65536 i: 0 loop/repeat 5 '
     '[ b: buf/make 65536 buf/append b p f: buf/freeze b h: buf/hex f i: + i 1 ]'),
    ("64KiB bin/hex x1", 'h: bin/hex bin/zeros 65536'),
    ("64KiB bin/unhex x1", 'h: buf/hex bin/zeros 65536 x: bin/unhex h'),
    ("64KiB buf/unhex x1", 'h: buf/hex bin/zeros 65536 x: buf/unhex h'),
]


def main():
    tmp = tempfile.mkdtemp(prefix="glon-fbbench-")
    path = os.path.join(tmp, "p.glon")
    try:
        for name, script in CASES:
            with open(path, "w") as f:
                f.write(script + "\n")
            t0 = time.monotonic()
            p = subprocess.run([GLON] + LIBS + [path],
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, text=True)
            dt = time.monotonic() - t0
            if p.returncode != 0:
                print("%s %s: FAILED rc=%d %s" % (LBL, name, p.returncode,
                                                   p.stderr.strip()[:200]))
            else:
                print("%s %s: %.2f s" % (LBL, name, dt))
    finally:
        try:
            os.unlink(path)
            os.rmdir(tmp)
        except OSError:
            pass


if __name__ == "__main__":
    main()
