#!/usr/bin/env python3
"""Build a small, realistic-looking FICTIONAL class for the teacher-guide screenshots (Claude).

usage: tui_guide_seed.py STACK_DIR
The stack must run the corrected candidate on the fresh setup database (tui_accept.py UPBASE with
TUI_CANDIDATE set). Everything goes through the candidate's own teacher API (p12lib). All names are
invented; the passwords are throwaway values for this disposable stack only.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pilot12"))
import p12lib as L  # noqa: E402

s = L.Stack(sys.argv[1])
EN, ZH = "cantonese-foundations", "yue-for-mandarin-01"
PW = "guide-demo-pass-1"


def ok(r, what):
    assert r[0] in (200, 201), (what, r)
    return r[1]


# rename the setup DB's synthetic accounts to fictional names
for old, new, name in (("synthreal1", "amy.chan", "Amy Chan"), ("synthreal2", "ben.wong", "Ben Wong"), ("synthreal3", "chloe.li", "Chloe Li"),
                       ("synthreal4", "daniel.ng", "Daniel Ng"), ("synthreal5", "emma.lau", "Emma Lau"),
                       ("synthold1", "jordan.price", "Jordan Price"), ("synthold2", "lena.fox", "Lena Fox"), ("synthold3", "max.hill", "Max Hill")):
    ok(s.teacher("POST", "/api/teacher/manage?" + L.urllib.parse.urlencode({"username": old, "action": "edit", "new_username": new, "display_name": name})), old)

classes = {c["name"]: c["id"] for c in s.classes()["classes"]}
ok(s.teacher("POST", "/api/teacher/classes/manage?" + L.urllib.parse.urlencode({"class_id": classes["English (default)"], "action": "rename", "name": "Monday evening"})), "rename")
ok(s.create_class("Thursday morning", EN), "class")
ok(s.create_class("Mandarin speakers", ZH), "class")
classes = {c["name"]: c["id"] for c in s.classes()["classes"]}

people = ["Felix Ho", "Grace Tam", "Henry Cheung", "Isla Yip", "Jack Leung", "Kiri Walker", "Leo Fung", "Mia Kwok", "Noah Tse",
          "Olivia Mak", "Peter Lam", "Quinn Ma", "Ruby Siu", "Sam Chow", "Tama Ngata", "Una Choi", "Victor Hui", "Wendy Lo",
          "Xavier Pang", "Yuki Sato", "Zoe Kwan", "陳美玲", "李志明", "王小紅", "張偉", "Aroha Smith", "Hannah Ngai", "Ivy Tsang"]
plan = (["Monday evening"] * 10 + ["Thursday morning"] * 7 + ["Mandarin speakers"] * 8 + [None] * 3)
for i, (name, cls) in enumerate(zip(people, plan)):
    u = name.lower().replace(" ", ".") if name.isascii() else "student%02d" % (i + 1)
    ok(s.create_student(u, name, PW, classes[cls] if cls else None), u)
for u in ("amy.chan", "ben.wong"):
    ok(s.enrol(u, "assign", classes["Thursday morning"]), u)
for u in ("felix.ho", "grace.tam", "amy.chan"):
    ok(s.supp("grant", u, ZH), "grant " + u)
for u in ("student22", "student23"):
    ok(s.supp("grant", u, EN), "grant " + u)

# some lesson progress, signed in as the students themselves
lessons = ["fsi-01-day-01", "fsi-01-day-02", "fsi-01-day-03", "fsi-01-day-04"]
for u, n, done in (("amy.chan", 4, 3), ("felix.ho", 3, 2), ("grace.tam", 2, 2), ("henry.cheung", 1, 0), ("isla.yip", 4, 4), ("jack.leung", 2, 1)):
    pw = "synthpass1" if u == "amy.chan" else PW
    st = s.student(u, pw)
    if st.login()[0] != 200:
        continue
    for k in range(n):
        st.save(EN, lessons[k], slide=5, completed=1 if k < done else 0)
    st.logout()
print("guide class ready:", len(people) + 8, "accounts")
