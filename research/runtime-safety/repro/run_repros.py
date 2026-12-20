#!/usr/bin/env python3
"""GL-SAFETY0 isolated safety reproductions / regression checks.

This runs each case in its own child process against a native `glon` binary
(default: <repo>/glon) and reports observed behaviour. It is read-only with
respect to the repository: generated source and compiled probes go in a
temporary directory. Nothing here changes the runtime.

Expectations are the intended safe behaviour, not a ratification of current
behaviour:
  - arithmetic overflow / division by zero / malformed arithmetic operands
    should raise a catchable structured SIN!, so `judge [...]` returns it and
    `sin?` answers 1;
  - stack exhaustion and managed-heap exhaustion are currently specified
    machine fail-stops: they must end cleanly (exit 1, "halted") without a
    signal;
  - loader exhaustion is a clean parse/resource error (no invalid write);
  - raw `masm`/`raw` S1 cases are recorded as RAW-OBSERVED because RAW is the
    trusted unsafe trapdoor (frozen S1 has no bounds checks);
  - task stack exhaustion is catchable in an M1 task (tested when
    --task-glon is supplied).

By default the script exits 1 if any DEFECT case is present. Use --observe to
record current behaviour and exit 0 anyway.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import signal
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CASES = HERE / "cases"

# file, expected kind, category, note
GLON_CASES = [
    ("arithmetic_div_zero.glon", "sin", "arithmetic", "Glon / by zero"),
    ("arithmetic_overflow_add.glon", "sin", "arithmetic", "max + 1"),
    ("arithmetic_underflow_sub.glon", "sin", "arithmetic", "min - 1"),
    ("arithmetic_overflow_mul.glon", "sin", "arithmetic", "max * 2"),
    ("arithmetic_neg_min.glon", "sin", "arithmetic", "0 - min (negation boundary)"),
    ("arithmetic_div_min_neg1.glon", "sin", "arithmetic", "min / -1 (division boundary)"),
    ("malformed_add_string.glon", "sin", "malformed", "+ STRING! 1"),
    ("malformed_add_none.glon", "sin", "malformed", "+ NONE 1"),
    ("malformed_div_none.glon", "sin", "malformed", "/ NONE 1"),
    ("malformed_compare_none.glon", "sin", "malformed", "< NONE 0"),
    ("malformed_print_string.glon", "sin", "malformed", "print STRING!"),
    ("stack_overflow_main.glon", "clean_halt", "stack", "main-world return-stack exhaustion"),
    ("stack_overflow_judge.glon", "clean_halt", "stack", "judge does not catch main-world stack exhaustion"),
    ("heap_oom_alloc.glon", "clean_halt", "heap", "managed heap OOM (raw alloc path)"),
    ("heap_oom_judge.glon", "clean_halt", "heap", "judge does not catch heap OOM"),
    ("block_at_oob.glon", "sin", "library", "block-at out-of-range read"),
    ("block_len_wrong_type.glon", "sin", "library", "block-len wrong operand type"),
    ("raw_mod_zero.glon", "raw", "raw", "raw S1 MOD by zero"),
    ("raw_oob_read.glon", "raw", "raw", "raw S1 @ far out of bounds"),
    ("raw_oob_write.glon", "raw", "raw", "raw S1 ! far out of bounds"),
    ("raw_alloc_unchecked.glon", "raw", "raw", "raw S1 HOST_ALLOC ignores heap limit"),
    ("raw_stack_loop.glon", "raw", "raw", "raw masm loop pushes between steps"),
]

SIGNAL_NAMES = {getattr(signal, n): n for n in dir(signal) if n.startswith("SIG") and isinstance(getattr(signal, n), int)}


def describe(r: subprocess.CompletedProcess[str]) -> str:
    if r.returncode < 0:
        name = SIGNAL_NAMES.get(-r.returncode, str(-r.returncode))
        head = f"signal {name}"
    else:
        head = f"exit {r.returncode}"
    out = (r.stdout or "") + (r.stderr or "")
    out = out.strip().replace("\n", " | ")
    if len(out) > 190:
        out = out[:187] + "..."
    return f"{head}; output={out!r}"


def run_one(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                              errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--glon", default=str(ROOT / "glon"), help="native Glon binary (default: <repo>/glon)")
    ap.add_argument("--task-glon", default="", help="Glon binary built with MODULES=task MEM_PROFILE=server-https")
    ap.add_argument("--cc", default="cc")
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--observe", action="store_true", help="exit 0 even when DEFECT cases are found")
    ap.add_argument("--sanitize", action="store_true", help="compile C probes with AddressSanitizer/UBSan")
    ap.add_argument("--skip-c-probes", action="store_true")
    args = ap.parse_args()

    glon = pathlib.Path(args.glon)
    if not glon.is_file():
        print(f"missing glon binary: {glon} (build with: make glon MODULES=)", file=sys.stderr)
        return 2

    rows: list[tuple[str, str, str, str]] = []
    defects = 0
    passed = 0
    raw_obs = 0
    skipped = 0

    def record(name: str, expectation: str, category: str, note: str, obs: str, status: str) -> None:
        nonlocal defects, passed, raw_obs, skipped
        rows.append((name, expectation, status, f"{category}: {note} [{obs}]"))
        if status == "DEFECT":
            defects += 1
        elif status in ("PASS", "MITIGATED"):
            passed += 1
        elif status == "RAW-OBSERVED":
            raw_obs += 1
        elif status == "SKIP":
            skipped += 1

    def check(name: str, expectation: str, category: str, note: str, r: subprocess.CompletedProcess[str] | None) -> None:
        if r is None:
            rc = "TIMEOUT"
            out = ""
        else:
            rc = r.returncode
            out = ((r.stdout or "") + (r.stderr or "")).strip()
        obs = describe(r) if r is not None else "TIMEOUT"
        if expectation == "raw":
            record(name, expectation, category, note, obs, "RAW-OBSERVED")
            return
        if r is None:
            record(name, expectation, category, note, obs, "DEFECT")
            return
        if expectation == "sin":
            ok = rc == 0 and out == "1"
        elif expectation == "clean_halt":
            ok = rc == 1 and "halted" in out and "SIG" not in obs
        elif expectation == "clean_resource":
            ok = rc == 1 and "resource error" in out and "loader_exhausted" in out
        elif expectation == "task_stack":
            ok = rc == 0 and out == "1"
        else:
            ok = False
        record(name, expectation, category, note, obs, "PASS" if ok else "DEFECT")

    with tempfile.TemporaryDirectory(prefix="glon-safety0-") as td:
        tmp = pathlib.Path(td)

        # 1. Standalone .glon cases.
        for fname, expectation, category, note in GLON_CASES:
            path = CASES / fname
            r = run_one([str(glon), str(path)], args.timeout)
            check(fname, expectation, category, note, r)

        # 2. Task stack case (optional task-enabled binary).
        if args.task_glon and pathlib.Path(args.task_glon).is_file():
            r = run_one([args.task_glon, str(CASES / "task_stack_judge.glon")], args.timeout)
            check("task_stack_judge.glon", "task_stack", "stack", "M1 task stack exhaustion is catchable SIN!", r)
        else:
            record("task_stack_judge.glon", "task_stack", "stack", "M1 task stack exhaustion", "", "SKIP")

        # 3. Generated ordinary-Glon heap OOM: 20 × 500-byte string literals
        # retained by reduce; must fail cleanly (no corruption).
        p = tmp / "heap_oom_literals.glon"
        p.write_text("[ a: reduce [ " + " ".join('"' + "x" * 500 + '"' for _ in range(20)) + " ]  print block-len a ]\n")
        check("heap_oom_literals.glon", "clean_halt", "heap", "ordinary Glon managed-heap OOM", run_one([str(glon), str(p)], args.timeout))

        # 4. Generated loader exhaustion: 35 × 500-byte literals exceed the
        # 14,800-cell loader heap while parsing. Must be a clean resource
        # error, with no write through a failed lalloc.
        p = tmp / "loader_oom.glon"
        p.write_text("[ " + " ".join('"' + "x" * 500 + '"' for _ in range(35)) + " ]\n")
        check("loader_oom.glon", "clean_resource", "loader", "loader-heap exhaustion while parsing", run_one([str(glon), str(p)], args.timeout))

        # 5. s/from-int at both tagged-integer extremes (library boundary check).
        for label, value in (("min", "-576460752303423488"), ("max", "576460752303423487")):
            p = tmp / f"from_int_{label}.glon"
            p.write_text(f"[ s/print s/from-int {value} ]\n")
            r = run_one([str(glon), str(ROOT / "glon-lib" / "strings-ext.glon"), str(p)], args.timeout)
            obs = describe(r) if r is not None else "TIMEOUT"
            ok = r is not None and r.returncode == 0 and value in ((r.stdout or "") + (r.stderr or ""))
            record(f"from_int_{label}.glon", "exact", "library-boundary", f"s/from-int {label}", obs, "PASS" if ok else "DEFECT")

        if not args.skip_c_probes:
            san = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"] if args.sanitize else []
            env = dict(os.environ)
            if args.sanitize:
                env["ASAN_OPTIONS"] = "detect_leaks=0"

            # 6. Loader OOM C probe.
            probe = tmp / "loader_oom_probe"
            cmd = [args.cc, "-std=c17", "-fwrapv", "-O1", "-g", *san, f"-I{ROOT}",
                   str(HERE / "loader_oom_probe.c"), str(ROOT / "r0_s1_runtime.c"),
                   str(ROOT / "s1.c"), "-o", str(probe)]
            b = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
            if b.returncode != 0:
                record("loader_oom_probe.c", "probe_loader", "loader", "loader OOM C probe", "compile failed: " + b.stderr.strip()[:150], "DEFECT")
            else:
                try:
                    r = subprocess.run([str(probe)], cwd=str(ROOT), capture_output=True, text=True,
                                       errors="replace", timeout=args.timeout, env=env)
                    obs = describe(r)
                    ok = r.returncode == 0 and "err=1 kind=3 b_none=1 hp_restored=1" in ((r.stdout or "") + (r.stderr or ""))
                    record("loader_oom_probe.c", "probe_loader", "loader", "loader OOM C probe (kind=3, HP restored)", obs, "PASS" if ok else "DEFECT")
                except subprocess.TimeoutExpired:
                    record("loader_oom_probe.c", "probe_loader", "loader", "loader OOM C probe", "TIMEOUT", "DEFECT")

            # 7. Raw S1 cell-arithmetic probe (frozen s1.c, built with -fwrapv).
            probe = tmp / "s1_boundary_probe"
            cmd = [args.cc, "-std=c17", "-fwrapv", "-O0", "-g", f"-I{ROOT}",
                   str(HERE / "s1_boundary_probe.c"), str(ROOT / "s1.c"), "-o", str(probe)]
            b = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
            if b.returncode != 0:
                record("s1_boundary_probe.c", "raw", "raw-s1", "raw S1 cell arithmetic probe", "compile failed: " + b.stderr.strip()[:150], "DEFECT")
            else:
                for mode in ("neg_min", "add_max_one", "sub_min_one", "mul_max_two",
                             "div_min_neg1", "mod_min_neg1", "div_zero", "mod_zero"):
                    try:
                        r = subprocess.run([str(probe), mode], capture_output=True, text=True,
                                           errors="replace", timeout=args.timeout)
                        obs = describe(r)
                    except subprocess.TimeoutExpired:
                        obs = "TIMEOUT"
                    record(f"s1_boundary_probe:{mode}", "raw", "raw-s1", f"raw S1 HOST {mode}", obs, "RAW-OBSERVED")

    # Print concise table.
    print(f"GL-SAFETY0 safety reproductions (glon={glon})")
    print(f"{'case':42s} {'expect':14s} {'status':12s} detail")
    print("-" * 120)
    for name, expectation, status, detail in rows:
        print(f"{name:42s} {expectation:14s} {status:12s} {detail}")
    print("-" * 120)
    print(f"summary: {passed} PASS/MITIGATED, {defects} DEFECT, {raw_obs} RAW-OBSERVED, {skipped} SKIP")
    if args.observe:
        return 0
    return 1 if defects else 0


if __name__ == "__main__":
    raise SystemExit(main())
