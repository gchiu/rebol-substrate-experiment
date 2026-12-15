#!/usr/bin/env python3
"""Atomicity, compare-and-swap and database-write failure injection for
GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A.

Uses a fresh isolated server/database.  Injects SQLite trigger failures at
every write in the self-service and administrator-reset transactions and
asserts that every one rolls back completely, preserving the old verifier,
sessions, password state, rate limits, events and student progress/SRS.
Also checks a deterministic stale-verifier CAS race and transaction cleanup.
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("acct_api", ROOT / "tests/account-management-01/acceptance.py")
api = importlib.util.module_from_spec(spec)
sys.modules["acct_api"] = api
spec.loader.exec_module(api)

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


def db_connect(io):
    return sqlite3.connect(str(io / "accounts.db"), timeout=5)


def sid_of(io, username):
    db = db_connect(io)
    row = db.execute("SELECT id FROM students WHERE username=?", (username,)).fetchone()
    db.close()
    return row[0]


def snapshot(io, username):
    db = db_connect(io)
    sid = db.execute("SELECT id FROM students WHERE username=?", (username,)).fetchone()[0]
    student = db.execute("SELECT salt,hash,password_algo,n,r,p,status FROM students WHERE id=?", (sid,)).fetchone()
    state = db.execute("SELECT must_change_password,updated_at FROM student_password_state WHERE student_id=?", (sid,)).fetchone()
    sessions = db.execute("SELECT id,csrf_token,expires_at,revoked_at FROM sessions WHERE student_id=? ORDER BY id", (sid,)).fetchall()
    rates = db.execute("SELECT key,failures,expires_at FROM login_rate WHERE key=? OR key=? ORDER BY key",
                       ("u:" + username, "pw:" + username)).fetchall()
    events = db.execute("SELECT id,event_type,actor,created_at,detail FROM password_events WHERE student_id=? ORDER BY id", (sid,)).fetchall()
    lessons = db.execute("SELECT student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at FROM student_lessons WHERE student_id=? ORDER BY course_id,lesson_id", (sid,)).fetchall()
    db.close()
    return {
        "student": student, "state": state, "sessions": sessions,
        "rates": rates, "events": events, "lessons": lessons,
    }


def create_trigger(io, name, sql):
    db = db_connect(io)
    db.execute(sql.replace("__NAME__", name))
    db.commit()
    db.close()


def drop_trigger(io, name):
    db = db_connect(io)
    db.execute("DROP TRIGGER IF EXISTS " + name)
    db.commit()
    db.close()


def seed_rate(io, username):
    db = db_connect(io)
    now = int(time.time())
    db.execute("INSERT OR REPLACE INTO login_rate(key,failures,expires_at) VALUES (?,1,?)", ("u:" + username, now + 300))
    db.execute("INSERT OR REPLACE INTO login_rate(key,failures,expires_at) VALUES (?,1,?)", ("pw:" + username, now + 300))
    db.commit()
    db.close()


def assert_no_open_tx(io, label):
    db = sqlite3.connect(str(io / "accounts.db"), timeout=0.35)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("ROLLBACK")
        expect(label + ": no transaction left open", True)
    except sqlite3.OperationalError as e:
        expect(label + ": no transaction left open", False, e)
    finally:
        db.close()


def delete_new_sessions_after(io, sid, before_ids, username, orig):
    # Login check used to prove the old password still works; remove only the
    # extra session it created so the failure-injection baseline stays fixed.
    c = api.Client(port)
    st, data = c.login(username, orig)
    expect("old password still works after rollback (%s)" % username, st == 200, (st, data[:120]))
    db = db_connect(io)
    db.execute("DELETE FROM sessions WHERE student_id=? AND id NOT IN (%s)" %
               ",".join("?" * len(before_ids)), [sid] + list(before_ids))
    db.commit()
    db.close()


def self_change_case(io, client, username, orig, temp, sid, case, trigger_sql, expect_status=500, rollback_trigger=False):
    base = snapshot(io, username)
    before_session_ids = [r[0] for r in base["sessions"]]
    name = "inject_" + case
    create_trigger(io, name, trigger_sql)
    try:
        st, data, _ = client.change_password(orig, temp, temp)
        expect("self-change %s returns %d" % (case, expect_status), st == expect_status, (st, data[:160]))
        drop_trigger(io, name)
        after = snapshot(io, username)
        expect("self-change %s rolls back verifier/sessions/state/rates/events/progress" % case,
               after == base, {k: (base[k], after[k]) for k in base if base[k] != after[k]})
        assert_no_open_tx(io, "self-change " + case)
    finally:
        drop_trigger(io, name)
    delete_new_sessions_after(io, sid, before_session_ids, username, orig)


def reset_case(io, username, temp, sid, case, trigger_sql, expect_status=500, rollback_trigger=False):
    base = snapshot(io, username)
    name = "inject_" + case
    create_trigger(io, name, trigger_sql)
    try:
        st, h = api.teacher_hash(port, temp)
        if st != 200:
            expect("teacher-hash for " + case, False, (st, h))
            return
        st, data = api.teacher_api(port, "POST",
                                   "/api/teacher/manage?" + api.urllib.parse.urlencode({"username": username, "action": "reset"}),
                                   {"salt": h["salt"], "hash": h["hash"]})
        expect("admin reset %s returns %d" % (case, expect_status), st == expect_status, (st, data))
        drop_trigger(io, name)
        after = snapshot(io, username)
        expect("admin reset %s rolls back verifier/sessions/state/rates/events/progress" % case,
               after == base, {k: (base[k], after[k]) for k in base if base[k] != after[k]})
        # Existing sessions must stay usable when the reset fails.
        c = api.Client(port)
        st2, s = c.session()  # no cookie: proves only that server is alive
        expect("server responsive after reset rollback " + case, st2 == 200, st2)
        assert_no_open_tx(io, "admin reset " + case)
    finally:
        drop_trigger(io, name)


def k_trigger(table, op, sid, when="", action="ABORT"):
    col = "id" if table == "students" else "student_id"
    wh = (" WHEN OLD.%s=%d " % (col, sid)) if op in ("UPDATE", "DELETE") and when == "sid" else (
        (" WHEN NEW.%s=%d " % (col, sid)) if op == "INSERT" and when == "sid" else "")
    if when == "rate":
        wh = " WHEN OLD.key IN ('u:resetself','pw:resetself','u:resetadm','pw:resetadm') "
    return "CREATE TRIGGER __NAME__ BEFORE %s ON %s%sBEGIN SELECT RAISE(%s,'injected %s failure'); END" % (
        op, table, wh, action, table)


def main():
    global port, when_user
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=str(api.GLON_DEFAULT))
    ap.add_argument("--webglon", default=str(api.WEBGLON))
    args = ap.parse_args()
    api.WEBGLON = pathlib.Path(args.webglon)
    glon = pathlib.Path(args.glon)
    td = pathlib.Path(tempfile.mkdtemp(prefix="acct-mgmt-resilience-", dir="/var/tmp"))
    io = td / "io"
    io.mkdir()
    port = api.free_port()
    app = td / "app.glon"
    src = api.APP.read_text(encoding="utf-8")
    app.write_text(src.replace("http/listen 8443", "http/listen %d" % port), encoding="utf-8")
    srv = api.Server(glon, port, io, app, ROOT)
    try:
        if not srv.wait():
            print("server failed to start")
            return 1
        # ---- self-service failure injection --------------------------------
        user = "resetself"
        orig, new = "selforig123", "selfnew1234"
        st, r = api.create_student(port, user, "Resilience Self", orig)
        expect("create self-service student", st == 201, (st, r))
        sid = sid_of(io, user)
        c1 = api.Client(port); st, _ = c1.login(user, orig); expect("self login 1", st == 200, st)
        c2 = api.Client(port); st, _ = c2.login(user, orig); expect("self login 2", st == 200, st)
        st, _, _ = c1.save("res-lesson", api.state_for("res-lesson", 9), version=0, completed=1, slide=9)
        expect("seed progress before self failures", st == 200, st)
        seed_rate(io, user)
        # Ensure a password_state insertion path is tested: no row initially.

        self_cases = [
            ("students_update", k_trigger("students", "UPDATE", sid, "sid")),
            ("state_insert", k_trigger("student_password_state", "INSERT", sid, "sid")),
            ("revoke_other", k_trigger("sessions", "UPDATE", sid, "sid")),
            ("rate_clear", k_trigger("login_rate", "DELETE", sid, "rate")),
            ("event_insert", k_trigger("password_events", "INSERT", sid, "sid")),
            ("event_insert_rollback_trigger", k_trigger("password_events", "INSERT", sid, "sid", "ROLLBACK")),
        ]
        for case, sql in self_cases:
            self_change_case(io, c1, user, orig, new, sid, case, sql)

        # ---- administrator reset failure injection (D2a) -------------------
        ruser = "resetadm"
        rorig, rtemp = "adminorig123", "admintemp123"
        st, r = api.create_student(port, ruser, "Resilience Admin", rorig)
        expect("create admin-reset student", st == 201, (st, r))
        rsid = sid_of(io, ruser)
        ra = api.Client(port); st, _ = ra.login(ruser, rorig); expect("reset student login", st == 200, st)
        rb = api.Client(port); st, _ = rb.login(ruser, rorig); expect("reset student second login", st == 200, st)
        st, _, _ = ra.save("res-admin-lesson", api.state_for("res-admin-lesson", 4), version=0, slide=4)
        expect("seed progress before reset failures", st == 200, st)
        seed_rate(io, ruser)
        reset_cases = [
            ("students_update", k_trigger("students", "UPDATE", rsid, "sid")),
            ("state_insert", k_trigger("student_password_state", "INSERT", rsid, "sid")),
            ("revoke_all", k_trigger("sessions", "UPDATE", rsid, "sid")),
            ("rate_clear", k_trigger("login_rate", "DELETE", rsid, "rate")),
            ("event_insert", k_trigger("password_events", "INSERT", rsid, "sid")),
            ("event_insert_rollback_trigger", k_trigger("password_events", "INSERT", rsid, "sid", "ROLLBACK")),
        ]
        for case, sql in reset_cases:
            reset_case(io, ruser, rtemp, rsid, case, sql)
            # Explicit D2a check: both existing sessions and old verifier survive.
            st_s, sess = ra.session()
            expect("existing session still valid after reset failure " + case,
                   st_s == 200 and sess.get("student") and sess["student"]["username"] == ruser, (st_s, sess))
            st_o, d_o = api.Client(port).login(ruser, rorig)
            expect("old password still valid after reset failure " + case, st_o == 200, (st_o, d_o[:160]))
            # Delete the extra login session to preserve baseline.
            db = db_connect(io)
            db.execute("DELETE FROM sessions WHERE student_id=? AND id NOT IN (?, ?)",
                       (rsid, ra_session_id(io, ra), rb_session_id(io, rb)))
            db.commit(); db.close()

        # A real reset still works after all failed injections, and a failure
        # after flag=1 (forced change state update) rolls back too.
        st, r = api.reset_student(port, ruser, rtemp)
        expect("admin reset succeeds after failure injections", st == 200, (st, r))
        rt = api.Client(port)
        st, data = rt.login(ruser, rtemp)
        expect("temporary login after reset", st == 200, (st, data[:120]))
        # Add another temp session so other-session revoke is exercised.
        rt2 = api.Client(port); st, _ = rt2.login(ruser, rtemp); expect("second temp login", st == 200, st)
        seed_rate(io, ruser)
        # Need state update failure path: state currently flag=1; forced change
        # will UPDATE it to 0.
        base_t = snapshot(io, ruser)
        tname = "inject_forced_state_update"
        create_trigger(io, tname, k_trigger("student_password_state", "UPDATE", rsid, "sid"))
        try:
            st, data, _ = rt.change_password(rtemp, "finalreset123", "finalreset123")
            expect("forced-change state update failure returns 500", st == 500, (st, data[:160]))
            drop_trigger(io, tname)
            after_t = snapshot(io, ruser)
            expect("forced-change state failure rolls back complete transaction", after_t == base_t,
                   {k: (base_t[k], after_t[k]) for k in base_t if base_t[k] != after_t[k]})
            st, s = rt.session()
            expect("temp session remains active after forced-change failure",
                   st == 200 and s.get("student") and s["student"]["must_change_password"] in (1, True), s)
            st, data = api.Client(port).login(ruser, rtemp)
            expect("temp password still works after forced-change failure", st == 200, (st, data[:120]))
            assert_no_open_tx(io, "forced-change state update")
        finally:
            drop_trigger(io, tname)

        # ---- stale-verifier CAS race (D1) ----------------------------------
        cas_user = "cascase"
        cas_orig, cas_new, cas_winner = "casorig1234", "casnew12345", "caswinner123"
        st, r = api.create_student(port, cas_user, "CAS Student", cas_orig)
        expect("create CAS student", st == 201, (st, r))
        cas_sid = sid_of(io, cas_user)
        cc = api.Client(port); st, _ = cc.login(cas_user, cas_orig); expect("CAS login", st == 200, st)
        st, _, _ = cc.save("cas-lesson", api.state_for("cas-lesson", 2), version=0, slide=2)
        expect("seed CAS progress", st == 200, st)
        # Build a valid winner verifier using the same raw-hex-text salt scheme.
        salt = "00112233445566778899aabbccddeeff"
        digest = hashlib.scrypt(cas_winner.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=32).hex()
        result = {}

        def do_change():
            result["out"] = cc.change_password(cas_orig, cas_new, cas_new)

        th = threading.Thread(target=do_change)
        th.start()
        time.sleep(0.10)  # inside the 2 x scrypt verification/hash window, before BEGIN
        db = db_connect(io)
        db.execute("UPDATE students SET salt=?,hash=?,password_algo='scrypt',n=16384,r=8,p=1 WHERE id=?", (salt, digest, cas_sid))
        db.commit(); db.close()
        th.join(timeout=20)
        st, data, _ = result.get("out", (0, b"", None))
        expect("stale verified verifier update returns 409", st == 409 and b"concurrently" in data, (st, data[:160]))
        row = api.db_student(io, cas_user)
        expect("newer winner verifier was not overwritten by stale change",
               row["salt"] == salt and row["hash"] == digest, (row["salt"], row["hash"]))
        st, _ = api.Client(port).login(cas_user, cas_orig)
        expect("old password rejected after CAS winner", st == 401, st)
        st, _ = api.Client(port).login(cas_user, cas_new)
        expect("stale-change new password rejected after CAS", st == 401, st)
        st, _ = api.Client(port).login(cas_user, cas_winner)
        expect("winner password works after CAS", st == 200, st)
        # CAS failure must not revoke the current session or append an event.
        st_s, sess = cc.session()
        expect("CAS failure leaves session intact", st_s == 200 and sess.get("student") and sess["student"]["username"] == cas_user, sess)
        ev = api.db_events(io, cas_sid)
        expect("CAS failure leaves no password event", ev == [], ev)
        st, rows, _ = cc.sync_rows()
        expect("CAS failure preserves progress/SRS", st == 200 and any(r.get("lesson") == "cas-lesson" for r in rows), rows)
        assert_no_open_tx(io, "CAS failure")

        # No passwords in server log.
        log = pathlib.Path(srv.log_path).read_text(errors="replace")
        expect("server log contains no test passwords",
               not any(p in log for p in (orig, new, rorig, rtemp, "finalreset123", cas_orig, cas_new, cas_winner)))

        if FAILS:
            print("RESILIENCE FAIL (%d failed)" % len(FAILS))
            for f in FAILS:
                print(" -", f)
            return 1
        print("PASSED %d checks" % PASSES)
        print("ACCOUNT_MANAGEMENT_RESILIENCE_OK")
        return 0
    finally:
        srv.stop()
        shutil.rmtree(td, ignore_errors=True)


def ra_session_id(io, client):
    # derive current session id from cookie token hash
    token = client.cookie.split("=", 1)[1]
    th = hashlib.sha256(token.encode()).hexdigest()
    db = db_connect(io)
    row = db.execute("SELECT id FROM sessions WHERE token_hash=?", (th,)).fetchone()
    db.close()
    return row[0]


def rb_session_id(io, client):
    return ra_session_id(io, client)


if __name__ == "__main__":
    sys.exit(main())
