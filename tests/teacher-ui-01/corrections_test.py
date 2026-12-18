#!/usr/bin/env python3
"""Targeted regression checks for the accepted teacher-ui-01 corrections.

Covers embedded-NUL rejection, overflow-safe pagination, bound literal search
(%, _, !, apostrophes) and SQL injection, pagination/student selection,
legacy compatibility, and the existing management/password/enrolment/progress
preservation suite. It does not run the 100/500/1000 latency benchmark.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/teacher-ui-01"))
import api_test as at  # noqa: E402
import seed_synthetic  # noqa: E402

passes = 0
fails = []


def check(label, cond, detail=""):
    global passes
    if cond:
        passes += 1
        print("PASS:", label)
    else:
        fails.append(label + ((" " + str(detail)) if detail else ""))
        print("FAIL:", label, detail)


def create_display_student(port, username, display, class_id, h):
    st, created = at.tpost(port, "/api/teacher/students",
                           {"username": username, "display_name": display, "class_id": str(class_id)},
                           {"salt": h["salt"], "hash": h["hash"]})
    check("create special student " + username, st == 201, (st, created))
    return created


def main():
    td = pathlib.Path(tempfile.mkdtemp(prefix="tui-corr-", dir="/var/tmp"))
    io = pathlib.Path("/var/tmp/glon-teacher-ui-01-bench/100/io")
    io.mkdir(parents=True, exist_ok=True)
    port = None
    srv = None
    try:
        seeded = seed_synthetic.create_db(io / "accounts.db", 100)
        (io.parent / "seed-meta.json").write_text(json.dumps(seeded, indent=2))
        port = at.api.free_port()
        srv = at.start_new_app(td, io, port)

        # Existing legacy/additive compatibility and full management/preservation.
        print("\n== existing N=100 compatibility and management suite ==")
        at.test_backcompat_and_additive(port, io, 100)
        at.test_management(port, io)

        con = at.db(io)
        class_id = con.execute("SELECT id FROM classes WHERE status='active' ORDER BY id LIMIT 1").fetchone()[0]
        con.close()

        print("\n== corrections: NUL rejection ==")
        for path in ("/api/teacher/students", "/api/teacher/progress"):
            for qv in ("\x00", "a\x00b", "abc\x00", "\x00abc"):
                st, d = at.tget(port, path, {"status": "active", "per_page": 25, "page": 1, "q": qv})
                check("NUL in q rejected 400: %s %r" % (path, qv),
                      st == 400 and isinstance(d, dict) and "error" in d, (st, d))
            # NUL in another search-adjacent parameter must also fail validation.
            st, d = at.tget(port, path, {"q": "ok\x00", "class_id": "1"})
            check("NUL q with class filter rejected 400: " + path, st == 400, (st, d))

        print("\n== corrections: integer overflow and invalid pagination ==")
        bad_pages = ["0", "-1", "abc", "1.5", "+1", " 1", "18446744073709551616",
                     "999999999999999999999999999999", "1000000000000000"]
        bad_per_pages = ["0", "-1", "abc", "1.5", "+1", "501", "18446744073709551616",
                         "999999999999999999999999999999", "1000000000000000"]
        for path in ("/api/teacher/students", "/api/teacher/progress"):
            for v in bad_pages:
                st, _ = at.tget(port, path, {"page": v, "per_page": 25})
                check("invalid page rejected 400: %s page=%r" % (path, v), st == 400, st)
            for v in bad_per_pages:
                st, _ = at.tget(port, path, {"page": 1, "per_page": v})
                check("invalid per_page rejected 400: %s per_page=%r" % (path, v), st == 400, st)
            st, d = at.tget(port, path, {"page": "999999999999999", "per_page": "1"})
            check("15-digit page is overflow-safe and accepted: " + path,
                  st == 200, (st, d if isinstance(d, dict) and "error" in d else None))
        # Invalid class_id message preserved from baseline.
        st, d = at.tget(port, "/api/teacher/students", {"class_id": "0"})
        check("legacy invalid class_id message preserved",
              st == 400 and isinstance(d, dict) and d.get("error") == "valid class_id required", (st, d))

        print("\n== corrections: literal special-character search and SQL injection ==")
        st_h, h = at.api.teacher_hash(port, "SpecialPass-123")
        check("special search fixture hash", st_h == 200 and isinstance(h, dict) and "salt" in h and "hash" in h, (st_h, h))
        display_a = "100% _under_ !bang O'Brien 漢字"
        display_b = "100X XunderX Xbang OXBrien 漢字"
        user_a, user_b = "specpct", "specplain"
        create_display_student(port, user_a, display_a, class_id, h)
        create_display_student(port, user_b, display_b, class_id, h)

        cases = [
            ("%", user_a),
            ("_", user_a),
            ("!", user_a),
            ("O'Brien", user_a),
            ("'", user_a),
            ("!bang", user_a),
            ("100% _under_", user_a),
            ("100% _UNDER_", user_a),
            ("!!", None),
            ("100X XunderX", user_b),
        ]
        for qv, expected_user in cases:
            st, d = at.tget(port, "/api/teacher/students", {"status": "active", "per_page": 100, "page": 1, "q": qv})
            got = [x["username"] for x in d.get("students", [])] if isinstance(d, dict) else []
            check("literal search %r matches expected student only" % qv,
                  st == 200 and len(got) == (1 if expected_user else 0)
                  and (expected_user is None or got == [expected_user])
                  and d.get("matched") == (1 if expected_user else 0), (st, got, d.get("matched") if isinstance(d, dict) else d))
            st2, p = at.tget(port, "/api/teacher/progress", {"per_page": 100, "page": 1, "q": qv})
            gotp = [x["username"] for x in p.get("students", [])] if isinstance(p, dict) else []
            check("progress literal search %r matches expected student only" % qv,
                  st2 == 200 and gotp == ([expected_user] if expected_user else [])
                  and p.get("matched") == (1 if expected_user else 0), (st2, gotp, p.get("matched") if isinstance(p, dict) else p))

        injections = [
            "' OR 1=1 --",
            "%' OR '1'='1",
            "x'; DROP TABLE students; --",
            "%') OR 1=1 --",
            "specpct' --",
        ]
        for qv in injections:
            st, d = at.tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "q": qv})
            check("SQL injection search safe and empty: %r" % qv,
                  st == 200 and isinstance(d, dict) and d.get("matched") == 0 and d.get("students") == [], (st, d))
        con = at.db(io)
        count = con.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        con.close()
        check("students table intact after injection attempts", count >= 100, count)
        # Course filter still bound/literal and rejects injection.
        st, d = at.tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "course_id": "cantonese-foundations"})
        exp = at.db(io).execute("SELECT COUNT(*) FROM students s JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' JOIN classes c ON c.id=e.class_id WHERE s.status='active' AND c.course_id='cantonese-foundations'").fetchone()[0]
        check("bound course filter returns expected count", st == 200 and d.get("matched") == exp, (st, d.get("matched") if isinstance(d, dict) else d, exp))

        print("\n== corrections: pagination and correct student selection ==")
        st1, p1 = at.tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 1, "sort": "username", "order": "asc"})
        st2, p2 = at.tget(port, "/api/teacher/students", {"status": "active", "per_page": 25, "page": 2, "sort": "username", "order": "asc"})
        ids1 = [x["id"] for x in p1.get("students", [])]
        ids2 = [x["id"] for x in p2.get("students", [])]
        con = at.db(io)
        expected_ids = [r[0] for r in con.execute("SELECT s.id FROM students s LEFT JOIN class_enrolments e ON e.student_id=s.id AND e.status='active' LEFT JOIN classes c ON c.id=e.class_id WHERE s.status='active' ORDER BY s.username COLLATE NOCASE ASC,s.id ASC LIMIT 25 OFFSET 25").fetchall()]
        con.close()
        check("page 1/page 2 disjoint and page 2 rows match SQL order",
              st1 == 200 and st2 == 200 and not (set(ids1) & set(ids2)) and ids2 == expected_ids,
              (ids2[:4], expected_ids[:4]))
        if ids2:
            target = p2["students"][0]
            st, d = at.tget(port, "/api/teacher/students", {"status": "all", "per_page": 10, "page": 1, "q": target["username"]})
            found = [x for x in d.get("students", []) if x["username"] == target["username"]]
            check("page-2 selected username resolves to same student",
                  st == 200 and len(found) == 1 and found[0]["id"] == target["id"], (target, found))
            # Editing the selected page-2 student changes only that student and keeps progress/enrolment rows.
            con = at.db(io)
            before_other = con.execute("SELECT display_name FROM students WHERE id<>? AND id<>?", (target["id"], 1001)).fetchone()
            before_prog = con.execute("SELECT COUNT(*) FROM student_lessons WHERE student_id=?", (target["id"],)).fetchone()[0]
            before_enr = con.execute("SELECT COUNT(*) FROM class_enrolments WHERE student_id=?", (target["id"],)).fetchone()[0]
            con.close()
            new_display = (target["display_name"] or target["username"]) + " Edited"
            st, r = at.tpost(port, "/api/teacher/manage", {"username": target["username"], "action": "edit",
                                                            "new_username": target["username"], "display_name": new_display}, {})
            con = at.db(io)
            now_display = con.execute("SELECT display_name FROM students WHERE id=?", (target["id"],)).fetchone()[0]
            other_now = con.execute("SELECT display_name FROM students WHERE id<>? AND id<>?", (target["id"], 1001)).fetchone()
            after_prog = con.execute("SELECT COUNT(*) FROM student_lessons WHERE student_id=?", (target["id"],)).fetchone()[0]
            after_enr = con.execute("SELECT COUNT(*) FROM class_enrolments WHERE student_id=?", (target["id"],)).fetchone()[0]
            con.close()
            check("selected student edit targets only that student and preserves progress/enrolment",
                  st == 200 and now_display == new_display and before_other == other_now
                  and before_prog == after_prog and before_enr == after_enr, (st, r, now_display, before_other, other_now))

        print("\n== corrections: legacy compatibility after binding changes ==")
        st, d = at.tget(port, "/api/teacher/students")
        check("legacy parameterless student list still 200 with legacy fields",
              st == 200 and all(k in d for k in ("filter", "total", "active", "students", "q", "matched", "pages"))
              and d["filter"] == "active" and all(x["status"] == "active" for x in d["students"]), (st, {k: d.get(k) for k in ("filter", "total", "active", "matched")} if isinstance(d, dict) else d))
        st, p = at.tget(port, "/api/teacher/progress")
        check("legacy parameterless progress still 200", st == 200 and "students" in p and len(p["students"]) > 0, st)

        total_fail = fails + at.FAILS
        total_pass = passes + at.PASSES
        if total_fail:
            print("\nTEACHER_UI_CORRECTIONS_FAILED (%d failed)" % len(total_fail))
            for f in total_fail:
                print(" -", f)
            print("temp dir", td)
            return 1
        print("\nPASSED %d checks" % total_pass)
        print("TEACHER_UI_CORRECTIONS_OK")
        return 0
    finally:
        if srv is not None:
            srv.stop()
        if not fails and not at.FAILS:
            shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
