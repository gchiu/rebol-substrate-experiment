#!/usr/bin/env python3
"""F7 targeted regression: deploy smoke pipelines avoid curl|grep -q SIGPIPE
under pipefail, preserve HTTP status/body error detection, and accepted
application/tutorial hashes still validate."""
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh"
ROLLBACK = ROOT / "docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh"
VALIDATOR = ROOT / "docs/design/class-enrolment-01/deploy/validate_tutorial.py"
CAND = ROOT / "docs/design/class-enrolment-01/candidate"
FAILS = []
PASSES = 0


def ok(label, cond, detail=""):
    global PASSES
    if cond:
        PASSES += 1
        print("PASS:", label)
    else:
        FAILS.append(label + ((" " + str(detail)) if detail else ""))
        print("FAIL:", label, detail)


def main():
    deploy = DEPLOY.read_text(encoding="utf-8")
    rollback = ROLLBACK.read_text(encoding="utf-8")
    for name, text in (("deploy", deploy), ("rollback", rollback)):
        bad = [ln for ln in text.splitlines()
               if not ln.lstrip().startswith("#")
               and re.search(r"(?:curl|printf)[^\n]*\|\s*grep", ln)]
        ok(name + " script has no curl/printf | grep pipeline", not bad, bad)
    ok("deploy smoke helper captures full response and verifies HTTP status before body match",
       "smoke_check() {" in deploy and '"$code" = "$expected"' in deploy and
       'case "$body" in' in deploy and "grep" not in deploy[deploy.index("smoke_check() {"):deploy.index("smoke_ok=1")])
    for expected in ["smoke_check 200", "smoke_check 401", "TEACHER", "POST"]:
        ok("deploy smoke uses helper with expected status/mode: " + expected, expected in deploy)
    ok("rollback smoke parse checks HTTP 200/401 and body without pipelines",
       '[ "$code" = "200" ]' in rollback and '[ "$code" = "401" ]' in rollback and
       'case "$body" in' in rollback)

    # Extract the real smoke_check function and exercise it against controlled
    # fake curl responses: correct status/body passes, wrong status/body fails,
    # transport failure fails (HTTP/error detection preserved).
    start = deploy.index("smoke_check() {")
    end = deploy.index("\n}\n", start) + 3
    fn = deploy[start:end]
    test_sh = fn + r'''
mk() { TEST_BODY="$1"; TEST_CODE="$2"; TEST_EXIT="${3:-0}"; }
curl() {
  [ "$TEST_EXIT" = "0" ] || return "$TEST_EXIT"
  printf '%s\n%s' "$TEST_BODY" "$TEST_CODE"
}
mk "body has needle" 200
smoke_check 200 "needle" "https://x" && echo CASE_OK || echo CASE_FAIL
mk "body has needle" 500
smoke_check 200 "needle" "https://x" && echo CASE_FAIL || echo CASE_OK
mk "other body" 200
smoke_check 200 "needle" "https://x" && echo CASE_FAIL || echo CASE_OK
mk "body has needle" 200 22
smoke_check 200 "needle" "https://x" && echo CASE_FAIL || echo CASE_OK
mk '{"error":"login required"}' 401
smoke_check 401 "login required" "https://x" POST && echo CASE_OK || echo CASE_FAIL
'''
    p = subprocess.run(["bash", "-euo", "pipefail", "-c", test_sh], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ok("smoke_check passes exact HTTP status+body and rejects HTTP error/wrong body/curl failure",
       p.returncode == 0 and p.stdout.splitlines() == ["CASE_OK"] * 5, p.stdout)
    ok("candidate SHA256SUMS verifies accepted application/tutorial hashes",
       subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=str(CAND),
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT).returncode == 0)
    v = subprocess.run([sys.executable, "-I", str(VALIDATOR), str(CAND / "web"), "20261216-srs9-pilot-12"],
                       text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    ok("production tutorial validator still accepts genuine accepted packages",
       v.returncode == 0 and "genuine versioned tutorial packages verified" in v.stdout, v.stdout)
    if FAILS:
        print("CLASS_ENROLMENT_F7_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("PASSED %d checks" % PASSES)
    print("CLASS_ENROLMENT_F7_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
