# Independent acceptance client for Glon Languages accounts staging.
# Talks to the public Caddy endpoint only; never imports application code.
#
# Configuration comes only from the environment; nothing site-specific is stored here.
#   GLA_HOST, GLA_PORT                    endpoint (required; port defaults to 443)
#   GLA_SITE_USER, GLA_SITE_PASS          shared student Basic credentials in front of the app (required)
#   GLA_TEACHER_USER, GLA_TEACHER_PASS    teacher Basic credentials (required)
#   GLA_COURSE                            course id (default cantonese-foundations)
#   GLA_VERIFY_TLS=1                      verify the server certificate (default off: staging uses a private CA)
import base64, http.client, json, os, secrets, ssl, sys, time, urllib.parse


def _env(name, default=None):
    v = os.environ.get(name, default)
    if v is None or v == "":
        sys.exit(f"{name} is not set; see tests/independent/glon-languages-acceptance/README.md")
    return v


HOST = _env("GLA_HOST")
PORT = int(_env("GLA_PORT", "443"))
BASE = f"https://{HOST}:{PORT}"
SITE = (_env("GLA_SITE_USER"), _env("GLA_SITE_PASS"))
TEACH = (_env("GLA_TEACHER_USER"), _env("GLA_TEACHER_PASS"))
COURSE = os.environ.get("GLA_COURSE", "cantonese-foundations")
CTX = ssl.create_default_context() if os.environ.get("GLA_VERIFY_TLS") == "1" else ssl._create_unverified_context()
FORM = {"Content-Type": "application/x-www-form-urlencoded"}


def basic(pair):
    return "Basic " + base64.b64encode(f"{pair[0]}:{pair[1]}".encode()).decode()


STUDENT = basic(SITE)
TEACHER = basic(TEACH)


def req(method, path, body=None, headers=None, auth=STUDENT, timeout=60):
    """One request on a fresh connection. Returns (status, body, headers, seconds).
    status is -1 on a connection error or timeout."""
    h = {"Authorization": auth} if auth else {}
    if headers:
        h.update(headers)
    if isinstance(body, str):
        body = body.encode()
    t = time.time()
    c = http.client.HTTPSConnection(HOST, PORT, context=CTX, timeout=timeout)
    try:
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        return r.status, data, {k.lower(): v for k, v in r.getheaders()}, time.time() - t
    except Exception as e:  # noqa: BLE001 - recorded as a failed request
        return -1, str(e).encode(), {}, time.time() - t
    finally:
        c.close()


def js(b):
    try:
        return json.loads(b)
    except Exception:  # noqa: BLE001
        return None


def create_student(username, password, display=None):
    st, b, _, _ = req("POST", "/api/teacher/hash", urllib.parse.urlencode({"password": password}), FORM, auth=TEACHER)
    if st != 200:
        return st, b
    d = js(b)
    q = urllib.parse.urlencode({"username": username, "display_name": display or username})
    st, b, _, _ = req("POST", "/api/teacher/students?" + q,
                      urllib.parse.urlencode({"salt": d["salt"], "hash": d["hash"]}), FORM, auth=TEACHER)
    return st, b


def new_accounts(work, names, prefix):
    """Create disposable accounts with random passwords; store them in work/accounts.json (never in the repo)."""
    path = os.path.join(work, "accounts.json")
    acc = json.load(open(path)) if os.path.exists(path) else {}
    for n in names:
        u = f"{prefix}{n}"
        pw = "Ga-" + secrets.token_urlsafe(12)
        st, b = create_student(u, pw)
        if st != 201:
            raise SystemExit(f"create {u}: {st} {b[:80]!r}")
        acc[u] = pw
    json.dump(acc, open(path, "w"), indent=1)
    return acc


def accounts(work):
    return json.load(open(os.path.join(work, "accounts.json")))


class Student:
    def __init__(self, user, password):
        self.u, self.p, self.cookie, self.csrf = user, password, None, None

    def login(self, body=None):
        st, b, h, dt = req("POST", "/api/login",
                           body if body is not None else urllib.parse.urlencode({"username": self.u, "password": self.p}), FORM)
        if st == 200:
            self.cookie = h.get("set-cookie", "").split(";")[0]
            self.csrf = js(b).get("csrf")
        return st, b, dt

    def H(self, extra=None):
        h = {"Cookie": self.cookie or "", "X-CSRF-Token": self.csrf or ""}
        if extra:
            h.update(extra)
        return h

    def put(self, lesson, state, version=0, course=COURSE, started=1, completed=0, slide=0, raw=None):
        q = urllib.parse.urlencode({"lesson": lesson, "course": course, "started": started,
                                    "completed": completed, "slide": slide, "version": version})
        body = raw if raw is not None else json.dumps(state, ensure_ascii=False)
        return req("PUT", "/api/lesson?" + q, body, self.H({"Content-Type": "application/json"}))

    def sync(self, course=COURSE):
        rows, after, pages = [], "", 0
        while True:
            st, b, _, _ = req("GET", "/api/sync?after=" + urllib.parse.quote(after) + "&course=" + course, None, self.H())
            pages += 1
            if st != 200:
                return st, rows
            d = js(b)
            rows += d.get("rows", [])
            if d.get("done") or not d.get("next"):
                self.pages = pages
                return 200, rows
            after = d["next"]


def server_summary(rows):
    """Reduce /api/sync rows to the facts the acceptance tests compare."""
    hist, items, lessons, sizes = [], {}, {}, []
    for r in rows:
        lid = r["lesson"]
        st = r.get("state") or {}
        sizes.append(len(json.dumps(st, ensure_ascii=False, separators=(",", ":")).encode()))
        if lid.startswith("__srs_h"):
            hist += st.get("history") or []
        elif lid.startswith("__srs_"):
            items.update(st.get("items") or {})
        elif not lid.startswith("__"):
            lessons[lid] = {"started": r.get("started"), "completed": r.get("completed"), "last_slide": r.get("last_slide")}
    ids = [h.get("id") for h in hist]
    return {"events": len(hist), "ids": ids, "unique_ids": len({i for i in ids if i}), "null_ids": sum(1 for i in ids if not i),
            "again": sum(1 for h in hist if h.get("rating") == 0), "items": items, "lessons": lessons,
            "completed": sorted(k for k, v in lessons.items() if v["completed"]), "rows": len(rows),
            "max_row_bytes": max(sizes or [0]), "hist": hist}
