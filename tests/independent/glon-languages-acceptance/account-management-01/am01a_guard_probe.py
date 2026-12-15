#!/usr/bin/env python3
"""GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A: pilot-10 behind the rollback guard.

usage: am01a_guard_probe.py WORK
  WORK/t01a              git archive of the candidate, with am01_probe.py copied in
  WORK/p10/app.glon      the published pilot-10 app
  WORK/probe01a/rollback-io/accounts.db
                         a database left by am01_probe.py section 9: a migrated
                         pilot-11 database in which 'amroll1' awaits a forced change

It applies exactly the database step of rollback-pilot11.sh to a copy:
revoke the flagged sessions and create rollback_must_change_guard. It then
starts pilot-10 on the copy and checks that:
  - the flagged temporary password can't open a session;
  - a wrong password still gets 401;
  - an unflagged student can be created, sign in and save;
  - the server never halts;
  - existing progress is unchanged.
It also records what a pilot-10 teacher reset does to a flagged account.
"""
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time

W = pathlib.Path(sys.argv[1])
T = W / "t01a"
sys.path.insert(0, str(T))
sys.argv = ["x", str(T), str(W / "p10/app.glon"), str(W / "probe01a-g")]
import am01_probe as P  # noqa: E402

GUARD = ("CREATE TRIGGER IF NOT EXISTS rollback_must_change_guard BEFORE INSERT ON sessions WHEN EXISTS "
         "(SELECT 1 FROM student_password_state WHERE student_id=NEW.student_id AND must_change_password=1) "
         "BEGIN SELECT RAISE(ABORT,'password change required'); END")
Q = "SELECT student_id, lesson_id, version, state_json FROM student_lessons ORDER BY 1,2"
io = pathlib.Path(tempfile.mkdtemp(prefix="guard-", dir=str(W)))
shutil.copy2(W / "probe01a" / "rollback-io" / "accounts.db", io / "accounts.db")
db = sqlite3.connect(str(io / "accounts.db"))
db.execute("BEGIN IMMEDIATE")
fl = db.execute("SELECT COUNT(*) FROM student_password_state WHERE must_change_password=1").fetchone()[0]
rv = db.execute("UPDATE sessions SET revoked_at=strftime('%s','now') WHERE revoked_at IS NULL AND student_id IN "
                "(SELECT student_id FROM student_password_state WHERE must_change_password=1)").rowcount
db.execute(GUARD)
db.commit()
before = db.execute(Q).fetchall()
db.close()
print("flagged", fl, "revoked", rv)
res = {}
srv, port = P.start((W / "p10/app.glon").read_text(), io, "http/listen 9455")
try:
    res["flagged temp login"] = [P.A.Client(port).login("amroll1", "rolltemp-1")[0] for _ in range(3)]
    res["flagged wrong password"] = P.A.Client(port).login("amroll1", "wrong-pass-1")[0]
    st, _ = P.A.create_student(port, "amguardok", "Guard OK", "guardok-123")
    c = P.A.Client(port)
    st2, _ = c.login("amguardok", "guardok-123")
    st3, _, _ = c.save("g-lesson", P.A.state_for("g-lesson", 3), version=0, completed=1, slide=3)
    res["unflagged create/login/save"] = (st, st2, st3)
    st, _ = P.A.reset_student(port, "amroll1", "p10reset-1")
    res["pilot-10 teacher reset, then login"] = (st, P.A.Client(port).login("amroll1", "p10reset-1")[0])
finally:
    srv.stop()
log = (io / "server.log").read_text(errors="replace") if (io / "server.log").exists() else ""
after = sqlite3.connect(str(io / "accounts.db")).execute(Q).fetchall()
for k, v in res.items():
    print(k, v)
ok = (all(s != 200 for s in res["flagged temp login"]) and res["flagged wrong password"] == 401
      and res["unflagged create/login/save"] == (201, 200, 200) and "halt" not in log and "drain failed" not in log
      and all(r in after for r in before))
print("AM01A_GUARD", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
