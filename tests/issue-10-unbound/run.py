#!/usr/bin/env python3
"""Focused issue #10 scenarios: unbound words, SIN!, and judge.

Run against the W5.10 baseline with:

    python3 tests/issue-10-unbound/run.py --glon ./glon --expect current

Run against a corrected build with:

    python3 tests/issue-10-unbound/run.py --glon ./glon --expect fixed

`current` documents the published baseline behaviour. `fixed` is the implemented
behaviour; GET-WORD and the prelude `get` share the same value-mode `LOOKUP`
check, so no separate wrapper is needed.

The task scenarios need a profile whose code region can load `task.glon`.
The constrained 64K profile cannot, including on the unmodified baseline.
Use `--group core` for a constrained build and `--group task` for a task build
(for example `make glon MODULES=task MEM_PROFILE=server-https`). `--group all`
is the default and requires the task-capable build.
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

TASK_SCENARIOS = {"task_judge", "task_no_judge", "task_boundary", "task_control"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    ap.add_argument("--expect", choices=("current", "fixed"), default="current")
    ap.add_argument("--group", choices=("all", "core", "task"), default="all",
                    help="core excludes task.glon-dependent scenarios")
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--only", default="", help="comma-separated scenario names")
    args = ap.parse_args()

    glon = pathlib.Path(args.glon).resolve()
    if not glon.is_file():
        # MinGW/MSYS2 builds produce glon.exe even when make is asked for glon.
        exe = glon.with_name(glon.name + ".exe")
        if exe.is_file():
            glon = exe
    if not glon.is_file():
        sys.exit(f"missing glon executable: {glon}")
    expected = CURRENT if args.expect == "current" else FIXED
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    selected = list(expected)
    if args.group == "core":
        selected = [n for n in selected if n not in TASK_SCENARIOS]
    elif args.group == "task":
        selected = [n for n in selected if n in TASK_SCENARIOS]
    failures = []

    for name in selected:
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

    total = sum(1 for n in selected if not only or n in only)
    if failures:
        print(f"\nISSUE10 {args.expect.upper()} FAIL: {len(failures)}/{total} scenarios failed")
        return 1
    print(f"\nISSUE10 {args.expect.upper()} PASS: {total}/{total} scenarios passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
