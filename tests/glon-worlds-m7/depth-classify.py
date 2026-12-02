#!/usr/bin/env python3
"""M7/M10: classify task-depth outcomes.

Both the simple recovery case and the post-SIN work case must produce a
controlled SIN! every time.  A machine fail-stop is NOT a successful recovery.

M10 note: the original introspection variant used `mold`, which is not a Glon
word.  Its fail-stop reproduced identically in a shallow task, so it tested a
word-lookup fault rather than stack recovery.  The variant now uses real
vocabulary and asserts repeated recovery.
"""

import argparse
import collections
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def run(glon, app, timeout=15):
    try:
        p = subprocess.run([glon, "--host-bridge", "native", str(app)],
                           cwd=str(ROOT), capture_output=True, text=True,
                           timeout=timeout)
        return "out", p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "")
        return "timeout", None, out


def classify(out):
    if "DEPTH_SIN" in out:
        return "controlled-sin"
    # M10: the corrected introspection variant proves both recoveries and the
    # expected id; a wrong id must not be counted as a controlled recovery.
    if "ID=stack-exhausted" in out and "ID2=stack-exhausted" in out:
        return "controlled-sin"
    if "[dump]" in out or "halted" in out:
        return "machine-fail-stop"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--runs", type=int, default=10)
    args = ap.parse_args()
    fails = []

    simple = collections.Counter()
    for _ in range(args.runs):
        kind, rc, out = run(args.glon, ROOT / "tests/glon-worlds-m6/depth-grow.glon")
        simple[classify(out) if kind == "out" else "hang"] += 1
        if kind == "timeout":
            fails.append("simple depth run hung")
    print("simple depth outcomes:", dict(simple))
    if simple["controlled-sin"] != args.runs:
        fails.append("simple depth did not recover with a SIN! every time: %s"
                     % dict(simple))

    intro = collections.Counter()
    for _ in range(args.runs):
        kind, rc, out = run(args.glon, ROOT / "tests/glon-worlds-m7/depth-introspect.glon")
        intro[classify(out) if kind == "out" else "hang"] += 1
        if kind == "timeout":
            fails.append("post-SIN work hung")
    print("post-SIN work outcomes:", dict(intro))
    if intro["controlled-sin"] != args.runs:
        fails.append("post-SIN work did not recover with a SIN! every time: %s"
                     % dict(intro))
    if intro["hang"]:
        fails.append("post-SIN work hung")

    for f in fails:
        print("FAIL:", f)
    print("M7_DEPTH_CLASSIFY PASS" if not fails else "M7_DEPTH_CLASSIFY FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
