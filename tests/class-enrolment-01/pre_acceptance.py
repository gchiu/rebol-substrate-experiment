#!/usr/bin/env python3
"""Pilot-12 final-acceptance preparation checks (dependency removal, TLS,
retained fixtures, mutable isolation references, shared assets, tutorial
password regression, and deploy/rollback safeguards).

Never touches live services or the live database. Reads the isolated preview
and retained fixture manifest only.
"""
import hashlib
import json
import os
import pathlib
import re
import socket
import sqlite3
import ssl
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PREVIEW = pathlib.Path(os.environ.get("CLASS_ISOLATION_PREVIEW_ROOT", "/var/tmp/glon-class-enrolment-01-preview"))
FIXTURE_DIR = pathlib.Path(os.environ.get("PILOT12_FIXTURE_DIR", "/var/tmp/glon-pilot12-fixtures"))
REFERENCE_WEB = pathlib.Path(os.environ.get(
    "CLASS_ISOLATION_REFERENCE_WEB",
    "/var/tmp/glon-card-accounts-stage/web.pre-pilot11-20261215T212126Z"))
CANDIDATE = ROOT / "docs/design/class-enrolment-01/candidate"
FAILS = []
PASSES = 0
OLD_REFS = ["candidate-pilot-10", "glon-account-management-01-preview"]


def expect(label, cond, detail=""):
    global PASSES
    if cond:
        PASSES += 1
        print("PASS:", label)
    else:
        FAILS.append(label + ((" " + str(detail)) if detail else ""))
        print("FAIL:", label, detail)


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def main():
    # ---- retained synthetic database fixtures ----------------------------
    manifest_path = FIXTURE_DIR / "manifest.json"
    expect("retained fixture manifest exists: " + str(manifest_path), manifest_path.is_file())
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {"files": {}}
    for name, expected_tables in [
        ("synthetic-pilot10-accounts.db", {"students", "sessions", "student_lessons", "login_rate"}),
        ("synthetic-pilot11-accounts.db", {"students", "sessions", "student_lessons", "student_password_state", "password_events"}),
        ("synthetic-pilot12-preview-accounts.db", {"students", "sessions", "student_lessons", "class_enrolments", "classes",
                                                    "course_editions", "supplementary_course_access", "student_password_state"}),
    ]:
        p = FIXTURE_DIR / name
        meta = manifest.get("files", {}).get(name, {})
        ok = p.is_file() and (p.stat().st_mode & 0o777) == 0o600
        if ok:
            ok = sha256(p) == meta.get("sha256")
            db = sqlite3.connect("file:%s?mode=ro" % p, uri=True)
            try:
                integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
                counts = dict(db.execute("SELECT status,COUNT(*) FROM students GROUP BY status").fetchall())
                tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            finally:
                db.close()
            ok = ok and integrity == "ok" and counts == {"active": 5, "quarantined": 234} and expected_tables.issubset(tables)
        expect("retained synthetic fixture valid mode/sha/integrity/counts/schema: " + name, ok, meta)

    # ---- active code/tests no longer depend on obsolete environments -----
    scan_roots = [
        ROOT / "tests/class-enrolment-01",
        ROOT / "tests/account-management-01",
        ROOT / "tests/account-management-01a",
        ROOT / "scripts",
        ROOT / "apps/glon-languages-accounts",
        ROOT / "integrations/glon-languages",
        ROOT / "integrations/glon-languages-card-lessons/tools",
        ROOT / "docs/design/class-enrolment-01/candidate",
        ROOT / "docs/design/class-enrolment-01/deploy",
    ]
    hits = []
    skip_names = {"__pycache__", ".git"}
    for base in scan_roots:
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in skip_names]
            for fn in filenames:
                p = pathlib.Path(dirpath) / fn
                if p.resolve() == pathlib.Path(__file__).resolve():
                    continue
                if p.suffix in {".png", ".jpg", ".mp3", ".wav"}:
                    continue
                try:
                    text = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for needle in OLD_REFS:
                    if needle in text:
                        hits.append("%s: %s" % (p.relative_to(ROOT), needle))
    expect("active Pilot-12 tests/scripts/candidate have no obsolete environment references", not hits, hits[:10])

    browser_ok = True
    for f in ["tests/account-management-01/browser.js", "tests/account-management-01a/browser.js"]:
        text = (ROOT / f).read_text(encoding="utf-8")
        if "127.0.0.1:9499" not in text or "glon-class-enrolment-01-preview/private-teacher.txt" not in text:
            browser_ok = False
    expect("account-management browser test defaults use isolated Pilot-12 preview", browser_ok)
    iso_src = (ROOT / "tests/class-enrolment-01/isolation_check.py").read_text(encoding="utf-8")
    expect("isolation check references retained web tree + retained DB fixture",
           "web.pre-pilot11-20261215T212126Z" in iso_src and "glon-pilot12-fixtures" in iso_src and
           "if preview.is_dir() and prev.is_dir()" not in iso_src and
           "missing required reference environments fail explicitly" in iso_src)
    rr_src = (ROOT / "tests/account-management-01a/rollback_rehearsal.py").read_text(encoding="utf-8")
    expect("Pilot-11 rollback rehearsal uses retained synthetic fixture with explicit missing failure",
           "glon-pilot12-fixtures" in rr_src and "synthetic-pilot10-accounts.db" in rr_src and
           "retained synthetic Pilot-10 fixture missing" in rr_src)
    expect("retained isolation reference web tree exists", REFERENCE_WEB.is_dir(), REFERENCE_WEB)

    # ---- independent preview TLS certificate/key --------------------------
    caddy = PREVIEW / "Caddyfile"
    cert = PREVIEW / "candidate.crt"
    key = PREVIEW / "candidate.key"
    caddy_text = caddy.read_text(encoding="utf-8") if caddy.is_file() else ""
    expect("preview Caddyfile uses its own independent certificate/key",
           caddy.is_file() and ("tls %s %s" % (cert, key)) in caddy_text and
           "candidate-pilot-10" not in caddy_text)
    expect("preview certificate/key exist as independent files",
           cert.is_file() and key.is_file() and
           (key.stat().st_mode & 0o777) == 0o600 and
           cert.stat().st_nlink == 1 and key.stat().st_nlink == 1)
    cert_ok = False
    cert_subject = ""
    if cert.is_file():
        p = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-checkend", "0",
                            "-subject", "-ext", "subjectAltName"], text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cert_subject = p.stdout
        cert_ok = p.returncode == 0 and "CN=127.0.0.1" in p.stdout and "IP Address:127.0.0.1" in p.stdout
    expect("preview certificate is current loopback CN/SAN certificate", cert_ok, cert_subject[:150])
    served_cert = b""
    try:
        ctx = ssl._create_unverified_context()
        with socket.create_connection(("127.0.0.1", 9499), timeout=5) as raw:
            with ctx.wrap_socket(raw, server_hostname="127.0.0.1") as tsock:
                served_cert = tsock.getpeercert(binary_form=True)
        local_cert = ssl.PEM_cert_to_DER_cert(cert.read_text(encoding="ascii"))
        expect("preview 9499 serves the new independent certificate",
               hashlib.sha256(served_cert).hexdigest() == hashlib.sha256(local_cert).hexdigest())
    except Exception as e:
        expect("preview 9499 serves the new independent certificate", False, e)

    # ---- tutorial deployment requirements (genuine versioned packages) ----
    tut_test = (ROOT / "tests/tutorial.js").read_text(encoding="utf-8")
    for term in ["Your password", "Changing your password", "If you forget your password",
                 "Change temporary password", "Password change required before studying",
                 "Devices that are offline", "Your class", "Supplementary course"]:
        expect("tutorial regression requirements include: " + term, term in tut_test)
    validator_path = ROOT / "docs/design/class-enrolment-01/deploy/validate_tutorial.py"
    validator_text = validator_path.read_text(encoding="utf-8") if validator_path.is_file() else ""
    expect("genuine tutorial package validator exists with build/hash/media/browser/Mandarin checks",
           validator_path.is_file() and
           all(x in validator_text for x in [
               "TESTED-BUILD.json", "walkthrough.mp4", "walkthrough.vtt", "classroom_player",
               "zh-Hans", "zh-CN-XiaoxiaoNeural", "assets", "parse_png", "parse_mp4",
               "parse_vtt", "browser_evidence", "rehearsal_fixture", "--rehearsal-fixture",
               "PNG is too small/synthetic", "MP4 mdat payload is too small", "VTT cues"]))
    cand_web = CANDIDATE / "web"
    expect("candidate carries both genuine Claude tutorial packages and Mandarin header link",
           (cand_web / "student/tutorial.html").is_file() and
           (cand_web / "student/tutorial/TESTED-BUILD.json").is_file() and
           (cand_web / "courses/mandarin/student/tutorial.html").is_file() and
           (cand_web / "courses/mandarin/student/tutorial/TESTED-BUILD.json").is_file() and
           'class="tab tutorial-access" href="tutorial.html"' in
           (cand_web / "courses/mandarin/student/index.html").read_text(encoding="utf-8") and
           ">教程</a>" in (cand_web / "courses/mandarin/student/index.html").read_text(encoding="utf-8"))
    for pth in (cand_web / "student/tutorial/TESTED-BUILD.json",
                cand_web / "courses/mandarin/student/tutorial/TESTED-BUILD.json"):
        meta = json.loads(pth.read_text(encoding="utf-8"))
        expect("genuine tutorial metadata names Pilot-12 build/assets: " + pth.parent.parent.name,
               meta.get("classroom_player", {}).get("build") == "20261216-srs9-pilot-12" and
               len(meta.get("assets") or {}) >= 30 and
               str(meta.get("asset_version", "")).startswith("tut-"))
    deploy_pre = (ROOT / "docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh").read_text(encoding="utf-8")
    loop_lines = [ln for ln in deploy_pre.splitlines() if "for f in author/index.html" in ln]
    expect("deploy never sed-relabels student/tutorial.html",
           loop_lines and all("student/tutorial.html" not in ln for ln in loop_lines),
           loop_lines)
    expect("deploy requires verified English and Simplified-Chinese Mandarin tutorial packages",
           "validate_tutorial.py" in deploy_pre and
           "web/student/tutorial/TESTED-BUILD.json" in deploy_pre and
           "web/courses/mandarin/student/tutorial.html" in deploy_pre and
           "web/courses/mandarin/student/tutorial/TESTED-BUILD.json" in deploy_pre and
           "rm -rf \"$NEWWEB/student/tutorial\"" in deploy_pre and
           "DEPLOY_REHEARSAL_FIXTURES" in deploy_pre and
           "--rehearsal-fixture" in deploy_pre and
           "DEPLOY_REHEARSAL_FIXTURES requires empty DEPLOY_UNIT" in deploy_pre)
    expect("edition-lock messages omit empty brackets",
           "(c.editionPath || \"\") + \")\"" not in
           (CANDIDATE / "web/student/cloud.js").read_text(encoding="utf-8") and
           "(c.editionPath || \"\") + \")\"" not in
           (CANDIDATE / "web/courses/mandarin/student/cloud.js").read_text(encoding="utf-8"))

    # ---- shared asset dependencies ----------------------------------------
    web = PREVIEW / "web"
    symlinks = []
    for dirpath, dirnames, filenames in os.walk(web):
        for name in list(dirnames) + list(filenames):
            p = pathlib.Path(dirpath) / name
            if p.is_symlink():
                symlinks.append(str(p.relative_to(web)))
    expect("preview web tree contains no symlinks (shared assets are direct/hardlinked)", not symlinks, symlinks[:10])
    shared_required = [
        "glon.wasm", "glon-constrained.wasm", "libs/prelude.glon", "libs/strings.glon", "libs/strings-ext.glon",
        "fonts/VF-Canto-Large_monochrome.ttf", "characters/vendor/hanzi-writer.min.js", "audio/manifest.json",
        "courses/mandarin/glon.wasm", "courses/mandarin/fonts/VF-Canto-Large_monochrome.ttf",
        "courses/mandarin/characters/vendor/hanzi-writer.min.js", "courses/mandarin/audio/manifest.json",
    ]
    missing = [r for r in shared_required if not (web / r).is_file()]
    expect("preview root and Mandarin edition required shared assets all present", not missing, missing)
    mand = web / "courses/mandarin"
    if mand.is_dir():
        em = json.loads((mand / "audio/manifest.json").read_text(encoding="utf-8"))
        shared_audio = [e for e in em["entries"] if not str(e.get("resourceId", "")).startswith("nar-zh-")]
        narration = [e for e in em["entries"] if str(e.get("resourceId", "")).startswith("nar-zh-")]
        expect("Mandarin edition manifest/audio counts intact in preview",
               len(shared_audio) == 80 and len(narration) == 173 and
               all((mand / e["url"]).is_file() for e in em["entries"]))
        expect("Mandarin edition shared audio/immutable assets are hardlinked to web root",
               all((mand / "audio" / pathlib.Path(e["url"]).name).stat().st_ino ==
                   (web / e["url"]).stat().st_ino for e in shared_audio) and
               (mand / "glon.wasm").stat().st_ino == (web / "glon.wasm").stat().st_ino)
        cand_mand = CANDIDATE / "web/courses/mandarin"
        expect("Mandarin narration copies are independent and candidate shell matches preview",
               all((mand / "audio" / (e["resourceId"] + ".mp3")).stat().st_nlink == 1 for e in narration) and
               all((mand / p.relative_to(cand_mand)).is_file() and
                   sha256(mand / p.relative_to(cand_mand)) == sha256(p)
                   for p in cand_mand.rglob("*") if p.is_file()))
    else:
        expect("preview Mandarin edition directory exists", False, mand)
    src_audio = ROOT / "integrations/glon-languages-card-lessons/mandarin/audio/narration"
    expect("Mandarin builder source narration/curriculum assets complete",
           len(list(src_audio.glob("nar-zh-*.mp3"))) == 173 and
           (ROOT / "integrations/glon-languages-card-lessons/mandarin/course.json").is_file() and
           (web / "lexicon.json").is_file() and (web / "audio/manifest.json").is_file())
    # No old environment path inside preview configuration/web content.
    old_preview_hits = []
    for base in [caddy] + [p for p in web.rglob("*") if p.is_file() and p.suffix in {".html", ".js", ".css", ".json"}]:
        try:
            t = base.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for needle in OLD_REFS:
            if needle in t:
                old_preview_hits.append(str(base) + ":" + needle)
    expect("preview config/web has no references to obsolete environments", not old_preview_hits, old_preview_hits[:10])

    # ---- preview synthetic DB baseline -----------------------------------
    dbp = PREVIEW / "private-card-accounts/accounts.db"
    db_ok = False
    if dbp.is_file():
        db = sqlite3.connect("file:%s?mode=ro" % dbp, uri=True)
        try:
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            counts = dict(db.execute("SELECT status,COUNT(*) FROM students GROUP BY status").fetchall())
            classes = db.execute("SELECT COUNT(*) FROM classes").fetchone()[0]
            enrol = db.execute("SELECT COUNT(*) FROM class_enrolments WHERE status='active'").fetchone()[0]
            supp = db.execute("SELECT COUNT(*) FROM supplementary_course_access").fetchone()[0]
            triggers = db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0]
            db_ok = (integrity == "ok" and counts == {"active": 5, "quarantined": 234} and classes == 1 and
                     enrol == 5 and supp == 0 and triggers == 0 and dbp.stat().st_nlink == 1)
        finally:
            db.close()
    expect("preview database is the clean independent synthetic baseline", db_ok)

    # ---- deploy/rollback preparation -------------------------------------
    deploy_text = (ROOT / "docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh").read_text(encoding="utf-8")
    rollback_text = (ROOT / "docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh").read_text(encoding="utf-8")
    guard_text = (ROOT / "docs/design/class-enrolment-01/deploy/rollback_guard.py").read_text(encoding="utf-8")
    expect("deploy preflight checks live baseline and Mandarin assets and supports forward recovery",
           "TUTORIAL11=" in deploy_text and "Your password" in deploy_text and
           "build_mandarin_edition.py" in deploy_text and "--install-assets-only" in deploy_text and
           "forward-recovery" in deploy_text and "rollback_course_enrolment_guard_del" in deploy_text)
    expect("deploy writes atomic incomplete marker and drops guards only after smoke",
           "DEPLOY-INCOMPLETE.json" in deploy_text and "allow_complete_forward" in deploy_text and
           "fault_point()" in deploy_text and "after_app_swap" in deploy_text and
           "after_web_old_moved" in deploy_text and "after_web_swap" in deploy_text and
           deploy_text.index("smoke_ok=1") < deploy_text.index("rollback_must_change_guard") and
           "LAST-PILOT11-ROLLBACK-TIMESTAMP" in deploy_text and
           "no new Pilot-11 rollback point created" in deploy_text)
    expect("recovery procedure script/helper exists with explicit apply",
           (ROOT / "docs/design/class-enrolment-01/deploy/recover-class-enrolment-01.sh").is_file() and
           (ROOT / "docs/design/class-enrolment-01/deploy/recover_guard.py").is_file())
    expect("rollback unconditionally refuses inactive/unauthorised read exposure with no flag override",
           "inactive/quarantined" in guard_text and "off-primary/unauthorised progress" in guard_text and
           "if not exposure:" in guard_text and "Pilot-11 would let" in guard_text and
           "rollback_course_enrolment_guard_del" in guard_text and
           "BEGIN EXCLUSIVE" in rollback_text + guard_text and
           "PRAGMA locking_mode=EXCLUSIVE" in guard_text and
           "COMMIT" in guard_text and
           "students.status" in guard_text)
    expect("rollback commits guards/session revocation before file switch (F3 fail-closed)",
           guard_text.index("db.execute(\"COMMIT\")") < guard_text.index("atomic_copy_file(pre_app, current_app)") and
           "ROLLBACK-INCOMPLETE.json" in guard_text and
           "backup for $TS is not the published Pilot-11 app" in rollback_text)
    expect("rollback script uses read-only preflight then locked atomic apply",
           "check" in rollback_text and "apply" in rollback_text and
           "rollback_guard.py" in rollback_text and "systemctl --user stop" in rollback_text and
           "recover-class-enrolment-01.sh --apply" in rollback_text)
    rehearsal_text = (ROOT / "tests/class-enrolment-01/rollback_rehearsal.py").read_text(encoding="utf-8")
    expect("rollback rehearsal proves Claude B1, synthetic rejection, interruptions and recovery",
           "Claude B1 case 1" in rehearsal_text and "Claude B1 case 2" in rehearsal_text and
           "both allow flags" in rehearsal_text and "locked refusal left candidate" in rehearsal_text and
           "DELETE guard blocks" in rehearsal_text and
           "production deploy path rejects synthetic rehearsal fixture" in rehearsal_text and
           "production tutorial validator rejects synthetic 1x1 PNG" in rehearsal_text and
           "production tutorial validator rejects fake MP4" in rehearsal_text and
           "deploy interrupted at " in rehearsal_text and
           "rollback interrupted at " in rehearsal_text and
           "recovery completed forward" in rehearsal_text and
           "forward recovery deploy over refused candidate" in rehearsal_text and
           "forward re-deploy over rolled-back Pilot-11" in rehearsal_text)

    # ---- final acceptance/preparation report present ---------------------
    report = ROOT / "docs/design/GL-LANGUAGES-PILOT12-FINAL-ACCEPTANCE-PREP.md"
    expect("final acceptance preparation report exists with G13 checklist",
           report.is_file() and "G13" in report.read_text(encoding="utf-8"))

    if FAILS:
        print("CLASS_MANDARIN_PRE_ACCEPTANCE_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("PASSED %d checks" % PASSES)
    print("CLASS_MANDARIN_PRE_ACCEPTANCE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
