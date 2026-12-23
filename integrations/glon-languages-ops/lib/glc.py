"""GL-LANG-OPS-JAN27 classroom client for an isolated replica (or, read-only, the live site).

Speaks the same HTTP API as the student app (student/cloud.js) and the teacher
pages, through the edge proxy, with TLS SNI and Host set to learn.tungjung.nz.

Configuration (environment):
  GLC_CONNECT   host:port to connect to (e.g. 127.0.0.1:9611)
  GLC_HOST      TLS/Host name (default learn.tungjung.nz)
  GLC_TEACHER_PASS_FILE   file holding the replica's synthetic teacher password
  GLC_VERIFY=1  verify certificates (default off: replicas use a Caddy local CA)

Passwords are never printed. Each Device keeps one persistent connection, as a
browser tab does, and reconnects after a network error.
"""
import base64, http.client, json, os, socket, ssl, time, urllib.parse

CONNECT = os.environ.get("GLC_CONNECT", "127.0.0.1:9611")
HOST = os.environ.get("GLC_HOST", "learn.tungjung.nz")
C_HOST, C_PORT = CONNECT.rsplit(":", 1)
C_PORT = int(C_PORT)
CTX = ssl.create_default_context() if os.environ.get("GLC_VERIFY") == "1" else ssl._create_unverified_context()
FORM = {"Content-Type": "application/x-www-form-urlencoded"}
COURSE_EN = "cantonese-foundations"
COURSE_ZH = "yue-for-mandarin-01"


class _Conn(http.client.HTTPSConnection):
    """HTTPS to C_HOST:C_PORT with SNI/Host = HOST."""
    def __init__(self, timeout):
        super().__init__(HOST, C_PORT, context=CTX, timeout=timeout)

    def connect(self):
        sock = socket.create_connection((C_HOST, C_PORT), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=HOST)


def js(b):
    try:
        return json.loads(b)
    except Exception:  # noqa: BLE001
        return None


def lesson_state(lesson, n_items=6, reviews=1, best=None, now=None):
    """A lesson state that passes the app's validation (app/state-check-sql):
    items keyed "<lesson>:<card>" with SRS fields per modality, review history,
    and the lesson summary."""
    now = int(now or time.time() * 1000)
    items, history = {}, []
    for k in range(n_items):
        key = f"{lesson}:c{k}"
        items[key] = {"reading": {"interval": 1 + k % 3, "ease100": 250, "reps": reviews, "due": now + 86400000, "lapses": 0}}
        for r in range(reviews):
            history.append({"id": f"{key}-{r}-{now}", "ts": now - r, "itemKey": key, "modality": "reading",
                            "rating": 3, "interval": 1, "due": now + 86400000})
    st = {"items": items, "history": history}
    if best is not None:
        st["lesson"] = {"best": best, "reviewEnrolled": True}
    return st


class Device:
    """One browser tab: persistent connection, cookie and CSRF token."""

    def __init__(self, name="", timeout=30, extra_headers=None):
        self.name, self.timeout = name, timeout
        self.conn, self.cookie, self.csrf = None, None, None
        self.extra = dict(extra_headers or {})
        self.log = []          # (t_start, method, path_kind, status, seconds)

    def close(self):
        if self.conn:
            try:
                self.conn.close()
            except Exception:  # noqa: BLE001
                pass
        self.conn = None

    def req(self, method, path, body=None, headers=None, kind=None, auth=None):
        h = {"Host": HOST}
        h.update(self.extra)
        if self.cookie:
            h["Cookie"] = self.cookie
        if self.csrf and (method not in ("GET", "HEAD") or path.startswith("/api/")):   # as student/cloud.js
            h["X-CSRF-Token"] = self.csrf
        if auth:
            h["Authorization"] = auth
        if headers:
            h.update(headers)
        if isinstance(body, str):
            body = body.encode()
        t = time.time()
        for attempt in (0, 1):
            try:
                if self.conn is None:
                    self.conn = _Conn(self.timeout)
                self.conn.request(method, path, body=body, headers=h)
                r = self.conn.getresponse()
                data = r.read()
                hdrs = {k.lower(): v for k, v in r.getheaders()}
                if hdrs.get("connection", "").lower() == "close":
                    self.close()
                dt = time.time() - t
                self.log.append((t, method, kind or path.split("?")[0], r.status, dt))
                return r.status, data, hdrs, dt
            except (http.client.RemoteDisconnected, BrokenPipeError, ConnectionResetError) as e:
                self.close()          # a kept-alive connection the server closed: retry once
                if attempt:
                    dt = time.time() - t
                    self.log.append((t, method, kind or path.split("?")[0], -1, dt))
                    return -1, str(e).encode(), {}, dt
            except Exception as e:  # noqa: BLE001 - timeouts and refusals are recorded as -1
                self.close()
                dt = time.time() - t
                self.log.append((t, method, kind or path.split("?")[0], -1, dt))
                return -1, str(e).encode(), {}, dt

    # ---- student API (student/cloud.js) ----
    def login(self, username, password):
        st, b, h, dt = self.req("POST", "/api/login",
                                urllib.parse.urlencode({"username": username, "password": password}), FORM, kind="/api/login")
        if st == 200:
            self.cookie = h.get("set-cookie", "").split(";")[0]
            self.csrf = (js(b) or {}).get("csrf")
        return st, js(b), dt

    def session(self):
        st, b, _, dt = self.req("GET", "/api/session")
        return st, js(b), dt

    def change_password(self, current, new):
        st, b, _, dt = self.req("POST", "/api/account/password",
                                urllib.parse.urlencode({"current_password": current, "new_password": new, "confirm_password": new}), FORM)
        return st, js(b), dt

    def logout(self):
        return self.req("POST", "/api/logout", "", FORM)

    def put(self, course, lesson, state, version, started=1, completed=0, slide=0):
        q = urllib.parse.urlencode({"lesson": lesson, "course": course, "started": started,
                                    "completed": completed, "slide": slide, "version": version})
        st, b, _, dt = self.req("PUT", "/api/lesson?" + q, json.dumps(state, ensure_ascii=False, separators=(",", ":")),
                                {"Content-Type": "application/json"}, kind="/api/lesson PUT")
        return st, js(b), dt

    def sync(self, course):
        rows, after, pages, total = [], "", 0, 0.0
        while True:
            st, b, _, dt = self.req("GET", "/api/sync?after=" + urllib.parse.quote(after) + "&course=" + course,
                                    kind="/api/sync")
            pages += 1
            total += dt
            if st != 200:
                return st, rows, pages, total
            d = js(b) or {}
            rows += d.get("rows", [])
            if d.get("done") or not d.get("next"):
                return 200, rows, pages, total
            after = d["next"]

    def get_static(self, path):
        st, b, _, dt = self.req("GET", path, kind="static")
        return st, len(b) if isinstance(b, (bytes, bytearray)) else 0, dt


# ---- teacher API (classroom/teacher.html, classroom/progress.html) ----
def teacher_auth():
    pw = open(os.environ["GLC_TEACHER_PASS_FILE"]).read().strip()
    return "Basic " + base64.b64encode(f"teacher:{pw}".encode()).decode()


class Teacher(Device):
    def __init__(self, **kw):
        super().__init__("teacher", **kw)
        self.auth = teacher_auth()
        self.extra["Origin"] = f"https://{HOST}"

    def t(self, method, path, body=None):
        headers = FORM if body is not None else None
        st, b, _, dt = self.req(method, path, body, headers, auth=self.auth, kind="teacher " + path.split("?")[0])
        return st, js(b) if b else None, dt

    def hash_password(self, password):
        return self.t("POST", "/api/teacher/hash", urllib.parse.urlencode({"password": password}))

    def create_student(self, username, password, display=None):
        st, d, _ = self.hash_password(password)
        if st != 200:
            return st, d
        q = urllib.parse.urlencode({"username": username, "display_name": display or username})
        st, d, _ = self.t("POST", "/api/teacher/students?" + q, urllib.parse.urlencode({"salt": d["salt"], "hash": d["hash"]}))
        return st, d
