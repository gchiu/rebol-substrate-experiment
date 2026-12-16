#!/usr/bin/env python3
"""Automated checks for the mutable-inode preview/deployment isolation rule."""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "scripts/glon_mutable_isolation.py"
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
        prev = pathlib.Path("/var/tmp/glon-account-management-01-preview/web")
        preview = pathlib.Path("/var/tmp/glon-class-enrolment-01-preview/web")
        if preview.is_dir() and prev.is_dir():
            rc, out, err = run("check", preview, "--compare", prev)
            expect("real isolated class-enrolment preview passes mutable isolation check",
                   rc == 0 and '"problems": []' in out, (rc, out, err))
            prev_db = pathlib.Path("/var/tmp/glon-account-management-01-preview/private-card-accounts/accounts.db")
            new_db = pathlib.Path("/var/tmp/glon-class-enrolment-01-preview/private-card-accounts/accounts.db")
            if prev_db.exists() and new_db.exists():
                expect("isolated preview database has independent inode",
                       inode(new_db)[2] == 1 and inode(new_db)[1] != inode(prev_db)[1])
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
