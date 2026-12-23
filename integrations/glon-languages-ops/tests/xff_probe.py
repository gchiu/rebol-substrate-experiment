#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27: which client address does the app record for failed logins?

Runs against a replica (setup_replica.sh). Creates one synthetic student, sends
three wrong-password logins through the edge proxy, once with no client header
and once with a forged X-Forwarded-For, then reads the replica's login_rate keys.

  xff_probe.py REPLICA_DIR
Prints address keys only (no passwords).
"""
import os, secrets, sqlite3, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))

rep = os.path.abspath(sys.argv[1])
env = dict(l.strip().split("=", 1) for l in open(os.path.join(rep, "replica.env")) if "=" in l)
os.environ.setdefault("GLC_CONNECT", "127.0.0.1:" + env["P_EDGE"])
os.environ.setdefault("GLC_TEACHER_PASS_FILE", os.path.join(rep, "private", "teacher.pass"))
import glc  # noqa: E402

t = glc.Teacher()
for forged in (None, "203.0.113.77"):
    user = "xff" + secrets.token_hex(3)
    st, d = t.create_student(user, "Pw-" + secrets.token_urlsafe(12))
    assert st == 201, (st, d)
    dev = glc.Device("probe", extra_headers={"X-Forwarded-For": forged} if forged else None)
    for _ in range(3):
        st, _, _ = dev.login(user, "wrong-password-" + secrets.token_hex(2))
        assert st == 401, st
db = sqlite3.connect(f"file:{os.path.join(rep, 'io', 'accounts.db')}?mode=ro", uri=True)
keys = db.execute("SELECT key, failures FROM login_rate WHERE key LIKE 'ip:%'").fetchall()
print("address keys recorded by the app:", keys)
print("APP_SEES_PROXY_ADDRESS" if any(k == "ip:127.0.0.1" for k, _ in keys) else "APP_SEES_CLIENT_ADDRESS")
print("FORGED_HEADER_HONOURED" if any("203.0.113.77" in k for k, _ in keys) else "FORGED_HEADER_IGNORED")
