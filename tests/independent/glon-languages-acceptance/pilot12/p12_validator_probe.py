#!/usr/bin/env python3
"""F1 probe (Claude): can a non-genuine tutorial package pass the production tutorial validator?
usage: p12_validator_probe.py CANDIDATE_DESIGN_DIR WORK_DIR
CANDIDATE_DESIGN_DIR is docs/design/class-enrolment-01 containing genuine packages. Copies are made in WORK_DIR."""
import ast, hashlib, json, pathlib, re, shutil, struct, subprocess, sys, zlib
SRC = pathlib.Path(sys.argv[1]); WORK = pathlib.Path(sys.argv[2]); WORK.mkdir(parents=True, exist_ok=True)
VAL = SRC / "deploy/validate_tutorial.py"; NEW = "20261216-srs9-pilot-12"
REPO = SRC.parents[2]
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else " " + detail[-300:]), flush=True)


def validate(web, *flags):
    p = subprocess.run([sys.executable, "-I", str(VAL), *flags, str(web), NEW], capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def fresh(name):
    d = WORK / name
    if d.exists():
        d.rename(WORK / (name + ".old-%d" % len(list(WORK.glob(name + ".old-*")))))
    shutil.copytree(SRC / "candidate/web", d, symlinks=True)
    return d


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rehash(sd):
    m = json.loads((sd / "tutorial/TESTED-BUILD.json").read_text(encoding="utf-8"))
    m["assets"] = {k: sha(sd / k) for k in m["assets"] if (sd / k).is_file()}
    for p in (sd / "tutorial").rglob("*"):
        k = str(p.relative_to(sd))
        if p.is_file() and p.name != "TESTED-BUILD.json":
            m["assets"][k] = sha(p)
    m["assets"]["tutorial.html"] = sha(sd / "tutorial.html")
    if "browser_evidence" in m:
        m["browser_evidence"]["log_sha256"] = sha(sd / m["browser_evidence"]["log_path"])
    (sd / "tutorial/TESTED-BUILD.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


rc, out = validate(SRC / "candidate/web")
check("genuine packages pass production validation", rc == 0, out)
rc, out = validate(SRC / "candidate/web", "--rehearsal-fixture")
check("genuine packages refused in rehearsal mode (not marked as fixtures)", rc != 0, out)

# DeepSeek's own rehearsal fixture, as written by tests/class-enrolment-01/rollback_rehearsal.py
src = (REPO / "tests/class-enrolment-01/rollback_rehearsal.py").read_text()
code = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ("sha256", "make_png", "write_tutorial_package")]
ns = {"hashlib": hashlib, "json": json, "pathlib": pathlib, "struct": struct, "zlib": zlib}
exec(compile(ast.Module(body=code, type_ignores=[]), "fixture", "exec"), ns)
web = fresh("fixture")
for d in ("student", "courses/mandarin/student"):
    (web / d / "tutorial").rename(web / d / "tutorial.genuine-aside")  # nothing deleted
ns["write_tutorial_package"](web / "student", "en", "en", NEW, "tut-20261217x", "Pilot-12 tutorial")
ns["write_tutorial_package"](web / "courses/mandarin/student", "zh", "zh", NEW, "tut-20261217x-zh", "Pilot-12 教程",
                             {"language": "zh-Hans", "narration": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "-5%", "lang": "zh"}})
rc, out = validate(web)
check("marked rehearsal fixture refused in production mode", rc != 0, out); print("   ->", out.splitlines()[-1][:160])
rc, out = validate(web, "--rehearsal-fixture")
check("marked rehearsal fixture accepted only with --rehearsal-fixture", rc == 0, out)

# Disguised fixture: markers removed, passing check strings and a fake browser_evidence log added.
for d in ("student", "courses/mandarin/student"):
    sd = web / d; mp = sd / "tutorial/TESTED-BUILD.json"
    m = json.loads(mp.read_text(encoding="utf-8")); m.pop("rehearsal_fixture", None)
    m["tutorial"] = "Pilot-12 tutorial"; m["captured_at"] = "2026-12-17T00:00:00Z"
    m["checks"] = {"tests/tutorial.js": "20/20 PASS", "tools/check_tutorial.py": "12/12 PASS", "frame_review": "PASS"}
    (sd / "tutorial/browser-evidence.txt").write_text("PASS x\n20/20 passed\n", encoding="utf-8")
    m["browser_evidence"] = {"result": "PASS", "browser": "x", "build": NEW, "url": "https://x/" + d + "/tutorial.html",
                             "captured_at": "2026-12-17T00:00:00Z", "checks_passed": 20, "checks_total": 20,
                             "log_path": "tutorial/browser-evidence.txt", "log_sha256": ""}
    mp.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    for p in (sd / "tutorial/img").glob("*-test.png"):
        p.rename(p.with_name(p.name.replace("-test", "-shot")))
    h = (sd / "tutorial.html").read_text(encoding="utf-8").replace("-test.png", "-shot.png")
    (sd / "tutorial.html").write_text(h, encoding="utf-8")
    rehash(sd)
rc, out = validate(web)
check("disguised fixture (markers removed, fake evidence, 1x1 PNGs, fake MP4) refused", rc != 0, out); print("   ->", out.splitlines()[-1][:160])

# Genuine package with one screenshot swapped for another real screenshot (hash no longer matches)
web = fresh("swap"); sd = web / "student/tutorial/img"
a, b = sorted(sd.glob("d0*.png"))[:2]; shutil.copyfile(b, a)
rc, out = validate(web)
check("genuine package with a swapped screenshot refused (asset hash)", rc != 0 and "hash" in out, out); print("   ->", out.splitlines()[-1][:160])

# Genuine package with a failing check recorded in browser evidence log
web = fresh("faillog"); lp = web / "courses/mandarin/student/tutorial/browser-evidence.txt"
lp.write_text(lp.read_text(encoding="utf-8") + "FAIL student header links to the tutorial\n", encoding="utf-8"); rehash(web / "courses/mandarin/student")
rc, out = validate(web)
check("browser evidence log containing a FAIL line refused", rc != 0, out); print("   ->", out.splitlines()[-1][:160])

# Genuine package whose video is cut to 30 s
web = fresh("shortvid"); v = web / "student/tutorial/video/walkthrough.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-t", "30", "-c", "copy", str(WORK / "short.mp4")], check=True)
shutil.copyfile(WORK / "short.mp4", v); rehash(web / "student")
rc, out = validate(web)
check("30-second English video refused", rc != 0, out); print("   ->", out.splitlines()[-1][:160])
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("P12_VALIDATOR " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)
