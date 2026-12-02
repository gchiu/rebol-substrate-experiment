#!/usr/bin/env python3
"""K2 M1 acceptance: open, create, parameterised insert, read back."""

import argparse
import pathlib
import sqlite3
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "tests" / "sqlite-g3d" / "acceptance.glon"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(ROOT / "glon"))
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="k2-sqlite-m1-") as td:
        result = subprocess.run([
            args.glon, "--host-bridge", "native",
            "--io-root", td, "--allow-file-read", "--allow-file-write",
            str(APP)
        ], cwd=str(ROOT), capture_output=True, text=True, timeout=60)
        print(result.stdout, end="")
        if result.returncode != 0:
            print(result.stderr, file=sys.stderr, end="")
            return 1
        if "SQLITE_M1_ROW_OK" not in result.stdout or "SQLITE_M1_PASS" not in result.stdout:
            print(result.stderr, file=sys.stderr, end="")
            return 1
        db = pathlib.Path(td) / "m1.db"
        if not db.exists():
            print("database was not created", file=sys.stderr)
            return 1
        connection = sqlite3.connect(str(db))
        try:
            row = connection.execute("SELECT id,value FROM m1").fetchall()
        finally:
            connection.close()
        if row != [(7, "hello")]:
            print("unexpected row: %r" % (row,), file=sys.stderr)
            return 1
    print("K2_SQLITE_M1 PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
