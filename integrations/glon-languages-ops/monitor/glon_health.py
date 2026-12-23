#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 lightweight health check for the Glon Languages VPS.

Run every 10 minutes by glon-health.timer (systemd user unit), or by hand:
  glon_health.py [--config FILE] [--print]

Checks (thresholds in DEFAULT; override with --config JSON):
  services      required units active; restart counters not increasing
  listeners     loopback ports of services that are not systemd units yet
                (previews running in a login session) are listening
  https         public URLs answer with the expected status; certificate
                days to expiry
  disk          free space on / and /tmp
  memory        MemAvailable; active swapping (pages swapped in+out per second
                since the previous run), not merely swap allocated; PSI
  backups       age of the last successful backup; a failure newer than it;
                age of the last verified off-server pull
  tmpfiles      days until the 30-day /var/tmp cleanup could remove a live
                classroom file (until the storage migration is done)
Writes ~/glon-ops/state/health.json and appends alerts to alerts.log. Exit 1
when any alert is raised, so the unit shows as failed. Optional push: set
alert_url (an HTTPS endpoint accepting a POSTed text body, e.g. ntfy).
Read-only towards every service; prints no secrets.
"""
import argparse, json, os, shutil, socket, ssl, subprocess, sys, time, urllib.request

HOME = os.path.expanduser("~")
DEFAULT = {
    "state_dir": f"{HOME}/glon-ops/state",
    "system_units": ["glon-languages-caddy.service"],
    "user_units": ["glon-accounts-staging.service", "glon-accounts-caddy.service", "glon-seyip-recorder.service"],
    "listeners": {"9481": "vocabulary/Seyip preview Caddy", "9482": "pronunciation-review API",
                  "9483": "Mandarin preview", "9455": "classroom app", "9456": "accounts Caddy"},
    "https": [
        {"url": "https://learn.tungjung.nz/api/session", "expect": [200], "cert_days_min": 14},
        {"url": "https://learn.tungjung.nz/student/", "expect": [200]},
        {"url": "https://preview.canto.tungjung.nz/experimental/vocabulary-01/taishanese-01/student/", "expect": [401], "cert_days_min": 14},
        {"url": "https://preview.canto.tungjung.nz/experimental/mandarin-01/student/", "expect": [200, 401]},
    ],
    "disk": {"/": {"min_free_gb": 3.0, "min_free_pct": 8}, "/tmp": {"min_free_pct": 25}},
    "memory": {"min_available_mb": 250, "max_swap_pages_per_s": 200, "max_psi_full_avg60": 10.0},
    "backup": {"status": f"{HOME}/glon-backups/state/status.json", "max_age_h": 26,
               "pulls": f"{HOME}/glon-backups/state/pulls.jsonl", "max_pull_age_h": 50, "pull_enabled": False},
    "tmpfiles": {"paths": ["/var/tmp/glon-card-accounts-stage/app9457.glon", "/var/tmp/glon-card-accounts-stage/Caddyfile",
                           "/var/tmp/glon-srs9-runtime/glon-o2", "/var/tmp/glon-srs9-runtime/web.glon",
                           "/var/tmp/glon-srs9-runtime/glon-lib", "/var/tmp/glon-card-accounts-stage/web/student/index.html"],
                 "age_days": 30, "warn_days": 10},
    "alert_url": None,
}


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def unit_props(unit, user):
    out = sh(["systemctl"] + (["--user"] if user else []) + ["show", unit, "-p", "ActiveState", "-p", "NRestarts", "-p", "MainPID"])
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)


def https_check(url, timeout=15):
    t = time.time()
    status, days = None, None
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "glon-health/1"})
        ctx = ssl.create_default_context()
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                status = r.status
        except urllib.error.HTTPError as e:
            status = e.code
        host = urllib.parse.urlparse(url).hostname
        with socket.create_connection((host, 443), timeout=timeout) as s:
            with ctx.wrap_socket(s, server_hostname=host) as ss:
                exp = ssl.cert_time_to_seconds(ss.getpeercert()["notAfter"])
                days = round((exp - time.time()) / 86400, 1)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:120], "seconds": round(time.time() - t, 2)}
    return {"status": status, "cert_days": days, "seconds": round(time.time() - t, 2)}


def vmstat():
    v = {}
    for l in open("/proc/vmstat"):
        k, n = l.split()
        if k in ("pswpin", "pswpout"):
            v[k] = int(n)
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(json.dumps(DEFAULT))
    if a.config:
        cfg.update(json.load(open(a.config)))
    os.makedirs(cfg["state_dir"], exist_ok=True)
    state_path = os.path.join(cfg["state_dir"], "health.json")
    prev = {}
    if os.path.exists(state_path):
        try:
            prev = json.load(open(state_path))
        except Exception:  # noqa: BLE001
            prev = {}
    now = int(time.time())
    alerts, r = [], {"checked_at": now}

    # services
    units = {}
    for u in cfg["system_units"]:
        units[u] = unit_props(u, False)
    for u in cfg["user_units"]:
        units[u] = unit_props(u, True)
    for u, p in units.items():
        if p.get("ActiveState") != "active":
            alerts.append(f"service {u} is {p.get('ActiveState')}")
        before = (prev.get("units") or {}).get(u, {}).get("NRestarts")
        if before is not None and p.get("NRestarts", "0").isdigit() and int(p["NRestarts"]) > int(before):
            alerts.append(f"service {u} restarted ({before} -> {p['NRestarts']})")
    r["units"] = units

    # listeners for session-run previews
    listening = sh(["ss", "-ltnH"])
    r["listeners"] = {}
    for port, what in cfg["listeners"].items():
        up = f":{port} " in listening
        r["listeners"][port] = up
        if not up:
            alerts.append(f"nothing listening on {port} ({what})")

    # https
    r["https"] = {}
    for c in cfg["https"]:
        h = https_check(c["url"])
        r["https"][c["url"]] = h
        if "error" in h:
            alerts.append(f"{c['url']}: {h['error']}")
            continue
        if h["status"] not in c["expect"]:
            alerts.append(f"{c['url']}: HTTP {h['status']} (expected {c['expect']})")
        if c.get("cert_days_min") and h["cert_days"] is not None and h["cert_days"] < c["cert_days_min"]:
            alerts.append(f"{c['url']}: certificate expires in {h['cert_days']} days")

    # disk
    r["disk"] = {}
    for mount, lim in cfg["disk"].items():
        du = shutil.disk_usage(mount)
        free_gb, pct = du.free / 1024 ** 3, 100 * du.free / du.total
        r["disk"][mount] = {"free_gb": round(free_gb, 2), "free_pct": round(pct, 1)}
        if free_gb < lim.get("min_free_gb", 0) or pct < lim.get("min_free_pct", 0):
            alerts.append(f"disk {mount}: {free_gb:.1f} GB free ({pct:.0f}%)")

    # memory: available, active swapping (rate since previous run), PSI
    mem = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if l.split(":")[0] in ("MemAvailable", "SwapTotal", "SwapFree")}
    vm = vmstat()
    rate = None
    pv, pt = prev.get("vmstat"), prev.get("checked_at")
    if pv and pt and now > pt:
        rate = round(((vm["pswpin"] - pv["pswpin"]) + (vm["pswpout"] - pv["pswpout"])) / (now - pt), 1)
    psi = None
    try:
        for l in open("/proc/pressure/memory"):
            if l.startswith("full"):
                psi = float(l.split("avg60=")[1].split()[0])
    except OSError:
        pass
    r["memory"] = {"available_mb": mem["MemAvailable"] // 1024, "swap_used_mb": (mem["SwapTotal"] - mem["SwapFree"]) // 1024,
                   "swap_pages_per_s": rate, "psi_full_avg60": psi}
    r["vmstat"] = vm
    m = cfg["memory"]
    if mem["MemAvailable"] // 1024 < m["min_available_mb"]:
        alerts.append(f"memory: only {mem['MemAvailable'] // 1024} MB available")
    if rate is not None and rate > m["max_swap_pages_per_s"]:
        alerts.append(f"memory: active swapping {rate} pages/s")
    if psi is not None and psi > m["max_psi_full_avg60"]:
        alerts.append(f"memory pressure: PSI full avg60 {psi}")

    # backups
    b = cfg["backup"]
    st = None
    try:
        st = json.load(open(b["status"]))
    except Exception:  # noqa: BLE001
        alerts.append("backup: no status file (backups not running?)")
    if st:
        age = (now - (st.get("last_success_at") or 0)) / 3600
        r["backup"] = {"last_success": st.get("last_success"), "age_h": round(age, 1), "last_error": st.get("last_error")}
        if age > b["max_age_h"]:
            alerts.append(f"backup: last success {age:.0f} h ago")
        if st.get("last_error_at") and st.get("last_error_at") > (st.get("last_success_at") or 0):
            alerts.append(f"backup failed: {st.get('last_error')}")
    if b.get("pull_enabled"):
        last = None
        if os.path.exists(b["pulls"]):
            lines = open(b["pulls"]).read().splitlines()
            last = json.loads(lines[-1]) if lines else None
        pull_age = (now - last["at"]) / 3600 if last else None
        r["offsite"] = {"last_pull": last, "age_h": round(pull_age, 1) if pull_age is not None else None}
        if pull_age is None or pull_age > b["max_pull_age_h"]:
            alerts.append("off-server copy overdue: no verified pull in %s h" % ("ever" if pull_age is None else f"{pull_age:.0f}"))

    # tmpfiles exposure of live files under /var/tmp
    t = cfg["tmpfiles"]
    soonest = None
    for p in t["paths"]:
        if not os.path.exists(p):
            alerts.append(f"live file missing: {p}")
            continue
        s = os.stat(p)
        left = (max(s.st_atime, s.st_mtime, s.st_ctime) + t["age_days"] * 86400 - now) / 86400
        soonest = left if soonest is None else min(soonest, left)
    if soonest is not None:
        r["tmpfiles_days_left"] = round(soonest, 1)
        if soonest < t["warn_days"]:
            alerts.append(f"/var/tmp cleanup could remove a live classroom file in {soonest:.1f} days")

    r["alerts"] = alerts
    r["ok"] = not alerts
    tmp = state_path + ".tmp"
    json.dump(r, open(tmp, "w"), indent=1)
    os.replace(tmp, state_path)
    if alerts:
        with open(os.path.join(cfg["state_dir"], "alerts.log"), "a") as f:
            for x in alerts:
                f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now))} {x}\n")
        if cfg.get("alert_url"):
            try:
                urllib.request.urlopen(urllib.request.Request(cfg["alert_url"], data="\n".join(alerts).encode(), method="POST"), timeout=10)
            except Exception:  # noqa: BLE001
                pass
    if a.print:
        print(json.dumps(r, indent=1))
    else:
        print("HEALTH_OK" if not alerts else "HEALTH_ALERTS: " + "; ".join(alerts))
    return 0 if not alerts else 1


if __name__ == "__main__":
    sys.exit(main())
