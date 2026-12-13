#!/usr/bin/env python3
"""GLON-BIN-01 acceptance: run the three bounded binary-dialect vectors."""
import os
import subprocess
import sys

GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./glon")
if not os.path.exists(GLON) and os.path.exists(GLON + ".exe"):
    GLON += ".exe"  # Windows (MinGW) builds glon.exe
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [os.path.join(ROOT, "glon-lib", "strings-ext.glon"),
         os.path.join(ROOT, "glon-lib", "loop.glon"),
         os.path.join(ROOT, "glon-lib", "bin.glon"),
         os.path.join(HERE, "part1.glon"),
         os.path.join(HERE, "part2.glon"),
         os.path.join(HERE, "part3.glon")]
EXPECTED = 66


def main():
    if not os.access(GLON, os.X_OK):
        print("missing binary:", GLON)
        return 2
    p = subprocess.run([GLON] + FILES, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True, timeout=60)
    out, err = p.stdout, p.stderr
    bad = (p.returncode != 0 or "BIN-TESTS PASS" not in out
           or "FAIL " in out or "parse error" in err or "halted" in err)
    count = 0
    lines = out.strip().splitlines()
    if lines and lines[-1].strip().isdigit():
        count = int(lines[-1].strip())
    if count != EXPECTED:
        bad = True
    print(("PASS" if not bad else "FAIL"),
          f"bin dialect: rc={p.returncode} checks={count} expected={EXPECTED}")
    if bad:
        print("--- stdout\n" + out)
        print("--- stderr\n" + err)

    adv = subprocess.run([GLON] + FILES[:3] + [os.path.join(HERE, "adv.glon")],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, timeout=60)
    adv_ok = (adv.returncode == 0 and "ADV PASS" in adv.stdout
              and "ADV-FAIL" not in adv.stdout and "ADV FAIL" not in adv.stdout
              and ("32" in adv.stdout.splitlines()[-1:] or "32" in adv.stdout))
    print(("PASS" if adv_ok else "FAIL"),
          f"adversarial bounds/types: rc={adv.returncode}")
    if not adv_ok:
        print("--- stdout\n" + adv.stdout)
        print("--- stderr\n" + adv.stderr)
    return 0 if (not bad and adv_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
