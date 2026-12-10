#!/usr/bin/env python3
"""SRS8: server-enforced preservation test.

Two chunk saves add e1 and e2; a stale third save sends only e1.  The server
must still hold e1 and e2.  A base item row saved with item A, then a stale row
with only item B, must keep both A and B (json_patch).
"""
import base64, json, os, secrets, ssl, http.client, urllib.parse

HOST = os.environ.get("S8_HOST", "160.30.240.168")
PORT = int(os.environ.get("S8_PORT", "9456"))
ctx = ssl._create_unverified_context()
STU = "Basic " + base64.b64encode((os.environ.get("S8_BASIC_USER", "canto") + ":" + os.environ.get("S8_BASIC_PASS", "test")).encode()).decode()
TEA = "Basic " + base64.b64encode((os.environ.get("S8_TEACHER_USER", "teacher") + ":" + os.environ.get("S8_TEACHER_PASS", "test")).encode()).decode()
SUF = secrets.token_hex(3)
USER = "s8merge-" + SUF
PASS = secrets.token_hex(10)
COURSE = "cantonese-foundations"

def req(path, method="GET", body=None, auth=STU, cookie=None, csrf=None):
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=30)
    h = {"Authorization": auth}
    data = body.encode() if isinstance(body, str) else body
    if data is not None:
        h["Content-Length"] = str(len(data))
        h["Content-Type"] = "application/x-www-form-urlencoded" if path.startswith(("/api/login", "/api/teacher/hash", "/api/teacher/students")) else "application/json"
    if cookie: h["Cookie"] = cookie
    if csrf: h["X-CSRF-Token"] = csrf
    c.request(method, path, body=data, headers=h)
    r = c.getresponse(); b = r.read().decode("utf-8", "replace"); hs = dict(r.getheaders()); c.close()
    return r.status, b, hs

st, b, _ = req("/api/teacher/hash", "POST", urllib.parse.urlencode({"password": PASS}), TEA)
h = json.loads(b)
st, b, _ = req("/api/teacher/students?username=" + USER + "&display_name=S8+Merge", "POST",
               urllib.parse.urlencode({"salt": h["salt"], "hash": h["hash"]}), TEA)
assert st == 201, (st, b)
st, b, hs = req("/api/login", "POST", urllib.parse.urlencode({"username": USER, "password": PASS}))
csrf = json.loads(b)["csrf"]; cookie = hs["Set-Cookie"].split(";")[0]

def ev(i):
    return {"id": "e%d" % i, "ts": i, "itemKey": COURSE + ":expr:x", "modality": "recall", "rating": 2, "interval": 1, "due": i + 1}

def save(lesson, state, version):
    q = "/api/lesson?lesson=%s&course=%s&started=0&completed=0&slide=0&version=%d" % (lesson, COURSE, version)
    return req(q, "PUT", json.dumps(state), cookie=cookie, csrf=csrf)[:2]

assert save("__srs_h_test_0", {"items": {}, "history": [ev(1)]}, 0)[0] == 200
assert save("__srs_h_test_0", {"items": {}, "history": [ev(2)]}, 1)[0] == 200
assert save("__srs_h_test_0", {"items": {}, "history": [ev(1)]}, 2)[0] == 200
k1, k2 = COURSE + ":expr:a", COURSE + ":expr:b"
st1 = {"items": {k1: {"recall": {"interval": 1, "ease100": 250, "reps": 1, "due": 2, "lapses": 0}}}, "history": []}
st2 = {"items": {k2: {"recall": {"interval": 1, "ease100": 250, "reps": 1, "due": 2, "lapses": 0}}}, "history": []}
assert save("__srs_test_base", st1, 0)[0] == 200
assert save("__srs_test_base", st2, 1)[0] == 200

# Read back through the API (history included).
after = ""; rows = []
while True:
    st, b, _ = req("/api/sync?course=%s&after=%s" % (COURSE, urllib.parse.quote(after)), cookie=cookie)
    d = json.loads(b); rows += d.get("rows", [])
    if d.get("done") or not d.get("next"): break
    after = d["next"]
events = [h for r in rows if r["lesson"] == "__srs_h_test_0" for h in (r["state"].get("history") or [])]
base = next(r for r in rows if r["lesson"] == "__srs_test_base")
items = sorted(base["state"].get("items", {}).keys())
print(json.dumps({"events": [e["id"] for e in events], "unique": len({e["id"] for e in events}), "items": items}, indent=1))
assert [e["id"] for e in events].count("e1") == 1
assert [e["id"] for e in events].count("e2") == 1
assert k1 in items and k2 in items
