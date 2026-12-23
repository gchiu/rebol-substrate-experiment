#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 thirty-student classroom load test against an isolated replica.

  classroom_load.py REPLICA_DIR OUT_DIR [--minutes 65] [--students 30] [--seed N]

Thresholds (THRESHOLDS below) are written to OUT_DIR/thresholds.json before
any traffic starts and are not changed afterwards.

Workload, modelled on student/cloud.js:
  * three classes of ten, each behind one classroom address (X-Forwarded-For
    through a trusted edge), all signing in within ~30 s at the start with
    temporary passwords, then the compulsory password change;
  * each student answers a card every 4-12 s; 600 ms later the client saves the
    lesson row, the SRS history row (__srs_h_*), and every 4th answer the SRS
    base row (__srs_*); 409 -> re-sync the row and retry; failures retry with
    exponential backoff (1 s .. 30 s) keeping pending changes, as cloud.js does;
  * lesson changes every ~8 minutes; revalidate (session + sync) every ~5 min;
  * six students have a second device working at the same time (shared rows);
  * six students hold Mandarin access and switch edition every ~10 minutes;
  * teacher dashboard: class progress every 30 s, student list every 60 s;
  * network interruptions: at 12, 24 and 36 min five students go offline for
    30-90 s (saves queue up) and reconnect; at 48 min the replica app is
    restarted once (planned, like a deploy) to measure recovery;
  * the one-hour session limit is reached near the end: on 401 the student
    signs in again after 10-30 s, pending changes kept.

Measured: per-endpoint latency, throughput, failures (outside planned
interruptions), replica CPU and memory, system MemAvailable, active swapping,
PSI, live classroom latency through the real edge (protection), database
integrity, and every acknowledged save checked against the final database
(lost progress) and for duplicated history entries.

Abort guard: stops the run if MemAvailable < 200 MB for 3 samples, memory PSI
full avg10 > 25, swapping > 1500 pages/s for 3 samples, or the live classroom
check fails or exceeds 3 s three times in a row.
"""
import argparse, json, os, random, sqlite3, statistics, subprocess, sys, threading, time, urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))

THRESHOLDS = {
    "latency_p95_s": {"login": 2.0, "save": 0.5, "sync": 1.0, "session": 0.3, "teacher_progress": 1.5, "static": 0.5},
    "latency_p99_s": {"save": 1.5},
    "unplanned_failure_rate_max": 0.001,       # 5xx / transport errors outside planned interruptions
    "lost_acknowledged_saves_max": 0,
    "duplicated_history_entries_max": 0,
    "unplanned_replica_restarts_max": 0,
    "replica_app_memory_peak_mb_max": 250,
    "system_mem_available_min_mb": 300,
    "swap_pages_per_s_mean_max": 50,
    "replica_app_cpu_mean_pct_max": 50,          # of one core
    "live_classroom_p95_s_max": 0.5,
    "recovery_after_restart_s_max": 15,
    "all_students_signed_in_within_s": 90,
    "database_integrity": "ok",
}


def pct(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


class Run:
    def __init__(self, a):
        self.a, self.t0 = a, None
        self.stop = threading.Event()
        self.abort_reason = None
        self.lock = threading.Lock()
        self.planned = []          # (start, end) windows of planned interruptions
        self.acks = []             # (t, user, course, lesson, version, kind, payload-summary)
        self.events = []
        self.samples = []
        self.live = []
        self.devices = []

    def now(self):
        return time.time() - self.t0

    def event(self, msg):
        with self.lock:
            self.events.append((round(self.now(), 1), msg))
        print(f"[{self.now():7.1f}] {msg}", flush=True)


def unit_show(unit, props):
    out = subprocess.run(["systemctl", "--user", "show", unit] + [f"-p{p}" for p in props], capture_output=True, text=True).stdout
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)


def monitor(run, units, live_check):
    prev_cpu, prev_t, prev_sw = None, None, None
    low_mem = swap_hi = live_bad = 0
    while not run.stop.is_set():
        t = time.time()
        mem = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if l.split(":")[0] in ("MemAvailable", "SwapFree", "SwapTotal")}
        vm = {l.split()[0]: int(l.split()[1]) for l in open("/proc/vmstat") if l.startswith(("pswpin", "pswpout"))}
        psi = {}
        for l in open("/proc/pressure/memory"):
            kind, rest = l.split(" ", 1)
            psi[kind] = float(rest.split("avg10=")[1].split()[0])
        u = unit_show(units["app"], ["MemoryCurrent", "CPUUsageNSec", "NRestarts", "ActiveState", "MainPID"])
        cpu = int(u.get("CPUUsageNSec", "0") or 0) if u.get("CPUUsageNSec", "").isdigit() else None
        app_cpu = None
        if prev_cpu is not None and cpu is not None and cpu >= prev_cpu:
            app_cpu = round(100 * (cpu - prev_cpu) / 1e9 / (t - prev_t), 1)
        sw = vm["pswpin"] + vm["pswpout"]
        sw_rate = round((sw - prev_sw) / (t - prev_t), 1) if prev_sw is not None else None
        prev_cpu, prev_t, prev_sw = cpu, t, sw
        memcur = u.get("MemoryCurrent", "")
        s = {"t": round(run.now(), 1), "mem_available_mb": mem["MemAvailable"] // 1024,
             "swap_used_mb": (mem["SwapTotal"] - mem["SwapFree"]) // 1024, "swap_pages_per_s": sw_rate,
             "psi_some10": psi.get("some"), "psi_full10": psi.get("full"),
             "app_mem_mb": int(memcur) // 1048576 if memcur.isdigit() else None, "app_cpu_pct": app_cpu,
             "app_restarts": u.get("NRestarts"), "app_state": u.get("ActiveState"), "app_pid": u.get("MainPID")}
        with run.lock:
            run.samples.append(s)
        low_mem = low_mem + 1 if s["mem_available_mb"] < 200 else 0
        swap_hi = swap_hi + 1 if (sw_rate or 0) > 1500 else 0
        if low_mem >= 3:
            run.abort_reason = f"MemAvailable {s['mem_available_mb']} MB"
        if (psi.get("full") or 0) > 25:
            run.abort_reason = f"memory PSI full avg10 {psi.get('full')}"
        if swap_hi >= 3:
            run.abort_reason = f"swapping {sw_rate} pages/s"
        # live classroom through the real edge (protection check, every 15 s)
        if int(run.now()) % 15 < 5:
            st, dt = live_check()
            with run.lock:
                run.live.append((round(run.now(), 1), st, round(dt, 3)))
            live_bad = live_bad + 1 if (st != 200 or dt > 3) else 0
            if live_bad >= 3:
                run.abort_reason = f"live classroom check {st} in {dt:.1f} s"
        if run.abort_reason:
            run.event("ABORT: " + run.abort_reason)
            run.stop.set()
            return
        run.stop.wait(5)


def live_checker():
    import http.client, ssl
    ctx = ssl.create_default_context()

    def check():
        t = time.time()
        try:
            c = http.client.HTTPSConnection("127.0.0.1", 443, timeout=10, context=ctx)
            c.sock = ctx.wrap_socket(__import__("socket").create_connection(("127.0.0.1", 443), timeout=10), server_hostname="learn.tungjung.nz")
            c.request("GET", "/api/session", headers={"Host": "learn.tungjung.nz", "User-Agent": "glon-loadtest-protect/1"})
            r = c.getresponse(); r.read(); c.close()
            return r.status, time.time() - t
        except Exception:  # noqa: BLE001
            return -1, time.time() - t
    return check


class Student(threading.Thread):
    def __init__(self, run, glc, user, pw, ip, course, zh, second, rng):
        super().__init__(daemon=True)
        self.run_, self.glc, self.user, self.pw, self.ip = run, glc, user, pw, ip
        self.course, self.zh, self.second, self.rng = course, zh, second, rng
        self.offline_until = 0
        self.dev = glc.Device(user, timeout=20, extra_headers={"X-Forwarded-For": ip})
        self.pending = {}            # (course, lesson) -> (state, kind)
        self.versions = {}           # (course, lesson) -> server version
        self.lesson_n = 1
        self.items = {}              # srs base items accumulated per course
        self.answers = 0
        self.signed_in_at = None
        self.relogins = 0
        self.conflicts = 0
        self.device_tag = "d2" if second else "d1"

    def login(self, pw=None):
        st, d, dt = self.dev.login(self.user, pw or self.pw)
        return st, d

    def put(self, course, lesson, state, kind):
        """One save with the client's 409 handling. Returns HTTP status."""
        key = (course, lesson)
        for _ in range(4):
            st, d, dt = self.dev.put(course, lesson, state, self.versions.get(key, 0), started=1,
                                     completed=1 if kind == "lesson" and state.get("lesson") else 0, slide=self.answers % 20)
            if st == 200:
                v = (d or {}).get("version")
                self.versions[key] = v
                with self.run_.lock:
                    self.run_.acks.append((round(self.run_.now(), 2), self.user, course, lesson, v, kind, self.device_tag,
                                           json.dumps(state, sort_keys=True, separators=(",", ":"))))
                return st
            if st == 409:
                self.conflicts += 1
                s2, rows, _, _ = self.dev.sync(course)
                for r in rows:
                    if r.get("lesson") == lesson:
                        self.versions[key] = r.get("version", 0)
                continue
            return st
        return 409

    def flush(self, final=False):
        backoff = 1.0
        deadline = time.time() + 30
        while self.pending and (not self.run_.stop.is_set() or (final and time.time() < deadline)):
            if time.time() < self.offline_until:
                return
            (course, lesson), (state, kind) = next(iter(self.pending.items()))
            st = self.put(course, lesson, state, kind)
            if st == 200:
                self.pending.pop((course, lesson), None)
                backoff = 1.0
                continue
            if st == 401:
                time.sleep(self.rng.uniform(10, 30))          # the student signs in again
                if self.login()[0] == 200:
                    self.relogins += 1
                continue
            time.sleep(backoff)
            backoff = min(30.0, backoff * 2)

    def answer(self, course):
        self.answers += 1
        now_ms = int(time.time() * 1000)
        lesson = f"lt-{course[:3]}-{self.lesson_n:02d}"
        card = f"{course}:{lesson}-c{self.answers % 12}"   # SRS keys carry the course prefix
        st_lesson = self.glc.lesson_state(lesson, 4, 1, best=f"{self.answers % 12}/12", now=now_ms)
        self.pending[(course, lesson)] = (st_lesson, "lesson")
        hid = f"__srs_h_lt{self.lesson_n}_{self.device_tag}_0"
        prev = self.pending.get((course, hid), (None, None))[0]
        hist = (prev or {"items": {}, "history": []})
        hist = {"items": {}, "history": hist["history"][-30:] + [{"id": f"{self.user}-{self.device_tag}-{self.answers}", "ts": now_ms,
                                                                    "itemKey": card, "modality": "reading", "rating": 3, "interval": 1, "due": now_ms + 86400000}]}
        self.pending[(course, hid)] = (hist, "history")
        if self.answers % 4 == 0:
            self.items.setdefault(course, {})[card] = {"reading": {"interval": 2, "ease100": 250, "reps": self.answers, "due": now_ms + 172800000, "lapses": 0}}
            self.pending[(course, "__srs_lt")] = ({"items": dict(self.items[course]), "history": []}, "base")

    def run(self):
        r, rng = self.run_, self.rng
        time.sleep(rng.uniform(0, 30))                        # classroom sign-in burst
        t = time.time()
        while not r.stop.is_set():
            st, d = self.login()
            if st == 200:
                break
            time.sleep(2)
        if (d or {}).get("must_change_password") and not self.second:
            newpw = self.pw + "-Changed"
            st2, _, _ = self.dev.change_password(self.pw, newpw)
            if st2 == 200:
                self.pw = newpw
                self.dev.login(self.user, newpw)
        self.signed_in_at = r.now()
        self.dev.sync(self.course)
        course = self.course
        next_revalidate = time.time() + rng.uniform(200, 400)
        next_lesson = time.time() + rng.uniform(360, 600)
        next_switch = time.time() + rng.uniform(300, 700)
        while not r.stop.is_set():
            time.sleep(rng.uniform(4, 12))
            if time.time() < self.offline_until:
                self.answer(course)          # still working offline: changes queue up
                continue
            self.answer(course)
            time.sleep(0.6)                  # DEBOUNCE_MS
            self.flush()
            if time.time() > next_revalidate:
                self.dev.session(); self.dev.sync(course)
                if rng.random() < 0.2:
                    self.dev.get_static("/student/curriculum.json")
                next_revalidate = time.time() + rng.uniform(200, 400)
            if time.time() > next_lesson:
                self.lesson_n += 1
                next_lesson = time.time() + rng.uniform(360, 600)
            if self.zh and time.time() > next_switch:
                course = self.glc.COURSE_ZH if course == self.glc.COURSE_EN else self.glc.COURSE_EN
                self.dev.sync(course)
                next_switch = time.time() + rng.uniform(300, 700)
        self.offline_until = 0
        self.flush(final=True)             # the client flushes what is pending


def teacher_loop(run, glc, class_ids):
    t = glc.Teacher(timeout=30)
    run.devices.append(t)
    n = 0
    while not run.stop.is_set():
        for cid in class_ids:
            t.t("GET", f"/api/teacher/progress?class_id={cid}")
        if n % 2 == 0:
            t.t("GET", "/api/teacher/students?status=active&per_page=100&page=1")
        n += 1
        run.stop.wait(30)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("replica")
    ap.add_argument("out")
    ap.add_argument("--minutes", type=float, default=65)
    ap.add_argument("--students", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20270101)
    ap.add_argument("--scale", type=float, default=1.0, help="compress the interruption schedule (smoke runs)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    json.dump(THRESHOLDS, open(os.path.join(a.out, "thresholds.json"), "w"), indent=1)
    env = dict(l.strip().split("=", 1) for l in open(os.path.join(a.replica, "replica.env")) if "=" in l)
    os.environ["GLC_CONNECT"] = "127.0.0.1:" + env["P_EDGE"]
    os.environ["GLC_TEACHER_PASS_FILE"] = os.path.join(a.replica, "private", "teacher.pass")
    import glc
    rng = random.Random(a.seed)
    run = Run(a)
    tag = os.path.basename(os.path.abspath(a.replica)).replace("_", "-")
    tagh = subprocess.run(["bash", "-c", f"echo -n {os.path.abspath(a.replica)} | sha256sum | cut -c1-6"], capture_output=True, text=True).stdout.strip()
    units = {"app": f"glon-replica-{tag}-{tagh}-app"}

    # ---- roster: 3 classes, temporary passwords, Mandarin access for six ----
    t = glc.Teacher(timeout=60)
    run.t0 = time.time()
    run_id = os.urandom(2).hex()
    class_ids = []
    for i, course in enumerate([glc.COURSE_EN, glc.COURSE_EN, glc.COURSE_ZH]):
        st, d, _ = t.t("POST", "/api/teacher/classes?" + urllib.parse.urlencode({"name": f"Load {run_id} class {'ABC'[i]}", "course_id": course}), "")
        assert st in (200, 201), (st, d)
        cid = (d or {}).get("id") or (d or {}).get("class_id") or ((d or {}).get("class") or {}).get("id")
        assert cid, d
        class_ids.append(cid)
    roster = []
    for n in range(a.students):
        ci = n % 3
        user = f"lt{run_id}{n:02d}"
        pw = "Temp-" + os.urandom(5).hex()
        st, d = t.create_student(user, pw)
        assert st == 201, (st, d)
        h = t.hash_password(pw)[1]
        t.t("POST", f"/api/teacher/manage?username={user}&action=reset", urllib.parse.urlencode({"salt": h["salt"], "hash": h["hash"]}))
        st, d, _ = t.t("POST", "/api/teacher/enrolments?" + urllib.parse.urlencode({"action": "assign", "username": user, "class_id": class_ids[ci]}), "")
        assert st in (200, 201), (st, d)
        zh = n in (0, 1, 3, 4, 6, 7)       # six students in the two English classes
        if zh:
            st, d, _ = t.t("POST", "/api/teacher/supplementary?" + urllib.parse.urlencode({"action": "grant", "username": user, "course_id": glc.COURSE_ZH}), "")
            assert st in (200, 201), (st, d)
        roster.append((user, pw, ci, zh))
    run.event(f"roster ready: {len(roster)} students, classes {class_ids}")

    # ---- start ----
    run.t0 = time.time()
    check = live_checker()
    mon = threading.Thread(target=monitor, args=(run, units, check), daemon=True)
    mon.start()
    ips = ["198.18.70.10", "198.18.71.10", "198.18.72.10"]
    students = []
    for n, (user, pw, ci, zh) in enumerate(roster):
        course = glc.COURSE_ZH if ci == 2 else glc.COURSE_EN
        s = Student(run, glc, user, pw, ips[ci], course, zh, False, random.Random(a.seed + n))
        students.append(s)
    seconds = [s for s in students[:6]]
    second_devs = []
    for s in seconds:
        d2 = Student(run, glc, s.user, s.pw, ("198.18.80.%d" % (10 + len(second_devs))), s.course, False, True, random.Random(a.seed + 100 + len(second_devs)))
        second_devs.append(d2)
    for s in students:
        s.start()
    tl = threading.Thread(target=teacher_loop, args=(run, glc, class_ids), daemon=True)
    tl.start()
    time.sleep(45)
    for i, d2 in enumerate(second_devs):          # second devices sign in after the first change
        d2.pw = seconds[i].pw
        d2.start()
    run.event("all students started; second devices signing in")

    end = run.t0 + a.minutes * 60
    plan = [(x * 60 * a.scale, k) for x, k in ((12, "offline"), (24, "offline"), (36, "offline"), (48, "restart"))]
    while time.time() < end and not run.stop.is_set():
        el = run.now()
        while plan and el >= plan[0][0]:
            _, kind = plan.pop(0)
            if kind == "offline":
                group = rng.sample(students, 5)
                dur = rng.uniform(30, 90)
                for s in group:
                    s.offline_until = time.time() + dur
                    s.dev.close()
                with run.lock:
                    run.planned.append((el, el + dur + 35))
                run.event(f"network interruption: {[s.user for s in group]} offline {dur:.0f} s")
            else:
                t1 = time.time()
                subprocess.run(["systemctl", "--user", "restart", units["app"]], check=False)
                rec = None
                for _ in range(120):
                    st, _, dt = glc.Device("probe").session()
                    if st == 200:
                        rec = time.time() - t1
                        break
                    time.sleep(0.25)
                with run.lock:
                    run.planned.append((el, el + (rec or 60) + 35))
                run.recovery_s = rec
                run.event(f"planned app restart: serving again after {rec if rec is None else round(rec, 2)} s")
        time.sleep(1)
    run.stop.set()
    run.event("stopping: final flush")
    for s in students + second_devs:
        s.join(timeout=120)
    duration = run.now()
    time.sleep(6)

    raw = {"t0": run.t0, "run_id": run_id, "duration": duration, "minutes": a.minutes, "abort": run.abort_reason,
           "acks": run.acks, "planned": run.planned, "events": run.events, "samples": run.samples, "live": run.live,
           "recovery_s": getattr(run, "recovery_s", None), "classes": class_ids,
           "students": [{"user": s.user, "signed_in_at": s.signed_in_at, "conflicts": s.conflicts, "relogins": s.relogins, "log": s.dev.log} for s in students],
           "second": [{"user": s.user, "signed_in_at": s.signed_in_at, "conflicts": s.conflicts, "relogins": s.relogins, "log": s.dev.log} for s in second_devs],
           "teacher_logs": [d.log for d in run.devices]}
    json.dump(raw, open(os.path.join(a.out, "raw.json"), "w"))
    analyse(raw, a.replica, a.out)


def analyse(raw, replica, out):
    """Verify the final database and compute the results. Rerun with --reanalyse OUT_DIR."""
    class R:
        pass
    run = R()
    run.t0, run.acks, run.planned, run.events, run.samples, run.live = raw["t0"], raw["acks"], raw["planned"], raw["events"], raw["samples"], raw["live"]
    run.abort_reason, run.recovery_s = raw["abort"], raw["recovery_s"]
    run_id, duration, class_ids = raw["run_id"], raw["duration"], raw["classes"]

    class A:
        pass
    a = A(); a.replica, a.out, a.minutes = replica, out, raw["minutes"]

    class D:
        def __init__(self, d):
            self.user, self.signed_in_at, self.conflicts, self.relogins = d["user"], d["signed_in_at"], d["conflicts"], d["relogins"]
            self.dev = R(); self.dev.log = d["log"]
    students = [D(x) for x in raw["students"]]
    second_devs = [D(x) for x in raw["second"]]
    run.devices = []
    for lg in raw["teacher_logs"]:
        t = R(); t.log = lg; run.devices.append(t)
    # ---- verification against the final database ----
    db = os.path.join(a.replica, "io", "accounts.db")
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    rows = {}
    for u, course, lesson, ver, sj in c.execute(
            "SELECT s.username,l.course_id,l.lesson_id,l.version,l.state_json FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.username LIKE ?", (f"lt{run_id}%",)):
        rows[(u, course, lesson)] = (ver, json.loads(sj) if sj else None)
    lost, dup = [], 0
    last_lesson = {}
    hist_ids = {}
    base_keys = {}
    for (tt, u, course, lesson, ver, kind, dev_tag, payload) in run.acks:
        k = (u, course, lesson)
        p = json.loads(payload)
        if kind == "lesson":
            if k not in last_lesson or ver > last_lesson[k][0]:
                last_lesson[k] = (ver, p)
        elif kind == "history":
            hist_ids.setdefault(k, set()).update(h["id"] for h in p["history"])
        else:
            base_keys.setdefault(k, set()).update(p["items"].keys())
    for k, (ver, p) in last_lesson.items():
        have = rows.get(k)
        if not have or have[0] < ver or (have[0] == ver and have[1] != p):
            lost.append(("lesson", k, ver, have[0] if have else None))
    for k, ids in hist_ids.items():
        have = rows.get(k)
        got = [h.get("id") for h in ((have or (0, {}))[1] or {}).get("history", [])]
        missing = ids - set(got)
        if missing:
            lost.append(("history", k, len(missing)))
        dup += len(got) - len(set(got))
    for k, keys in base_keys.items():
        have = rows.get(k)
        missing = keys - set((((have or (0, {}))[1]) or {}).get("items", {}).keys())
        if missing:
            lost.append(("base", k, len(missing)))

    # ---- latency and failures ----
    kinds = {"/api/login": "login", "/api/lesson PUT": "save", "/api/sync": "sync", "/api/session": "session", "static": "static"}
    lat, fails, total, unplanned = {}, {}, 0, 0
    devs = [s.dev for s in students + second_devs]

    def planned(tt):
        rel = tt - run.t0
        return any(a_ <= rel <= b_ for a_, b_ in run.planned)
    for d in devs + [x for x in run.devices]:
        for (tt, m, kind, st, dt) in d.log:
            k = kinds.get(kind, "teacher_progress" if "progress" in kind else ("teacher" if kind.startswith("teacher") else kind))
            total += 1
            if st in (200, 201, 204):
                lat.setdefault(k, []).append(dt)
            elif st in (409, 401, 429) or (st == 400 and k == "login"):
                fails.setdefault(f"{k} {st} (handled)", 0)
                fails[f"{k} {st} (handled)"] += 1
            else:
                key = f"{k} {st}" + (" (planned window)" if planned(tt) else "")
                fails[key] = fails.get(key, 0) + 1
                if not planned(tt):
                    unplanned += 1
    S = run.samples
    restarts = [int(x["app_restarts"]) for x in S if (x.get("app_restarts") or "").isdigit()]
    app_cpu = [x["app_cpu_pct"] for x in S if x["app_cpu_pct"] is not None]
    swap = [x["swap_pages_per_s"] for x in S if x["swap_pages_per_s"] is not None]
    live_ok = [d for (_, st, d) in run.live if st == 200]
    signed = [s.signed_in_at for s in students if s.signed_in_at is not None]
    res = {
        "run_id": run_id, "duration_min": round(duration / 60, 1), "aborted": run.abort_reason,
        "students": len(students), "second_devices": len(second_devs), "classes": class_ids,
        "requests": total, "throughput_rps": round(total / duration, 2),
        "acknowledged_saves": len(run.acks), "saves_per_s": round(len(run.acks) / duration, 2),
        "latency": {k: {"n": len(v), "p50": round(pct(v, 50), 3), "p95": round(pct(v, 95), 3), "p99": round(pct(v, 99), 3), "max": round(max(v), 3)} for k, v in sorted(lat.items())},
        "failures": fails, "unplanned_failures": unplanned, "unplanned_failure_rate": round(unplanned / max(1, total), 5),
        "conflicts_409_resolved": sum(s.conflicts for s in students + second_devs),
        "relogins_after_expiry": sum(s.relogins for s in students + second_devs),
        "all_signed_in_by_s": round(max(signed), 1) if len(signed) == len(students) else None,
        "lost_acknowledged_saves": len(lost), "lost_detail": lost[:20], "duplicated_history_entries": dup,
        "database_integrity": integrity,
        "replica_app_memory_peak_mb": max((x["app_mem_mb"] or 0) for x in S) if S else None,
        "replica_app_cpu_mean_pct": round(statistics.mean(app_cpu), 1) if app_cpu else None,
        "replica_app_cpu_p95_pct": round(pct(app_cpu, 95), 1) if app_cpu else None,
        "system_mem_available_min_mb": min(x["mem_available_mb"] for x in S) if S else None,
        "swap_pages_per_s_mean": round(statistics.mean(swap), 1) if swap else None,
        "swap_pages_per_s_max": max(swap) if swap else None,
        "psi_full10_max": max((x["psi_full10"] or 0) for x in S) if S else None,
        "replica_restarts_total": (max(restarts) - min(restarts)) if restarts else None,
        "planned_restarts": 1, "recovery_after_restart_s": round(getattr(run, "recovery_s", 0) or -1, 2),
        "live_classroom": {"checks": len(run.live), "ok": len(live_ok), "p95_s": round(pct(live_ok, 95), 3) if live_ok else None,
                           "max_s": max(live_ok) if live_ok else None},
        "events": run.events,
    }
    T = THRESHOLDS
    checks = []
    for k, lim in T["latency_p95_s"].items():
        v = res["latency"].get(k, {}).get("p95")
        checks.append((f"p95 {k} <= {lim} s", v is not None and v <= lim, v))
    v = res["latency"].get("save", {}).get("p99")
    checks.append((f"p99 save <= {T['latency_p99_s']['save']} s", v is not None and v <= T["latency_p99_s"]["save"], v))
    checks += [
        ("unplanned failure rate <= 0.1%", res["unplanned_failure_rate"] <= T["unplanned_failure_rate_max"], res["unplanned_failure_rate"]),
        ("no lost acknowledged saves", res["lost_acknowledged_saves"] <= 0, res["lost_acknowledged_saves"]),
        ("no duplicated history entries", dup <= 0, dup),
        ("no unplanned replica restarts", (res["replica_restarts_total"] or 0) <= 0, res["replica_restarts_total"]),
        (f"replica app memory peak <= {T['replica_app_memory_peak_mb_max']} MB", (res["replica_app_memory_peak_mb"] or 0) <= T["replica_app_memory_peak_mb_max"], res["replica_app_memory_peak_mb"]),
        (f"system MemAvailable >= {T['system_mem_available_min_mb']} MB", (res["system_mem_available_min_mb"] or 0) >= T["system_mem_available_min_mb"], res["system_mem_available_min_mb"]),
        (f"active swapping mean <= {T['swap_pages_per_s_mean_max']} pages/s", (res["swap_pages_per_s_mean"] or 0) <= T["swap_pages_per_s_mean_max"], res["swap_pages_per_s_mean"]),
        (f"replica app CPU mean <= {T['replica_app_cpu_mean_pct_max']}%", (res["replica_app_cpu_mean_pct"] or 0) <= T["replica_app_cpu_mean_pct_max"], res["replica_app_cpu_mean_pct"]),
        (f"live classroom p95 <= {T['live_classroom_p95_s_max']} s", (res["live_classroom"]["p95_s"] or 9) <= T["live_classroom_p95_s_max"], res["live_classroom"]["p95_s"]),
        (f"recovery after restart <= {T['recovery_after_restart_s_max']} s", 0 < res["recovery_after_restart_s"] <= T["recovery_after_restart_s_max"], res["recovery_after_restart_s"]),
        (f"all students signed in within {T['all_students_signed_in_within_s']} s", res["all_signed_in_by_s"] is not None and res["all_signed_in_by_s"] <= T["all_students_signed_in_within_s"], res["all_signed_in_by_s"]),
        ("database integrity ok", integrity == "ok", integrity),
        ("ran the full duration without abort", not run.abort_reason and duration >= a.minutes * 60 - 5, res["duration_min"]),
    ]
    res["checks"] = [{"check": n, "pass": bool(p), "value": v} for n, p, v in checks]
    res["verdict"] = "PASS" if all(p for _, p, _ in checks) else "FAIL"
    json.dump(res, open(os.path.join(a.out, "result.json"), "w"), indent=1, default=str)
    json.dump(run.samples, open(os.path.join(a.out, "samples.json"), "w"))
    json.dump(run.live, open(os.path.join(a.out, "live.json"), "w"))
    for n, p, v in checks:
        print(("PASS " if p else "FAIL ") + n + f"  [{v}]")
    print("LOADTEST", res["verdict"])


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--reanalyse":      # --reanalyse REPLICA_DIR OUT_DIR
        analyse(json.load(open(os.path.join(sys.argv[3], "raw.json"))), sys.argv[2], sys.argv[3])
    else:
        main()
