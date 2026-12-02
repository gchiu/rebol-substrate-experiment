#!/usr/bin/env python3
"""M10: task stack-exhaustion recovery (CLI).

Runs the repeated-recovery task and checks that it prints every marker and
never halts the machine.  The HTTP acceptance lives in http_exhaustion.py.
"""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "tests" / "glon-worlds-m10" / "depth-recover.glon"
MARKERS = [
    "M10_REPEAT_OK",
    "M10_WORK_OK",
    "M10_SIN_OK",
    "M10_ISOLATION_OK",
]


def main():
    fails = []
    try:
        p = subprocess.run([str(ROOT / "glon"), "--host-bridge", "native",
                            str(APP)],
                           cwd=str(ROOT), capture_output=True, text=True,
                           timeout=60)
        out = p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "")
        fails.append("recovery task hung")
        p = None

    for marker in MARKERS:
        if marker in out:
            print("PASS:", marker)
        else:
            fails.append("missing %s" % marker)
    if "[dump]" in out or "halted" in out:
        fails.append("recovery task produced a machine fail-stop")
    if p is not None and p.returncode != 0:
        fails.append("recovery task exited %d" % p.returncode)
    if "BAD" in out:
        fails.append("recovery task printed a BAD marker")

    for f in fails:
        print("FAIL:", f)
    print("M10_DEPTH PASS" if not fails else "M10_DEPTH FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
