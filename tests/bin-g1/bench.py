#!/usr/bin/env python3
"""GLON-TCP-03A B6: hex/unhex scaling at 1, 4, 16, 32 and 64 KiB.

The absolute times are -O0 serialized-evaluator measurements.  The check is
approximately linear scaling (64x bytes must stay far below the 4096x a
quadratic implementation would show).
"""
import os
import subprocess
import sys
import tempfile
import time

GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./glon")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIBS = [os.path.join(ROOT, "glon-lib", "strings-ext.glon"),
        os.path.join(ROOT, "glon-lib", "loop.glon"),
        os.path.join(ROOT, "glon-lib", "bin.glon")]
SIZES = [1024, 4096, 16384, 32768, 65536]
TMP = "/var/tmp" if os.path.isdir("/var/tmp") else tempfile.gettempdir()


def run(src):
    fd, path = tempfile.mkstemp(prefix="glon-bench-", suffix=".glon", dir=TMP)
    with os.fdopen(fd, "w") as f:
        f.write(src)
    try:
        t = time.monotonic()
        p = subprocess.run([GLON] + LIBS + [path], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=180)
        return time.monotonic() - t, p.returncode, p.stderr
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def main():
    hex_t, unhex_t = [], []
    for n in SIZES:
        dt, rc, err = run(
            f"bin-s: bin/zeros {n}\n"
            "bin-h: bin/hex bin-s\n"
            "s/print s/from-int s/length bin-h\n")
        if rc != 0:
            print("FAIL hex", n, err)
            return 1
        hex_t.append(dt)
        dt, rc, err = run(
            f"bin-s: bin/zeros {n}\n"
            "bin-h: bin/hex bin-s\n"
            "bin-u: bin/unhex bin-h\n"
            "s/print s/from-int s/length bin-u\n")
        if rc != 0:
            print("FAIL unhex", n, err)
            return 1
        unhex_t.append(dt)
    print("KiB   hex_s  unhex_s")
    for n, h, u in zip(SIZES, hex_t, unhex_t):
        print(f"{n // 1024:4d}  {h:6.2f}  {u:7.2f}")
    hx = hex_t[-1] / hex_t[0]
    ux = unhex_t[-1] / unhex_t[0]
    print(f"ratios 64KiB/1KiB: hex {hx:.1f}x unhex {ux:.1f}x (quadratic 4096x)")
    ok = hx < 100.0 and ux < 100.0
    print("PASS approximately linear" if ok else "FAIL non-linear scaling")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
