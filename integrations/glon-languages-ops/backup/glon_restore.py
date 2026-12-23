#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 verify and restore a Glon Languages backup into an isolated directory.

  glon_restore.py verify SOURCE [--key KEY.pem --pass-file FILE]
  glon_restore.py extract SOURCE OUT_DIR [--key KEY.pem --pass-file FILE]

SOURCE is a local set directory (<dest>/sets/<STAMP>) or an encrypted archive
(<STAMP>.tar.zst.cms, which needs the recipient private key and its passphrase).

verify   checks every file against MANIFEST.json (sha256 and size), runs
         PRAGMA integrity_check on the database and compares every table's row
         count with the manifest. Prints the timing of each step.
extract  does the same, then leaves the verified set in OUT_DIR (must not
         exist). The live system is never written: putting a restored database
         into service is the operator procedure in RESTORE.md.
Exit 0 only if everything verifies.
"""
import argparse, hashlib, json, os, shutil, sqlite3, subprocess, sys, tarfile, tempfile, time


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def timed(label, fn, timings):
    t = time.time()
    r = fn()
    timings[label] = round(time.time() - t, 2)
    return r


def unpack(source, key, pass_file, work, timings):
    """Return the path of the set directory (decrypting/extracting an archive into work)."""
    if os.path.isdir(source):
        return source
    zst = os.path.join(work, "set.tar.zst")
    cmd = ["openssl", "cms", "-decrypt", "-binary", "-inform", "DER", "-in", source, "-out", zst, "-inkey", key]
    if pass_file:
        cmd += ["-passin", "file:" + pass_file]
    timed("decrypt", lambda: subprocess.run(cmd, check=True), timings)
    tar = os.path.join(work, "set.tar")
    timed("decompress", lambda: subprocess.run(["zstd", "-q", "-d", "-f", zst, "-o", tar], check=True), timings)
    os.remove(zst)

    def ext():
        with tarfile.open(tar) as tf:
            for m in tf.getmembers():   # refuse absolute or parent paths
                if m.name.startswith("/") or ".." in m.name.split("/"):
                    raise SystemExit(f"unsafe member {m.name}")
            tf.extractall(work, filter="data")
    timed("extract", ext, timings)
    os.remove(tar)
    sets = [d for d in os.listdir(work) if os.path.isdir(os.path.join(work, d)) and not d.endswith("-secrets")]
    if len(sets) != 1:
        raise SystemExit(f"archive holds {sets}, expected one set")
    return os.path.join(work, sets[0])


def verify(setdir, timings):
    man = json.load(open(os.path.join(setdir, "MANIFEST.json")))
    problems = []

    def files():
        for rel, meta in man["files"].items():
            p = os.path.join(setdir, rel)
            if not os.path.isfile(p):
                problems.append(f"missing {rel}")
            elif os.path.getsize(p) != meta["bytes"] or sha256(p) != meta["sha256"]:
                problems.append(f"checksum {rel}")
    timed("verify_files", files, timings)

    def db():
        c = sqlite3.connect(f"file:{os.path.join(setdir, 'accounts.db')}?mode=ro", uri=True)
        ic = c.execute("PRAGMA integrity_check").fetchone()[0]
        if ic != "ok":
            problems.append(f"integrity_check {ic}")
        for t, n in man["database"]["tables"].items():
            got = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if got != n:
                problems.append(f"rows {t}: {got} != {n}")
        c.close()
    timed("verify_database", db, timings)
    return man, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["verify", "extract"])
    ap.add_argument("source")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--key")
    ap.add_argument("--pass-file")
    a = ap.parse_args()
    timings = {}
    t0 = time.time()
    if a.mode == "extract":
        if not a.out or os.path.exists(a.out):
            sys.exit("extract needs a new OUT_DIR")
    base = os.path.dirname(os.path.abspath(a.out)) if a.out else None
    work = tempfile.mkdtemp(prefix="glon-restore-", dir=base)
    setdir = unpack(a.source, a.key, a.pass_file, work, timings)
    man, problems = verify(setdir, timings)
    secrets = [d for d in os.listdir(work) if d.endswith("-secrets")] if setdir.startswith(work) else []
    if a.mode == "extract":
        os.replace(setdir, a.out)
        for dp, dn, fn in os.walk(a.out):          # restored data is owner-only
            os.chmod(dp, 0o700)
            for f in fn:
                os.chmod(os.path.join(dp, f), 0o600)
        for s in secrets:
            os.replace(os.path.join(work, s), a.out + ".secrets")
            os.chmod(a.out + ".secrets", 0o700)
    timings["total"] = round(time.time() - t0, 2)
    print(json.dumps({"stamp": man["stamp"], "files": man["file_count"], "bytes": man["bytes"],
                      "tables": man["database"]["tables"], "problems": problems, "seconds": timings,
                      "secrets_restored": bool(secrets and a.mode == "extract")}, indent=1))
    if setdir.startswith(work) and a.mode == "verify":
        shutil.rmtree(work)       # our own temporary extraction
    elif a.mode == "extract":
        os.rmdir(work) if not os.listdir(work) else None
    print("RESTORE_VERIFY_OK" if not problems else "RESTORE_VERIFY_FAILED")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
