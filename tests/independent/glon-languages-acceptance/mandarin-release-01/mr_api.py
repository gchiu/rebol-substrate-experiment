#!/usr/bin/env python3
"""MANDARIN-RELEASE-01 synthetic students and server-side progress checks (Claude, independent).

usage: mr_api.py STACK_DIR pre     create mrA (English class + Mandarin grant) and mrB (English class only), save
                                   one English and one beginner Mandarin lesson for mrA through the API, and
                                   snapshot every student's server rows (STACK_DIR/mr/api-pre.json)
       mr_api.py STACK_DIR post    compare with the snapshot (STACK_DIR/mr/api-post.json)
Student passwords are random and go only to STACK_DIR/mr/students.priv (mode 600, synthetic).
"""
import json
import pathlib
import secrets
import sqlite3
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pilot12"))
import p12lib as L  # noqa: E402

D = pathlib.Path(sys.argv[1]); PH = sys.argv[2]; M = D / "mr"; M.mkdir(exist_ok=True)
DB = D / "stage/private-card-accounts/accounts.db"
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else "  " + str(detail)[:300]), flush=True)


def rows():
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    out = {}
    for sid, u, cid, lid, st, co, sl, ver, sj, up in c.execute(
            "SELECT l.student_id, s.username, l.course_id, l.lesson_id, l.started, l.completed, l.last_slide, l.version, length(l.state_json), l.updated_at "
            "FROM student_lessons l JOIN students s ON s.id=l.student_id ORDER BY 1,3,4"):
        out.setdefault(u, {})["%s|%s" % (cid, lid)] = [st, co, sl, ver, sj, up]
    return out


s = L.Stack(D)
if PH == "pre":
    cls = s.classes()
    en = next(c for c in cls["classes"] if c["status"] == "active" and c["course_id"] == L.EN)
    creds = {}
    for u, grant in (("mrA", True), ("mrB", False)):
        pw = secrets.token_urlsafe(14)
        st, j = s.create_student(u, "MR %s" % u[-1], pw, en["id"])
        check("create %s in %s" % (u, en["name"]), st in (200, 201), (st, j))
        if grant:
            st, j = s.supp("grant", username=u, course=L.ZH)
            check("grant %s Mandarin supplementary access" % u, st in (200, 201), (st, j))
        creds[u] = pw
    p = M / "students.priv"; p.write_text(json.dumps(creds)); p.chmod(0o600)
    a = s.student("mrA", creds["mrA"]); check("mrA signs in", a.login()[0] == 200)
    check("mrA saves English lesson api-en-1", a.save(L.EN, "api-en-1", slide=5, completed=1)[0] in (200, 201))
    check("mrA saves beginner Mandarin mandarin-01-day-01 through the API", a.save(L.ZH, "mandarin-01-day-01", slide=7, completed=1)[0] in (200, 201))
    b = s.student("mrB", creds["mrB"]); check("mrB signs in", b.login()[0] == 200)
    st, _ = b.sync(L.ZH); check("mrB (no grant) cannot sync Mandarin (403)", st == 403, st)
    st, _ = b.save(L.ZH, "mandarin-01-day-01"); check("mrB (no grant) cannot save Mandarin (403)", st == 403, st)
    snap = rows(); json.dump(snap, open(M / "api-pre.json", "w"), indent=1)
    print("INFO server rows: %s" % {u: len(v) for u, v in snap.items()})
else:
    creds = json.loads((M / "students.priv").read_text())
    pre = json.load(open(M / "api-pre.json")); post = rows(); json.dump(post, open(M / "api-post.json", "w"), indent=1)
    others = sorted(u for u in pre if u not in ("mrA", "mrB"))
    check("existing synthetic students' rows unchanged (%d students)" % len(others), all(pre[u] == post.get(u) for u in others),
          [u for u in others if pre[u] != post.get(u)])
    A0, A1 = pre.get("mrA", {}), post.get("mrA", {})
    en0 = {k: v for k, v in A0.items() if k.startswith(L.EN + "|")}; en1 = {k: v for k, v in A1.items() if k.startswith(L.EN + "|")}
    same = {k: v[:3] for k, v in en0.items()} == {k: v[:3] for k, v in en1.items()}
    check("mrA English rows keep their progress (started, completed, slide) across the upgrade (%d rows)" % len(en0), same, (en0, en1))
    if en0 != en1:
        print("INFO English row re-saved by the English app (version/state only): %s -> %s" % (en0, en1))
    zh0 = {k: v for k, v in A0.items() if k.startswith(L.ZH + "|")}; zh1 = {k: v for k, v in A1.items() if k.startswith(L.ZH + "|")}
    lost = [k for k in zh0 if k not in zh1 or zh1[k][1] < zh0[k][1] or zh1[k][3] < zh0[k][3]]
    check("mrA earlier Mandarin rows kept, none regressed (%d before)" % len(zh0), not lost, lost)
    new = sorted(k.split("|")[1] for k in zh1 if k not in zh0)
    print("INFO mrA Mandarin rows added after the upgrade: %s" % new)
    check("mrA has intermediate-lesson rows stored under %s" % L.ZH, any("intermediate" in k for k in new), new)
    check("no Mandarin lesson row was stored under the English course id", not any("mandarin" in k for k in en1), list(en1))
    a = s.student("mrA", creds["mrA"]); a.login()
    st, j = a.sync(L.EN); ids_en = set(L.lessons_of(j)) if st == 200 else None
    st2, j2 = a.sync(L.ZH); ids_zh = set(L.lessons_of(j2)) if st2 == 200 else None
    zh_lessons = {i for i in (ids_zh or ()) if not i.startswith("__srs_")}; en_lessons = {i for i in (ids_en or ()) if not i.startswith("__srs_")}
    check("course separation: English sync has no Mandarin lesson, Mandarin sync has no English lesson (EN %s; ZH %d lessons + %d review rows)" % (
          sorted(en_lessons), len(zh_lessons), len((ids_zh or set()) - zh_lessons)),
          ids_en is not None and ids_zh is not None and not any(i.startswith("mandarin") for i in en_lessons)
          and all(i.startswith("mandarin") for i in zh_lessons) and not (en_lessons & zh_lessons), (sorted(en_lessons), sorted(zh_lessons)[:5]))
    b = s.student("mrB", creds["mrB"]); b.login()
    st, _ = b.sync(L.ZH); check("after the upgrade mrB (no grant) still cannot sync Mandarin (403)", st == 403, st)
    st, _ = b.save(L.ZH, "mandarin-intermediate-25-day-01"); check("after the upgrade mrB cannot save an intermediate lesson (403)", st == 403, st)
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("MR_API_%s " % PH.upper() + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
