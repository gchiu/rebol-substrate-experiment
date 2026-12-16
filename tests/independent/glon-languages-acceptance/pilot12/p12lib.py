"""Minimal independent HTTP client for the Pilot-12 acceptance stack (Claude).

Talks to the Caddy edge exactly as a browser or the teacher dashboard would:
students by cookie + CSRF token, the teacher by basic auth on the edge (the
edge strips client X-Glon-Teacher and sets it itself). No candidate helper code
is imported.
"""
import http.client
import json
import pathlib
import ssl
import urllib.parse

CTX = ssl._create_unverified_context()
EN = "cantonese-foundations"
ZH = "yue-for-mandarin-01"


class Stack:
    def __init__(self, d):
        self.d = pathlib.Path(d)
        self.port = int((self.d / "edge.port").read_text())
        self.backend = int((self.d / "backend.port").read_text())
        u, p = (self.d / "stack.priv").read_text().split("\n")[:2]
        import base64
        self.tauth = "Basic " + base64.b64encode(("%s:%s" % (u, p)).encode()).decode()
        self.origin = "https://127.0.0.1:%d" % self.port

    def raw(self, method, path, body=None, headers=None, port=None):
        c = http.client.HTTPSConnection("127.0.0.1", port or self.port, context=CTX, timeout=60)
        if isinstance(body, str):
            body = body.encode()
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        hdrs = r.getheaders()
        c.close()
        try:
            j = json.loads(data) if data else None
        except ValueError:
            j = None
        return r.status, j, data, hdrs

    # ---- teacher (through the edge, basic auth) ----
    def teacher(self, method, path, form=None, auth=True, extra=None):
        h = {"Origin": self.origin}
        if auth:
            h["Authorization"] = self.tauth
        if form is not None:
            h["Content-Type"] = "application/x-www-form-urlencoded"
        h.update(extra or {})
        body = urllib.parse.urlencode(form) if form is not None else ("" if method == "POST" else None)
        st, j, raw, _ = self.raw(method, path, body, h)
        return st, j

    def hash_pw(self, pw):
        st, j = self.teacher("POST", "/api/teacher/hash", {"password": pw})
        assert st == 200, (st, j)
        return j["salt"], j["hash"]

    def create_student(self, username, display, pw, class_id=None):
        salt, h = self.hash_pw(pw)
        q = {"username": username, "display_name": display}
        if class_id is not None:
            q["class_id"] = class_id
        return self.teacher("POST", "/api/teacher/students?" + urllib.parse.urlencode(q), {"salt": salt, "hash": h})

    def classes(self):
        st, j = self.teacher("GET", "/api/teacher/classes")
        assert st == 200, (st, j)
        return j

    def create_class(self, name, course):
        return self.teacher("POST", "/api/teacher/classes?" + urllib.parse.urlencode({"name": name, "course_id": course}))

    def enrol(self, username, action, class_id=None):
        q = {"username": username, "action": action}
        if class_id is not None:
            q["class_id"] = class_id
        return self.teacher("POST", "/api/teacher/enrolments?" + urllib.parse.urlencode(q))

    def supp(self, action, username=None, course=None, grant_id=None):
        q = {"action": action}
        if username:
            q["username"] = username
        if course:
            q["course_id"] = course
        if grant_id:
            q["grant_id"] = grant_id
        return self.teacher("POST", "/api/teacher/supplementary?" + urllib.parse.urlencode(q))

    def reset(self, username, temp):
        salt, h = self.hash_pw(temp)
        return self.teacher("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": username, "action": "reset"}), {"salt": salt, "hash": h})

    def manage(self, username, action):
        return self.teacher("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": username, "action": action}))

    def students(self, **q):
        return self.teacher("GET", "/api/teacher/students" + ("?" + urllib.parse.urlencode(q) if q else ""))

    def progress(self, **q):
        return self.teacher("GET", "/api/teacher/progress" + ("?" + urllib.parse.urlencode(q) if q else ""))

    def student(self, username, pw):
        return Student(self, username, pw)


class Student:
    def __init__(self, stack, username, pw):
        self.s, self.u, self.pw = stack, username, pw
        self.cookie = None
        self.csrf = None

    def login(self, pw=None):
        st, j, _, hdrs = self.s.raw("POST", "/api/login", urllib.parse.urlencode({"username": self.u, "password": pw or self.pw}),
                                    {"Content-Type": "application/x-www-form-urlencoded", "Origin": self.s.origin})
        if st == 200:
            self.cookie = [v.split(";")[0] for k, v in hdrs if k.lower() == "set-cookie"][0]
            self.csrf = j.get("csrf")
        return st, j

    def h(self, extra=None):
        h = {"Origin": self.s.origin}
        if self.cookie:
            h["Cookie"] = self.cookie
        if self.csrf:
            h["X-CSRF-Token"] = self.csrf
        h.update(extra or {})
        return h

    def session(self):
        st, j, _, _ = self.s.raw("GET", "/api/session", None, self.h())
        return st, j

    def sync(self, course=None, **q):
        if course is not None:
            q["course"] = course
        st, j, _, _ = self.s.raw("GET", "/api/sync" + ("?" + urllib.parse.urlencode(q) if q else ""), None, self.h())
        return st, j

    def save(self, course, lesson, slide=1, completed=0, version=0, item_suffix="c1", rating=3, hid=None):
        key = "%s:%s" % (lesson, item_suffix)
        state = {"items": {key: {"reading": {"interval": 1, "ease100": 250, "reps": 1, "due": 1000, "lapses": 0}}},
                 "history": [{"id": hid or ("%s-%s-%s-%d" % (self.u, course, lesson, slide)), "ts": 1700000000 + slide,
                              "itemKey": key, "modality": "reading", "rating": rating}]}
        q = {"lesson": lesson, "started": 1, "completed": completed, "slide": slide, "version": version}
        if course is not None:
            q["course"] = course
        st, j, _, _ = self.s.raw("PUT", "/api/lesson?" + urllib.parse.urlencode(q), json.dumps(state),
                                 self.h({"Content-Type": "application/json"}))
        return st, j

    def change_password(self, cur, new):
        st, j, _, hdrs = self.s.raw("POST", "/api/account/password",
                                    urllib.parse.urlencode({"current_password": cur, "new_password": new, "confirm_password": new}),
                                    self.h({"Content-Type": "application/x-www-form-urlencoded"}))
        return st, j

    def logout(self):
        st, j, _, _ = self.s.raw("POST", "/api/logout", "", self.h())
        return st, j


def lessons_of(sync_json):
    """lesson_id -> row from a /api/sync response (tolerant of field naming)."""
    rows = (sync_json or {}).get("lessons") or (sync_json or {}).get("rows") or []
    out = {}
    for r in rows:
        k = r.get("lesson") or r.get("lesson_id") or r.get("id")
        out[k] = r
    return out
