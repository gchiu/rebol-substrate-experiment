#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 class roster tool for Glon Languages (teacher API).

  glon_roster.py check    ROSTER.csv                 validate; show the plan; change nothing
  glon_roster.py apply    ROSTER.csv --out DIR       create classes and accounts, print slips
  glon_roster.py transfer USERNAME "CLASS NAME"      move a student to another class
  glon_roster.py reset    USERNAME --out DIR         new temporary password + slip
  glon_roster.py list                                classes and active students

ROSTER.csv columns (header row required):
  class        class name, 2-64 characters, e.g. "Year 9 Cantonese A"
  edition      english | mandarin   (course edition of the class)
  given_name, family_name
  username     optional; generated from the name when empty
  mandarin     optional: y = also give Mandarin supplementary access

apply never changes an existing account: a given username that exists, or
(for generated usernames) an active account with the same name in the same
class, is reported and skipped, so rerunning apply is safe. Two roster rows
with the same name and class need explicit usernames. Every new account gets a
temporary password that must be changed at first sign-in. Passwords appear
only in DIR/login-slips.html (owner-only file, for printing); the result CSV
has no passwords.

Connection (environment):
  GLC_CONNECT=learn.tungjung.nz:443 GLC_VERIFY=1      production
  GLC_TEACHER_PASS_FILE=FILE                          teacher password (never printed)
  For a replica: GLC_CONNECT=127.0.0.1:<edge port> and the replica's teacher.pass.
"""
import csv, html, os, re, secrets, sys, unicodedata, urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import glc  # noqa: E402

EDITIONS = {"english": glc.COURSE_EN, "mandarin": glc.COURSE_ZH}
WORDS = ("kiwi tui kauri fern harbour river maunga moana koru pohutukawa tide cloud lantern dumpling "
         "jade bamboo dragon lotus panda tea kite drum plum pearl comet maple orchid tiger rabbit").split()
SITE = "https://learn.tungjung.nz/student/"
USER_RE = re.compile(r"^[a-z][a-z0-9._-]{2,31}$")


def temp_password():
    return f"{secrets.choice(WORDS).capitalize()}-{secrets.randbelow(9000) + 1000}-{secrets.choice(WORDS).capitalize()}"


def ascii_slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def read_roster(path):
    rows, errors = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, r in enumerate(csv.DictReader(f), start=2):
            r = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
            ed = r.get("edition", "").lower()
            if not (2 <= len(r.get("class", "")) <= 64):
                errors.append(f"line {n}: class name must be 2-64 characters")
            if ed not in EDITIONS:
                errors.append(f"line {n}: edition must be english or mandarin")
            if not r.get("given_name"):
                errors.append(f"line {n}: given_name is required")
            rows.append({"line": n, "class": r.get("class", ""), "edition": ed, "given": r.get("given_name", ""),
                         "family": r.get("family_name", ""), "username": r.get("username", "").lower(),
                         "mandarin": r.get("mandarin", "").lower() in ("y", "yes", "1", "true")})
    by_class = {}
    for r in rows:
        if r["class"] in by_class and by_class[r["class"]] != r["edition"]:
            errors.append(f"line {r['line']}: class {r['class']!r} given two editions")
        by_class.setdefault(r["class"], r["edition"])
    return rows, by_class, errors


def existing_usernames(t):
    """Usernames of every account, and (name, class) -> username for active ones."""
    names, people, page = set(), {}, 1
    while True:
        st, d, _ = t.t("GET", f"/api/teacher/students?status=all&per_page=100&page={page}")
        if st != 200:
            raise SystemExit(f"cannot list students: HTTP {st}")
        for s in (d or {}).get("students", []):
            names.add(s.get("username", "").lower())
            if s.get("status") == "active":
                people.setdefault(((s.get("display_name") or "").strip().lower(), s.get("class_name") or ""), []).append(s["username"])
        if page >= (d or {}).get("pages", 1):
            return names, people
        page += 1


def classes(t):
    st, d, _ = t.t("GET", "/api/teacher/classes")
    if st != 200:
        raise SystemExit(f"cannot list classes: HTTP {st}")
    return {c["name"]: c for c in (d or {}).get("classes", [])}


def assign_usernames(rows, taken, people):
    errors = []
    used = set()
    seen = {}
    for r in rows:
        key = ((r["given"] + " " + r["family"]).strip().lower(), r["class"])
        if not r["username"] and key in seen:
            errors.append(f"line {r['line']}: same name and class as line {seen[key]}; give both a username")
        seen.setdefault(key, r["line"])
    for r in rows:
        if r["username"]:
            if not USER_RE.match(r["username"]):
                errors.append(f"line {r['line']}: username {r['username']!r} must be 3-32 of a-z 0-9 . _ - starting with a letter")
            if r["username"] in used:
                errors.append(f"line {r['line']}: username {r['username']!r} appears twice")
            used.add(r["username"])
            r["exists"] = r["username"] in taken
            continue
        key = ((r["given"] + " " + r["family"]).strip().lower(), r["class"])
        match = people.get(key, [])
        if len(match) == 1:          # rerun: this person already has an account in this class
            r["username"], r["exists"] = match[0], True
            used.add(match[0])
            continue
        base = (ascii_slug(r["given"])[:12] + ascii_slug(r["family"])[:1]) or "student"
        base = base if base[0].isalpha() else "s" + base
        cand, i = base, 2
        while cand in used or cand in taken or len(cand) < 3:
            cand, i = f"{base}{i}", i + 1
        r["username"], r["exists"] = cand, False
        used.add(cand)
    return errors


def slips_html(slips, title):
    cards = []
    for s in slips:
        cards.append(f"""<div class="slip"><h2>Glon Languages</h2>
<p class="who">{html.escape(s['display'])}<br><span>{html.escape(s['class'])}</span></p>
<table><tr><th>Website</th><td>{html.escape(SITE)}</td></tr>
<tr><th>Username</th><td class="mono">{html.escape(s['username'])}</td></tr>
<tr><th>Temporary password</th><td class="mono">{html.escape(s['password'])}</td></tr></table>
<p class="note">Sign in, then choose your own new password when asked. Keep this slip private.</p></div>""")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
@page {{ size: A4; margin: 10mm; }}
body {{ font: 11pt system-ui, sans-serif; margin: 0; }}
.grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }}
.slip {{ border: 1px dashed #555; padding: 4mm 5mm; break-inside: avoid; height: 60mm; box-sizing: border-box; }}
.slip h2 {{ font-size: 12pt; margin: 0 0 2mm; }}
.who {{ font-weight: 600; margin: 0 0 2mm; }} .who span {{ font-weight: 400; color: #444; }}
table {{ border-collapse: collapse; }} th {{ text-align: left; font-weight: 400; color: #444; padding: 0.6mm 3mm 0.6mm 0; }}
.mono {{ font: 13pt ui-monospace, monospace; letter-spacing: 0.04em; }}
.note {{ font-size: 9pt; color: #333; margin: 2mm 0 0; }}
.slip:nth-child(8n) {{ break-after: page; }}
</style></head><body><div class="grid">{''.join(cards)}</div></body></html>
"""


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)


def set_temp_password(t, username, pw):
    st, h, _ = t.hash_password(pw)
    if st != 200:
        return st
    st, d, _ = t.t("POST", "/api/teacher/manage?" + urllib.parse.urlencode({"username": username, "action": "reset"}),
                   urllib.parse.urlencode({"salt": h["salt"], "hash": h["hash"]}))
    return st


def cmd_check(path, apply_out=None):
    rows, by_class, errors = read_roster(path)
    t = glc.Teacher(timeout=60)
    taken, people = existing_usernames(t)
    errors += assign_usernames(rows, taken, people)
    have = classes(t)
    print(f"{len(rows)} students in {len(by_class)} classes")
    for name, ed in by_class.items():
        c = have.get(name)
        state = "exists" if c else "will be created"
        if c and c.get("course_id") != EDITIONS[ed]:
            errors.append(f"class {name!r} exists with course {c.get('course_id')}, roster says {ed}")
        n = sum(1 for r in rows if r["class"] == name)
        print(f"  {name!r} ({ed}): {n} students; class {state}")
    skip = [r["username"] for r in rows if r["exists"]]
    if skip:
        print(f"  existing usernames, left unchanged: {', '.join(skip)}")
    print(f"  Mandarin supplementary access: {sum(1 for r in rows if r['mandarin'])}")
    if errors:
        print("ERRORS:\n  " + "\n  ".join(errors))
        return 1, rows, by_class, have, t
    print("ROSTER_CHECK_OK")
    return 0, rows, by_class, have, t


def cmd_apply(path, out):
    rc, rows, by_class, have, t = cmd_check(path)
    if rc:
        return rc
    os.makedirs(out, mode=0o700, exist_ok=True)
    os.chmod(out, 0o700)
    for name, ed in by_class.items():
        if name not in have:
            st, d, _ = t.t("POST", "/api/teacher/classes?" + urllib.parse.urlencode({"name": name, "course_id": EDITIONS[ed]}), "")
            if st not in (200, 201):
                print(f"FAILED to create class {name!r}: HTTP {st} {d}")
                return 1
            print(f"created class {name!r}")
    have = classes(t)
    slips, result, failures = [], [], 0
    for r in rows:
        display = (r["given"] + " " + r["family"]).strip()
        if r["exists"]:
            result.append([r["username"], display, r["class"], "existing account left unchanged"])
            continue
        pw = temp_password()
        st, d = t.create_student(r["username"], pw, display)
        steps = [f"create {st}"]
        ok = st == 201
        if ok:
            st = set_temp_password(t, r["username"], pw)          # sets must_change_password
            steps.append(f"temporary {st}"); ok = st == 200
        if ok:
            cid = have[r["class"]]["id"]
            st, d, _ = t.t("POST", "/api/teacher/enrolments?" + urllib.parse.urlencode({"action": "assign", "username": r["username"], "class_id": cid}), "")
            steps.append(f"enrol {st}"); ok = st in (200, 201)
        if ok and r["mandarin"]:
            st, d, _ = t.t("POST", "/api/teacher/supplementary?" + urllib.parse.urlencode({"action": "grant", "username": r["username"], "course_id": glc.COURSE_ZH}), "")
            steps.append(f"mandarin {st}"); ok = st in (200, 201)
        if ok:
            slips.append({"display": display, "class": r["class"], "username": r["username"], "password": pw})
        else:
            failures += 1
        result.append([r["username"], display, r["class"], "created" if ok else "FAILED: " + ", ".join(steps)])
    stamp = __import__("time").strftime("%Y%m%dT%H%M%SZ", __import__("time").gmtime())
    if slips:
        write_private(os.path.join(out, f"login-slips-{stamp}.html"), slips_html(slips, "Glon Languages login slips"))
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["username", "name", "class", "result"])
    w.writerows(result)
    write_private(os.path.join(out, f"roster-result-{stamp}.csv"), buf.getvalue())   # names: owner-only
    print(f"created {len(slips)} accounts, {failures} failures" + (f"; slips: {out}/login-slips-{stamp}.html" if slips else "; no slips (nothing new)"))
    print("ROSTER_APPLY_OK" if not failures else "ROSTER_APPLY_INCOMPLETE")
    return 0 if not failures else 1


def cmd_transfer(username, class_name):
    t = glc.Teacher(timeout=60)
    c = classes(t).get(class_name)
    if not c:
        print(f"no class named {class_name!r}")
        return 1
    st, d, _ = t.t("POST", "/api/teacher/enrolments?" + urllib.parse.urlencode({"action": "assign", "username": username, "class_id": c["id"]}), "")
    print(f"transfer {username} -> {class_name!r}: HTTP {st}")
    return 0 if st in (200, 201) else 1


def cmd_reset(username, out):
    t = glc.Teacher(timeout=60)
    pw = temp_password()
    st = set_temp_password(t, username, pw)
    if st != 200:
        print(f"reset {username}: HTTP {st}")
        return 1
    os.makedirs(out, mode=0o700, exist_ok=True)
    st2, d, _ = t.t("GET", "/api/teacher/students?" + urllib.parse.urlencode({"q": username, "status": "all", "per_page": 20, "page": 1}))
    s = next((x for x in (d or {}).get("students", []) if x.get("username", "").lower() == username.lower()), {})
    stamp = __import__("time").strftime("%Y%m%dT%H%M%SZ", __import__("time").gmtime())
    p = os.path.join(out, f"reset-slip-{username}-{stamp}.html")
    write_private(p, slips_html([{"display": s.get("display_name", username), "class": s.get("class_name", ""), "username": username, "password": pw}], "Password reset"))
    print(f"reset {username}: temporary password set; slip {p}")
    return 0


def cmd_list():
    t = glc.Teacher(timeout=60)
    for name, c in sorted(classes(t).items()):
        print(f"class {c.get('id')}: {name!r} {c.get('course_id')} {c.get('status', '')}")
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    if cmd == "check" and len(argv) >= 3:
        return cmd_check(argv[2])[0]
    if cmd == "apply" and len(argv) >= 3 and out:
        return cmd_apply(argv[2], out)
    if cmd == "transfer" and len(argv) == 4:
        return cmd_transfer(argv[2], argv[3])
    if cmd == "reset" and len(argv) >= 3 and out:
        return cmd_reset(argv[2], out)
    if cmd == "list":
        return cmd_list()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
