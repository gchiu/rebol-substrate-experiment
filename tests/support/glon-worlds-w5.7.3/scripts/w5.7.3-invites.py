#!/usr/bin/env python3
"""W5.7.3 additive invitation schema migration.

The existing W5.7a database already has `auth_invites.group_id` when the
table existed at migration time.  W5.7.3 adds:

  auth_invites.group_id    (if absent; nullable, NULL means general-only)
  auth_invites.revoked_at  (nullable; set when an unused code is revoked)

The change is additive and idempotent.  It never deletes invitations, users,
groups, messages or media.  A consistent SQLite backup is written before the
first change.

  python3 scripts/w5.7.3-invites.py --io-root /var/lib/glon-worlds --apply
  python3 scripts/w5.7.3-invites.py --io-root /var/lib/glon-worlds --verify
"""

import argparse
import datetime
import os
import pathlib
import sqlite3
import sys


def log(*args):
    print(*args, flush=True)


def fail(message, code=2):
    print("FAIL:", message, file=sys.stderr, flush=True)
    raise SystemExit(code)


def columns(conn, table):
    return {row[1] for row in conn.execute("PRAGMA table_info(%s)" % table)}


def tables(conn):
    return {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def unique_backup(db):
    base = "%s.w5.7.3-backup-%s" % (db, stamp())
    candidate = base
    n = 1
    while os.path.exists(candidate):
        candidate = "%s-%d" % (base, n)
        n += 1
    return candidate


def backup_database(db):
    target = unique_backup(db)
    src = sqlite3.connect(db)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    check = sqlite3.connect(target)
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            fail("backup integrity check failed: %s" % target)
    finally:
        check.close()
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--io-root", default="/var/lib/glon-worlds")
    ap.add_argument("--db")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    db = args.db or str(pathlib.Path(args.io_root) / "users.db")
    if not os.path.isfile(db):
        fail("database not found: %s" % db)

    conn = sqlite3.connect(db)
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        known = tables(conn)
        if "meta" not in known:
            fail("meta table missing; run the W5.7a migration first")
        if "groups" not in known:
            fail("groups table missing; run the W5.7a migration first")

        if "auth_invites" not in known:
            conn.execute(
                "CREATE TABLE auth_invites("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "code_hash TEXT NOT NULL UNIQUE,"
                "label TEXT NOT NULL,"
                "created_at INTEGER NOT NULL,"
                "expires_at INTEGER NOT NULL,"
                "used_at INTEGER,"
                "used_by INTEGER,"
                "group_id INTEGER REFERENCES groups(id),"
                "revoked_at INTEGER)"
            )
            conn.commit()
            known = tables(conn)

        current = columns(conn, "auth_invites")
        add_group = "group_id" not in current
        add_revoked = "revoked_at" not in current
        meta = conn.execute(
            "SELECT value FROM meta WHERE key='invite_schema'").fetchone()
        migrated = meta is not None and meta[0] == "w5.7.3"

        if args.verify:
            problems = []
            if add_group:
                problems.append("auth_invites.group_id missing")
            if add_revoked:
                problems.append("auth_invites.revoked_at missing")
            if not migrated:
                problems.append("meta invite_schema is not w5.7.3")
            for problem in problems:
                print("FAIL:", problem, file=sys.stderr)
            if problems:
                print("VERIFY-INVITE-SCHEMA FAIL", file=sys.stderr)
                return 1
            log("invite schema: w5.7.3")
            log("VERIFY-INVITE-SCHEMA PASS")
            return 0

        if add_group:
            log("plan: add auth_invites.group_id")
        if add_revoked:
            log("plan: add auth_invites.revoked_at")
        if not migrated:
            log("plan: set meta invite_schema=w5.7.3")
        if not (add_group or add_revoked or not migrated):
            log("already at w5.7.3; no changes")
            return 0

        if not args.apply:
            log("dry-run: pass --apply to migrate")
            return 0

        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            fail("database integrity check failed; refusing to migrate")
        conn.close()
        backup = backup_database(db)
        log("backup:", backup)

        conn = sqlite3.connect(db)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        try:
            if "group_id" not in columns(conn, "auth_invites"):
                conn.execute(
                    "ALTER TABLE auth_invites ADD COLUMN "
                    "group_id INTEGER REFERENCES groups(id)")
                log("added: auth_invites.group_id")
            if "revoked_at" not in columns(conn, "auth_invites"):
                conn.execute(
                    "ALTER TABLE auth_invites ADD COLUMN revoked_at INTEGER")
                log("added: auth_invites.revoked_at")
            conn.execute(
                "INSERT INTO meta(key,value) VALUES('invite_schema','w5.7.3') "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        check = sqlite3.connect(db)
        try:
            final = columns(check, "auth_invites")
            if "group_id" not in final or "revoked_at" not in final:
                fail("post-migration column check failed")
            if check.execute(
                    "SELECT value FROM meta WHERE key='invite_schema'").fetchone()[0] != "w5.7.3":
                fail("post-migration metadata check failed")
            if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                fail("post-migration integrity check failed")
        finally:
            check.close()
        log("migrated to invite schema w5.7.3")
        log("rollback: restore", backup, "or leave the additive columns in place")
        return 0
    finally:
        try:
            conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
