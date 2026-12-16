#!/usr/bin/env python3
"""Write tutorial/TESTED-BUILD.json for a tutorial package from real evidence.
usage: make_tested_build.py STUDENT_DIR KIND APP_HASHES CHECK_LOG JS_LOG CAPTURE_JSON [NARRATION_JSON]
KIND is en or zh. Hashes every file in the package (keys relative to STUDENT_DIR), records the
classroom build and application hashes the screenshots were taken from, and the checker results
as their logs report them (a failing check is written as FAIL, never as PASS)."""
import hashlib, json, os, re, sys, time
sd, kind, apph, chk, js, cap = sys.argv[1:7]; nar = sys.argv[7] if len(sys.argv) > 7 else None
BUILD = "20261216-srs9-pilot-12"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


assets = {"tutorial.html": sha(os.path.join(sd, "tutorial.html"))}
for dp, dn, fn in os.walk(os.path.join(sd, "tutorial")):
    for n in sorted(fn):
        if n == "TESTED-BUILD.json":
            continue
        p = os.path.join(dp, n); assets[os.path.relpath(p, sd)] = sha(p)
apps = {}
for line in open(apph):
    h, f = line.split(None, 1); f = f.strip()
    if f.startswith("web/") or f == "app9457.glon":
        apps.setdefault(f, h)


def result(log):
    t = open(log, encoding="utf-8").read()
    p, f = len(re.findall(r"^PASS", t, re.M)), re.findall(r"^FAIL (.*)", t, re.M)
    return ("%d/%d PASS" % (p, p + len(f))) if not f else ("%d/%d FAIL: %s" % (p, p + len(f), "; ".join(x[:80] for x in f)))


c = json.load(open(cap))
meta = {
    "tutorial": "GL-LANGUAGES-PILOT-12 student tutorial: class, supplementary course, passwords" if kind == "en"
                else "GL-LANGUAGES-PILOT-12 普通话版学生教程：班级、补充课程、密码",
    "asset_version": "tut-20261217a" if kind == "en" else "tut-20261217a-zh",
    "classroom_player": {"build": BUILD, "candidate_commit": "7185b9fb6694a690419b631b15c874cb12975daa",
                         "edition_path": "/student/" if kind == "en" else "/courses/mandarin/",
                         "application_sha256": apps},
    "captured_at": c.get("captured_at"),
    "captured_on": "independent Pilot-12 acceptance stack (synthetic database, demonstration accounts only)",
    "checks": {"tests/tutorial.js": result(js) + " (line-for-line Python port; Node is not installed" +
                                    ("" if kind == "en" else "; run on /courses/mandarin/student/ with the Simplified-Chinese section list and video bounds 60-240 s") + ")",
               "tools/check_tutorial.py": result(chk) + ("" if kind == "en" else " (CHK_PATH=/courses/mandarin/student/)"),
               "frame_review": "every screenshot and video frames at caption starts reviewed by eye"},
    "assets": assets,
}
if kind == "zh":
    meta["language"] = "zh-Hans"
    n = json.load(open(nar, encoding="utf-8"))
    meta["narration"] = {"voice": n["voice"], "rate": n["rate"], "lang": n["lang"], "format": n["format"],
                         "clips": len(n["clips"]), "pipeline": "integrations/glon-languages-card-lessons/tools/make_mandarin_narration.py synthesize()"}
else:
    meta["unchanged_from_previous"] = {"tutorial/img/p01-preview-profiles.png": "curriculum preview (preview build 20261210-player-ux-01), labelled as such; not a classroom capture"}
json.dump(meta, open(os.path.join(sd, "tutorial", "TESTED-BUILD.json"), "w"), ensure_ascii=False, indent=2)
print(kind, len(assets), "assets;", meta["checks"]["tests/tutorial.js"][:40], "|", meta["checks"]["tools/check_tutorial.py"][:40])
