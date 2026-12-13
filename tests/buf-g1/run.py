#!/usr/bin/env python3
"""GLON-BUFFER-02 acceptance: the bounded byte buffer and the hex codecs.

1. The six vector parts (166 checks): construction, append/byte/u16be/u16le/
   u32be, skip and pad (zero-filled), reset, patch and patch-u32be, buf/at,
   capacity and argument errors in the 'buf <class> <operation> contract, use
   after freeze, freeze handover and copy, the 64 KiB maximum, garbage
   collection while a buffer is live, reclamation and non-reuse after freeze,
   buf/hex and buf/unhex against bin/hex and bin/unhex for every byte value
   (and the 128 KiB output of a 64 KiB input), forged buffer blocks around
   ordinary strings (refused by every operation, the strings unchanged),
   aliases, the privileged words, and altered object and storage metadata.
2. Managed-heap exhaustion: keeping 64 KiB buffers live until the heap cannot
   hold another is a machine fail-stop (not a SIN!) after the 15th on the
   1M-cell heap -- recorded, so a change in that behaviour is noticed.

Usage: run.py <glon>   (MODULES=loop or wider, MEM_PROFILE=general or server-https)
"""
import os
import subprocess
import sys

GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./glon")
if not os.path.exists(GLON) and os.path.exists(GLON + ".exe"):
    GLON += ".exe"  # Windows (MinGW) builds glon.exe
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
LIBS = [os.path.join(ROOT, "glon-lib", n) for n in
        ("strings-ext.glon", "loop.glon", "bin.glon", "buf.glon", "buf-hex.glon")]
PARTS = [os.path.join(HERE, "part%d.glon" % i) for i in (1, 2, 3, 4, 5, 6)]
EXPECTED = 166


def main():
    fails = 0
    p = subprocess.run([GLON] + LIBS + PARTS, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True, timeout=300)
    lines = p.stdout.strip().splitlines()
    count = int(lines[-1]) if lines and lines[-1].strip().isdigit() else 0
    ok = (p.returncode == 0 and "BUF-TESTS PASS" in p.stdout and "FAIL " not in p.stdout
          and count == EXPECTED and "halted" not in p.stderr and "parse error" not in p.stderr)
    print(("PASS" if ok else "FAIL"), "buffer vectors: rc=%d checks=%d expected=%d"
          % (p.returncode, count, EXPECTED))
    if not ok:
        fails += 1
        print("--- stdout\n" + p.stdout[-3000:] + "\n--- stderr\n" + p.stderr[-3000:])

    x = subprocess.run([GLON] + LIBS + [os.path.join(HERE, "exhaust.glon")],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=300)
    made = [l for l in x.stdout.splitlines() if l.startswith("made ")]
    ok = x.returncode != 0 and "halted" in x.stderr and "all made" not in x.stdout and len(made) >= 1
    print(("PASS" if ok else "FAIL"),
          "heap exhaustion is a fail-stop after %d live 64 KiB buffers (rc=%d)" % (len(made), x.returncode))
    if not ok:
        fails += 1
        print("--- stdout\n" + x.stdout[-2000:] + "\n--- stderr\n" + x.stderr[-2000:])
    print("buf: %s" % ("all checks passed" if not fails else "FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
