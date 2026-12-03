#!/usr/bin/env python3
"""Focused issue #10 scenarios: unbound words, SIN!, and judge.

Run against the W5.10 baseline with:

    python3 tests/issue-10-unbound/run.py --glon ./glon --expect current

Run against a candidate fix with:

    python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed

`current` documents the published baseline behaviour. `fixed` is the proposed
behaviour from docs/design/GLON-ISSUE-10-UNBOUND-WORD.md. The fixed get/getword
cases require the checked lookup correction for GET-WORD and the prelude `get`
wrapper; see that report.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]

CURRENT = {
    "shallow_judge": (1, ["BEFORE", "halted (no SIN!"], ["CAUGHT", "AFTER"]),
    "nested_judge": (1, ["BEFORE", "halted (no SIN!"], ["CAUGHT", "AFTER"]),
    "inert_block": (0, ["LOADED-ONLY"], []),
    "literal_block": (1, ["LOADED", "halted (no SIN!"], ["CAUGHT", "AFTER"]),
    "no_judge": (1, ["BEFORE", "halted (no SIN!"], ["AFTER", "unbound-word"]),
    "getword_judge": (1, ["BEFORE", "halted (no SIN!"], ["CAUGHT", "AFTER"]),
    "get_judge": (1, ["BEFORE", "halted (no SIN!"], ["CAUGHT", "AFTER"]),
    "recovery": (0, ["CAUGHT demo deep", "42", "AFTER"], []),
    "nested_judge_sin": (0, ["OUTER-CAUGHT", "AFTER"], []),
    "bound_minus_one": (0, ["-1", "0", "AFTER"], []),
    "task_judge": (1, ["halted (no SIN!"], ["TASK-CAUGHT", "MAIN-AFTER"]),
    "task_no_judge": (1, ["halted (no SIN!"], ["TASK-ERROR", "MAIN-AFTER"]),
    "task_control": (0, ["TASK-CAUGHT", "MAIN-AFTER"], []),
    "task_boundary": (0, ["MAIN-NOT-SIN", "TASK-ERROR", "AFTER"], []),
}

FIXED = {
    "shallow_judge": (0, ["CAUGHT unbound-word mold ARG-NONE", "AFTER"], ["NOT-SIN", "halted"]),
    "nested_judge": (0, ["CAUGHT unbound-word mold", "AFTER"], ["NOT-SIN", "halted"]),
    "inert_block": (0, ["LOADED-ONLY"], []),
    "literal_block": (0, ["LOADED", "CAUGHT unbound-word mold", "AFTER"], ["halted"]),
    "no_judge": (1, ["uncaught", "unbound-word", "mold"], ["halted (no SIN!", "AFTER"]),
    "getword_judge": (0, ["CAUGHT unbound-word mold", "AFTER"], ["NOT-SIN", "halted"]),
    "get_judge": (0, ["CAUGHT unbound-word mold", "AFTER"], ["NOT-SIN", "halted"]),
    "recovery": (0, ["CAUGHT demo deep", "42", "AFTER"], []),
    "nested_judge_sin": (0, ["OUTER-CAUGHT", "AFTER"], []),
    "bound_minus_one": (0, ["-1", "0", "AFTER"], []),
    "task_judge": (0, ["TASK-CAUGHT unbound-word mold", "TASK-AFTER", "MAIN-AFTER"], []),
    "task_no_judge": (0, ["TASK-ERROR unbound-word mold", "MAIN-AFTER"], []),
    "task_control": (0, ["TASK-CAUGHT", "MAIN-AFTER"], []),
    "task_boundary": (0, ["MAIN-NOT-SIN", "TASK-ERROR", "AFTER"], []),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--expect", choices=("current", "fixed"), default="current")
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--only", default="", help="comma-separated scenario names")
    args = ap.parse_args()

    glon = pathlib.Path(args.glon).resolve()
    if not glon.is_file():
        sys.exit(f"missing glon executable: {glon}")
    expected = CURRENT if args.expect == "current" else FIXED
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    failures = []

    for name in expected:
        if only and name not in only:
            continue
        script = HERE / f"{name}.glon"
        try:
            p = subprocess.run(
                [str(glon), str(script)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=args.timeout,
            )
            rc, out = p.returncode, p.stdout + p.stderr
        except subprocess.TimeoutExpired as exc:
            rc = "timeout"
            out = ((exc.stdout or "") + (exc.stderr or ""))
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")

        want_rc, contains, absent = expected[name]
        problems = []
        if rc != want_rc:
            problems.append(f"rc {rc!r}, expected {want_rc!r}")
        for needle in contains:
            if needle not in out:
                problems.append(f"missing {needle!r}")
        for needle in absent:
            if needle in out:
                problems.append(f"unexpected {needle!r}")

        if problems:
            failures.append(name)
            print(f"FAIL: {name}: {'; '.join(problems)}")
            print("  output:")
            for line in out.rstrip().splitlines():
                print("    " + line)
        else:
            print(f"PASS: {name}")

    total = sum(1 for n in expected if not only or n in only)
    if failures:
        print(f"\nISSUE10 {args.expect.upper()} FAIL: {len(failures)}/{total} scenarios failed")
        return 1
    print(f"\nISSUE10 {args.expect.upper()} PASS: {total}/{total} scenarios passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
