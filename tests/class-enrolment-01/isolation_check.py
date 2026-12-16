#!/usr/bin/env python3
"""Automated checks for the mutable-inode preview/deployment isolation rule."""
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "scripts/glon_mutable_isolation.py"
PREVIEW_ROOT = pathlib.Path(os.environ.get("CLASS_ISOLATION_PREVIEW_ROOT", "/var/tmp/glon-class-enrolment-01-preview"))
REFERENCE_WEB = pathlib.Path(os.environ.get("CLASS_ISOLATION_REFERENCE_WEB", "/var/tmp/glon-card-accounts-stage/web.pre-pilot11-20261215T212126Z"))
REFERENCE_DB = pathlib.Path(os.environ.get("CLASS_ISOLATION_REFERENCE_DB", "/var/tmp/glon-pilot12-fixtures/synthetic-pilot12-preview-accounts.db"))
FAILS = []
PASSES = 0


def expect(label, cond, detail=""):
    global PASSES
    if cond:
        PASSES += 1
        print("PASS:", label)
    else:
        FAILS.append(label + ((" " + str(detail)) if detail else ""))
        print("FAIL:", label, detail)


def run(*args):
    p = subprocess.run([sys.executable, str(TOOL), *[str(a) for a in args]],
                       text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def inode(p):
    st = os.lstat(p)
    return (st.st_dev, st.st_ino, st.st_nlink)


def main():
    td = pathlib.Path(tempfile.mkdtemp(prefix="glon-iso-test-", dir="/var/tmp"))
    try:
        base = td / "base/web"; new = td / "new/web"
        (base / "audio").mkdir(parents=True)
        (base / "student").mkdir()
        (new / "audio").mkdir(parents=True)
        (new / "student").mkdir()
        (base / "audio/clip.wav").write_bytes(b"RIFFimmutable")
        (base / "student/cloud.js").write_text("mutable=1\n")
        (base / "curriculum.json").write_text('{"course":1}\n')
        # Allowed: immutable asset hardlinked.
        os.link(base / "audio/clip.wav", new / "audio/clip.wav")
        # Violations: mutable app script/config hardlinked.
        os.link(base / "student/cloud.js", new / "student/cloud.js")
        os.link(base / "curriculum.json", new / "curriculum.json")
        rc, out, err = run("check", new, "--compare", base)
        expect("check rejects shared mutable script/config inode", rc == 1 and "shared inode" in err, (rc, out, err))
        expect("check accepts shared immutable asset", "sharedImmutable" in out)
        rc, out, err = run("ensure", new, "--compare", base)
        expect("ensure breaks mutable hardlinks and passes check", rc == 0 and '"problems": []' in out, (rc, out, err))
        expect("mutable script now independent nlink 1",
               inode(new / "student/cloud.js")[2] == 1 and inode(new / "student/cloud.js")[1] != inode(base / "student/cloud.js")[1])
        expect("mutable curriculum now independent nlink 1",
               inode(new / "curriculum.json")[2] == 1 and inode(new / "curriculum.json")[1] != inode(base / "curriculum.json")[1])
        expect("immutable asset remains hardlinked across roots",
               inode(new / "audio/clip.wav") == inode(base / "audio/clip.wav") and inode(new / "audio/clip.wav")[2] == 2)
        # Writing new mutable file does not affect base/immutable source.
        with open(new / "student/cloud.js", "a") as f:
            f.write("mutable=2\n")
        expect("editing independent preview script leaves base unchanged",
               (base / "student/cloud.js").read_text() == "mutable=1\n")
        rc, out, err = run("check", new, "--compare", base)
        expect("post-ensure check passes", rc == 0 and '"problems": []' in out, (rc, out, err))
        # Database hardlink is rejected too.
        (base / "accounts.db").write_bytes(b"db")
        os.link(base / "accounts.db", new / "accounts.db")
        rc, out, err = run("check", new, "--compare", base)
        expect("check rejects shared database inode", rc == 1 and "accounts.db" in err, (rc, out, err))
        rc, out, err = run("ensure", new, "--compare", base)
        expect("ensure makes database copy independent", rc == 0 and inode(new / "accounts.db")[2] == 1, (rc, out, err))
        # Mutable symlink rejected and ensure refuses it.
        (new / "student/link.js").symlink_to(base / "student/cloud.js")
        rc, out, err = run("check", new, "--compare", base)
        expect("check rejects mutable symlink", rc == 1 and "symlink" in err, (rc, out, err))
        rc, out, err = run("ensure", new, "--compare", base)
        expect("ensure refuses mutable symlink safely", rc != 0 and "symlink" in err, (rc, out, err))
        (new / "student/link.js").unlink()
        # Real isolated preview obeys the rule (immutable assets may share).
        # These are required retained references: never silently skip when an
        # obsolete environment has been retired or a fixture is missing.
        preview = PREVIEW_ROOT / "web"
        new_db = PREVIEW_ROOT / "private-card-accounts/accounts.db"
        expect("required isolated preview root exists: " + str(PREVIEW_ROOT),
               preview.is_dir() and new_db.is_file(), (preview, new_db))
        expect("required retained web reference exists: " + str(REFERENCE_WEB),
               REFERENCE_WEB.is_dir(), REFERENCE_WEB)
        expect("required retained synthetic database fixture exists: " + str(REFERENCE_DB),
               REFERENCE_DB.is_file(), REFERENCE_DB)
        if preview.is_dir() and REFERENCE_WEB.is_dir():
            rc, out, err = run("check", preview, "--compare", REFERENCE_WEB)
            expect("real isolated class-enrolment preview passes mutable isolation check",
                   rc == 0 and '"problems": []' in out, (rc, out, err))
        if new_db.is_file() and REFERENCE_DB.is_file():
            expect("isolated preview database has independent inode",
                   inode(new_db)[2] == 1 and inode(new_db)[1] != inode(REFERENCE_DB)[1],
                   (inode(new_db), inode(REFERENCE_DB)))
            try:
                con = sqlite3.connect("file:%s?mode=ro" % REFERENCE_DB, uri=True)
                ok = con.execute("PRAGMA integrity_check").fetchone()[0]
                counts = dict(con.execute("SELECT status,COUNT(*) FROM students GROUP BY status").fetchall())
                con.close()
            except Exception as e:
                ok, counts = "error: %s" % e, {}
            expect("retained synthetic Pilot-12 database fixture integrity/counts",
                   ok == "ok" and counts.get("active") == 5 and counts.get("quarantined") == 234,
                   (ok, counts))
        # Negative control: a missing required reference must fail explicitly,
        # not pass by silently skipping. Avoid recursion with an env flag.
        if os.environ.get("CLASS_ISOLATION_SKIP_MISSING_CONTROL") != "1":
            env = dict(os.environ)
            env["CLASS_ISOLATION_SKIP_MISSING_CONTROL"] = "1"
            env["CLASS_ISOLATION_REFERENCE_WEB"] = "/var/tmp/glon-pilot12-missing-reference-web"
            env["CLASS_ISOLATION_REFERENCE_DB"] = "/var/tmp/glon-pilot12-missing-reference.db"
            p = subprocess.run([sys.executable, __file__], env=env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            combined = p.stdout + p.stderr
            expect("missing required reference environments fail explicitly",
                   p.returncode != 0 and "required retained web reference exists" in combined and
                   "required retained synthetic database fixture exists" in combined,
                   (p.returncode, combined[-400:]))
    finally:
        shutil.rmtree(td, ignore_errors=True)
    if FAILS:
        print("CLASS_ENROLMENT_ISOLATION_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("PASSED %d checks" % PASSES)
    print("CLASS_ENROLMENT_ISOLATION_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
