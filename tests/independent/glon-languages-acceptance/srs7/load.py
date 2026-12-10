#!/usr/bin/env python3
"""Scripted load beside the browsers.

usage: load.py WORK victim USER SECONDS     -- session+sync+save every ~2 s, latency log
       load.py WORK hostile USER SECONDS    -- malformed/oversized/auth-abuse traffic
       load.py WORK errorpath USER COUNT    -- SQLite error paths (duplicate create, bad login) with a canary
Writes WORK/load-MODE-USER.json and prints a summary.
"""
import collections, json, os, random, sys, time, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import gl

work, mode, user, amount = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
acc = gl.accounts(work)
out = []
F = gl.FORM


def victim():
    s = gl.Student(user, acc[user]); st, b, dt = s.login(); out.append(("login", time.time(), st, dt))
    ver, n, end = 0, 0, time.time() + amount
    while time.time() < end:
        t = time.time(); st, _, _, dt = gl.req("GET", "/api/session", None, s.H()); out.append(("session", t, st, dt))
        t = time.time(); st, rows = s.sync(); out.append(("sync", t, st, time.time() - t))
        for r in rows:
            if r["lesson"] == "fsi-02-day-06":
                ver = r["version"]
        state = {"items": {}, "history": []}
        t = time.time(); st, b, _, dt = s.put("fsi-02-day-06", state, version=ver, slide=n % 20); out.append(("save", t, st, dt))
        if st == 200:
            ver = (gl.js(b) or {}).get("version", ver)
        n += 1
        time.sleep(max(0, 2 - (time.time() - t)))


def hostile():
    s = gl.Student(user, acc[user]); s.login()
    rnd = random.Random(7)
    login = lambda body: gl.req("POST", "/api/login", body, F)
    cases = {
        "login-bad-pct": lambda: login("username=%zz%&password=%G1"),
        "login-trunc-pct": lambda: login("username=abc%4&password=x%"),
        "login-1000B-pct": lambda: login("username=a&password=" + "%41" * 325),
        "login-1025B": lambda: login("username=a&password=" + "A" * 1006),
        "login-12KB-pct": lambda: login("username=a&password=" + "%41" * 4000),
        "login-20KB": lambda: login("username=a&password=" + "A" * 20000),
        "login-long-user": lambda: login(urllib.parse.urlencode({"username": "u" * rnd.choice([65, 300, 900]), "password": "whatever123"})),
        "login-binary": lambda: login(bytes(rnd.randrange(256) for _ in range(300))),
        "hash-2KB": lambda: gl.req("POST", "/api/teacher/hash", "password=" + "p" * 2000, F, auth=gl.TEACHER),
        "save-bad-utf8": lambda: s.put("fsi-01-day-01", None, raw=b'{"items":{},"history":[],"x":"\xff\xfe\xc0\xaf"}'),
        "save-overlong-utf8": lambda: s.put("fsi-01-day-01", None, raw=b'{"items":{},"history":["\xe0\x80\xaf"]}'),
        "save-bad-json": lambda: s.put("fsi-01-day-01", None, raw='{"items":{,"history":['),
        "save-wrong-types": lambda: s.put("fsi-01-day-01", None, raw='{"items":[],"history":{}}'),
        "save-unknown-key": lambda: s.put("fsi-01-day-01", None, raw='{"items":{},"history":[],"evil":1}'),
        "save-foreign-key": lambda: s.put("fsi-01-day-01", {"items": {"fsi-09-day-09:x:1": {"reading": {"interval": 1, "ease100": 250, "reps": 1, "due": 1, "lapses": 0}}}, "history": []}),
        "save-8193": lambda: s.put("fsi-01-day-01", None, raw='{"items":{},"history":[],"prefs":{"p":"' + "a" * 8160 + '"}}'),
        "save-11KB": lambda: s.put("fsi-01-day-01", None, raw='{"items":{},"history":[],"prefs":{"p":"' + "a" * 11000 + '"}}'),
        "save-60KB": lambda: s.put("fsi-01-day-01", None, raw='{"items":{},"history":[],"prefs":{"p":"' + "a" * 60000 + '"}}'),
        "save-bad-course": lambda: s.put("fsi-01-day-01", {"items": {}, "history": []}, course="../x"),
        "save-bad-lesson": lambda: s.put("../../etc", {"items": {}, "history": []}),
        "save-long-lesson": lambda: s.put("l" * rnd.choice([97, 500, 3000]), {"items": {}, "history": []}),
        "save-pct-lesson": lambda: gl.req("PUT", "/api/lesson?lesson=" + "%41" * 800 + "&version=0", '{"items":{},"history":[]}', s.H({"Content-Type": "application/json"})),
        "save-neg": lambda: s.put("fsi-01-day-01", {"items": {}, "history": []}, slide=-5),
        "save-no-csrf": lambda: gl.req("PUT", "/api/lesson?lesson=fsi-01-day-01&version=0", '{"items":{},"history":[]}', {"Cookie": s.cookie, "Content-Type": "application/json"}),
        "sync-long-after": lambda: gl.req("GET", "/api/sync?after=" + "z" * 3000, None, s.H()),
        "teacher-forged": lambda: gl.req("GET", "/api/teacher/progress", None, {"X-Glon-Teacher": "1"}),
    }
    end = time.time() + amount
    while time.time() < end:
        name = rnd.choice(list(cases)); t = time.time(); r = cases[name]()
        out.append((name, t, r[0], r[3], r[1][:60].decode("utf8", "replace")))
        time.sleep(rnd.uniform(0.2, 0.8))


def errorpath():
    """Duplicate-username creation and invalid logins, then a canary login+save after every 50."""
    v = gl.Student(user, acc[user])
    kinds = [
        ("dup-create", lambda: gl.req("POST", "/api/teacher/students?username=" + user + "&display_name=x", "salt=" + "a" * 32 + "&hash=" + "b" * 64, F, auth=gl.TEACHER)),
        ("login-long-user", lambda: gl.req("POST", "/api/login", urllib.parse.urlencode({"username": "u" * 900, "password": "whatever123"}), F)),
        ("login-unknown", lambda: gl.req("POST", "/api/login", urllib.parse.urlencode({"username": "nosuch" + str(time.time_ns() % 100000), "password": "whatever123"}), F)),
        ("sync-no-session", lambda: gl.req("GET", "/api/sync?after=", None, {"Cookie": "glsa_session=" + "0" * 64})),
        ("save-invalid-state", lambda: v.put("fsi-01-day-01", None, raw='{"items":[]}')),
    ]
    v.login()
    sent, canaries = 0, []
    while sent < amount:
        for _ in range(50):
            name, f = kinds[sent % len(kinds)]
            t = time.time(); r = f(); out.append((name, t, r[0], r[3], r[1][:60].decode("utf8", "replace"))); sent += 1
        c = gl.Student(user, acc[user]); st, _, dt = c.login()
        st2, rows = c.sync()
        canaries.append((sent, st, st2))
        if st != 200 or st2 != 200:
            print("CANARY FAILED after", sent, st, st2, flush=True)
            break
    print("canaries ok:", sum(1 for _, a, b in canaries if a == 200 and b == 200), "/", len(canaries))


{"victim": victim, "hostile": hostile, "errorpath": errorpath}[mode]()
json.dump(out, open(os.path.join(work, f"load-{mode}-{user}.json"), "w"))
agg = collections.defaultdict(collections.Counter)
for o in out:
    agg[o[0]][o[2]] += 1
lat = sorted(o[3] for o in out)
for k in sorted(agg):
    print(f"  {k:22s} {dict(agg[k])}")
print(mode, user, "requests", len(out), "5xx/-1", sum(1 for o in out if o[2] >= 500 or o[2] < 0),
      "p50", round(lat[len(lat) // 2], 3), "p95", round(lat[int(len(lat) * .95)], 3), "max", round(lat[-1], 2))
