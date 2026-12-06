#!/usr/bin/env python3
"""K2 M2 acceptance: SHA-256, scrypt, random, ct-eq, time and error path."""

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "tests" / "security-g3c" / "acceptance.glon"

EXPECTED = [
    "SEC_M2_SHA256_OK",
    "SEC_M2_RANDOM_OK",
    "SEC_M2_SCRYPT_OK",
    "SEC_M2_CTEQ_EQUAL_OK",
    "SEC_M2_CTEQ_DIFF_OK",
    "SEC_M2_TIME_OK",
    "SEC_M2_ERROR_OK",
    "SEC_M2_BUSY_OK",
    "SEC_M2_STALE_OK",
    "SEC_M2_PASS",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    args = ap.parse_args()
    result = subprocess.run(
        [args.glon, "--host-bridge", "native", str(APP)],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    print(result.stdout, end="")
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr, end="")
        return 1
    missing = [line for line in EXPECTED if line not in result.stdout]
    if missing:
        print("missing: %s" % ", ".join(missing), file=sys.stderr)
        return 1
    print("K2_SEC_M2 PASS")

    auth = subprocess.run(
        [args.glon, "--host-bridge", "native",
         str(ROOT / "tests" / "security-g3c" / "auth-mirror.glon")],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    print(auth.stdout, end="")
    if auth.returncode != 0:
        print(auth.stderr, file=sys.stderr, end="")
        return 1
    if "AUTH_MIRROR_PASS" not in auth.stdout:
        print(auth.stderr, file=sys.stderr, end="")
        return 1
    print("K2_SEC_AUTH PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
