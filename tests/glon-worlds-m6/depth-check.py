#!/usr/bin/env python3
"""M6: task-depth boundary.  Unbounded recursion must terminate promptly;
loop/repeat at the same volume must complete inside a task."""

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def run(argv, timeout):
    try:
        p = subprocess.run(argv, cwd=str(ROOT), capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "")
        return None, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    args = ap.parse_args()
    fails = []

    rc, out = run([args.glon, "--host-bridge", "native",
                   str(ROOT / "tests/glon-worlds-m6/depth-bounded.glon")], 20)
    if rc != 0 or "BOUNDED=5000" not in out:
        fails.append("bounded loop: rc=%r out=%r" % (rc, out[-400:]))
    else:
        print("PASS: loop/repeat 5000 completed inside a task")

    rc, out = run([args.glon, "--host-bridge", "native",
                   str(ROOT / "tests/glon-worlds-m6/depth-grow.glon")], 20)
    if rc is None:
        fails.append("unbounded recursion hung past the timeout")
    elif "DEPTH_SIN" in out:
        print("PASS: unbounded task recursion stopped with a SIN!")
    elif rc != 0 and ("halted" in out or "[dump]" in out):
        print("PASS: unbounded task recursion stopped with a machine fail-stop")
    else:
        fails.append("unbounded recursion outcome rc=%r out=%r" % (rc, out[-400:]))

    for f in fails:
        print("FAIL:", f)
    print("M6_DEPTH PASS" if not fails else "M6_DEPTH FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
