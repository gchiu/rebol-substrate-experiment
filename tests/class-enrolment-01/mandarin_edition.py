#!/usr/bin/env python3
"""GL-LANGUAGES-MANDARIN-03 integrated Mandarin edition static acceptance.

Checks the integrated Pilot-12 candidate shell at /courses/mandarin/ without
requiring a running server: four accepted lessons only (no curriculum
expansion), accepted narration provenance and audio source files, localized
Simplified-Chinese account/client UI, candidate SHA256SUMS, immutable asset
sharing / mutable isolation in the isolated preview when present, and deploy
script integration. Never modifies the live staging database or files.
"""
import hashlib
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAND = ROOT / "docs/design/class-enrolment-01/candidate"
ED = CAND / "web/courses/mandarin"
PREVIEW = pathlib.Path("/var/tmp/glon-class-enrolment-01-preview")
ISO = ROOT / "scripts/glon_mutable_isolation.py"
DEPLOY = ROOT / "docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh"
ROLLBACK = ROOT / "docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh"
FAILS = []
PASSES = 0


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
    # ---- candidate manifest / integrity -----------------------------------
    sums = CAND / "SHA256SUMS"
    expect("candidate SHA256SUMS includes Mandarin edition shell",
           "web/courses/mandarin/deploy-meta.json" in sums.read_text(encoding="utf-8") and
           "web/courses/mandarin/student/cloud.js" in sums.read_text(encoding="utf-8"))
    p = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=str(CAND), text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    expect("candidate SHA256SUMS verifies all overlay files", p.returncode == 0, p.stdout[-400:])

    meta = json.loads((ED / "deploy-meta.json").read_text(encoding="utf-8"))
    expect("candidate deploy-meta courseId/editionPath/build",
           meta.get("courseId") == "yue-for-mandarin-01" and
           meta.get("editionPath") == "/courses/mandarin/" and
           meta.get("build") == "20261216-srs9-pilot-12", meta)
    expect("candidate deploy-meta has exactly four lessons and no expansion",
           len(meta.get("lessons") or []) == 4 and
           [x["id"] for x in meta["lessons"]] == ["mandarin-01-day-01", "mandarin-02-day-01",
                                                  "mandarin-03-day-01", "mandarin-04-day-01"] and
           sum(x["cards"] for x in meta["lessons"]) == 160 and
           sum(x["targetExpressions"] for x in meta["lessons"]) == 46,
           meta.get("lessons"))
    expect("candidate lesson titles are the accepted Simplified-Chinese titles",
           [x["title"] for x in meta["lessons"]] == [
               "第一课：问候和自我介绍", "第二课：姓氏与住处",
               "第三课：称呼与道歉", "第四课：请求重复与表达能力"],
           [x["title"] for x in meta["lessons"]])
    nar = meta.get("narration") or {}
    expect("accepted Mandarin narration metadata preserved",
           nar.get("instructionVoice") == "zh-CN-XiaoxiaoNeural" and
           nar.get("instructionRate") == "-5%" and
           nar.get("instructionFormat") == "audio-24khz-48kbitrate-mono-mp3" and
           nar.get("instructionLang") == "zh" and nar.get("targetLang") == "yue" and
           nar.get("cardsWithNarration") == 160 and nar.get("totalSegments") == 311 and
           nar.get("mandarinSegments") == 228 and nar.get("cantoneseSegments") == 83 and
           nar.get("mandarinUniqueClips") == 173 and nar.get("cantoneseUniqueClips") == 53 and
           nar.get("mandarinBytes") == 9684432, nar)

    # ---- candidate shell does not duplicate complete/immutable assets -----
    expect("candidate has no duplicated wasm/fonts/characters/libs/shared audio",
           not (ED / "glon.wasm").exists() and not (ED / "glon-constrained.wasm").exists() and
           not (ED / "fonts").exists() and not (ED / "characters").exists() and
           not (ED / "libs").exists() and
           not list((ED / "audio").glob("*.wav")) and not list((ED / "audio").glob("*.mp3")))
    cand_audio_files = sorted(p.name for p in (ED / "audio").glob("*"))
    expect("candidate audio contains only manifest.json (audio installed at deploy/preview)",
           cand_audio_files == ["manifest.json"], cand_audio_files)

    # ---- manifest/audio source integrity ----------------------------------
    manifest = json.loads((ED / "audio/manifest.json").read_text(encoding="utf-8"))
    entries = manifest.get("entries") or []
    shared = [e for e in entries if not str(e.get("resourceId", "")).startswith("nar-zh-")]
    mandarin = [e for e in entries if str(e.get("resourceId", "")).startswith("nar-zh-")]
    expect("manifest has 253 entries = 80 shared Cantonese + 173 Mandarin narration",
           len(entries) == 253 and len(shared) == 80 and len(mandarin) == 173,
           (len(entries), len(shared), len(mandarin)))
    expect("manifest narration summary matches accepted MAR-02 provenance",
           manifest.get("narration", {}).get("instructionVoice") == "zh-CN-XiaoxiaoNeural" and
           manifest.get("narration", {}).get("instructionRate") == "-5%" and
           manifest.get("narration", {}).get("instructionFormat") == "audio-24khz-48kbitrate-mono-mp3" and
           manifest.get("narration", {}).get("mandarinUniqueClips") == 173)
    src_audio = ROOT / "integrations/glon-languages-card-lessons/mandarin/audio/narration"
    source_bad = []
    for e in mandarin:
        rid = e["resourceId"]
        f = src_audio / (rid + ".mp3")
        if not f.is_file() or f.stat().st_size != int(e.get("bytes", -1)):
            source_bad.append(rid)
        if e.get("voice") != "zh-CN-XiaoxiaoNeural" or e.get("rate") != "-5%" or e.get("lang") != "zh":
            source_bad.append(rid + ":meta")
    expect("all 173 Mandarin narration clips match repository source size/voice/rate",
           len(list(src_audio.glob("nar-zh-*.mp3"))) == 173 and not source_bad, source_bad[:5])
    expect("all shared audio references keep accepted shared Cantonese WAV/MP3 URLs",
           all(str(e.get("url", "")).startswith("audio/") for e in shared) and
           all(str(e.get("voice", "")).startswith("zh-HK-") for e in shared) and
           all(not str(e.get("voice", "")).startswith("en-") for e in entries))

    # ---- four lesson files, sidecars, prompt roles ------------------------
    course = json.loads((ROOT / "integrations/glon-languages-card-lessons/mandarin/course.json").read_text(encoding="utf-8"))
    expect("source course still contains exactly four accepted lessons",
           len(course.get("lessons") or []) == 4, len(course.get("lessons") or []))
    bundles = sorted(p.stem for p in (ED / "bundles").glob("mandarin-*.glon"))
    expect("candidate bundles contain the four accepted Mandarin lessons",
           bundles == ["mandarin-01-day-01", "mandarin-02-day-01", "mandarin-03-day-01", "mandarin-04-day-01"], bundles)
    side_ok = True
    total_cards = 0
    for entry in course["lessons"]:
        side = json.loads((ED / "narration" / (entry["id"] + ".json")).read_text(encoding="utf-8"))
        total_cards += len(side.get("cards") or [])
        meta_l = next(x for x in meta["lessons"] if x["id"] == entry["id"])
        if len(side.get("cards") or []) != 40 or side.get("bundleHash") != meta_l["bundleHash"] or not (ED / "prompt-roles" / (entry["id"] + ".json")).is_file():
            side_ok = False
    expect("four narration sidecars have 40 cards each and matching bundle hashes",
           side_ok and total_cards == 160, total_cards)

    # ---- Simplified-Chinese student/account client ------------------------
    cloud_text = (ED / "student/cloud.js").read_text(encoding="utf-8")
    app_text = (ED / "student/app.js").read_text(encoding="utf-8")
    host_text = (ED / "host.js").read_text(encoding="utf-8")
    preview_text = (ED / "preview.html").read_text(encoding="utf-8")
    card_engine_text = (ED / "bundles/cards/card-engine.glon").read_text(encoding="utf-8")
    index_text = (ED / "student/index.html").read_text(encoding="utf-8")
    for zh in ["云账户", "用户名", "密码", "登录", "退出登录", "账户设置", "修改密码",
               "修改临时密码", "已登录", "已授权课程", "主修班级", "补充自学", "云端保存等待中",
               "已同步", "用户名或密码不正确", "课程版本", "重新登录后继续"]:
        expect("Chinese cloud/account UI contains: " + zh, zh in cloud_text)
    for en_bad in ["\"Cloud account\"", "Sign in to study", "Not signed in", "Change password",
                   "Account settings", "No class assigned. Ask your teacher", "Your teacher can see"]:
        expect("Mandarin cloud client has no untranslated UI phrase: " + en_bad, en_bad not in cloud_text)
    expect("Mandarin cloud client retains multi-course/session/sync/privacy logic",
           "supplementaryCourses" in cloud_text and "authorisedCourses" in cloud_text and
           "glon-account-locked" in cloud_text and "glon-cloud-pending-v1" in cloud_text and
           "X-CSRF-Token" in cloud_text and "/api/account/password" in cloud_text)
    for zh in ["登录后学习", "尚未分配班级", "课程版本", "修改临时密码", "你已登录", "云同步失败", "请重新登录后继续"]:
        expect("Chinese app locked/status UI contains: " + zh, zh in app_text)
    expect("Mandarin app retains accountLocked/state/session handling",
           "accountLocked" in app_text and "applyAccountView" in app_text and
           "glon-account-locked" in app_text and "Cloud.start" in app_text)
    player_ui = host_text + preview_text + card_engine_text + (ED / "bundles/cards/progressive-engine.glon").read_text(encoding="utf-8")
    for zh in ["教学旁白", "重听全部", "↺ 重听", "粤语重听完毕", "普通话讲解", "粤语示范", "深色模式", "显示答案", "完成本课"]:
        expect("Chinese lesson player UI contains: " + zh, zh in player_ui)
    expect("index is zh-Hans with account badge, cloud slot and cloud.js",
           'lang="zh-Hans"' in index_text and "cloud-slot" in index_text and
           "account-badge" in index_text and 'src="cloud.js' in index_text and
           "20261216-srs9-pilot-12" in index_text)
    expect("Mandarin header has visible working Simplified-Chinese tutorial link",
           'class="tab tutorial-access" href="tutorial.html"' in index_text and
           ">教程</a>" in index_text and (ED / "student/tutorial.html").is_file() and
           (ED / "student/tutorial/TESTED-BUILD.json").is_file())
    en_cloud = (CAND / "web/student/cloud.js").read_text(encoding="utf-8")
    expect("edition-lock messages omit empty brackets in English and Mandarin",
           "(c.editionPath || \"\") + \")\"" not in cloud_text and
           "(c.editionPath || \"\") + \")\"" not in en_cloud and
           "c.editionPath ? \" (\" + c.editionPath + \")\" : \"\"" in cloud_text and
           "c.editionPath ? \" (\" + c.editionPath + \")\" : \"\"" in en_cloud)
    expect("Mandarin path-scoped service worker registration and cache",
           "/courses/mandarin/sw.js" in (ED / "register-sw.js").read_text(encoding="utf-8") and
           "glon-path-" in (ED / "sw.js").read_text(encoding="utf-8") and
           'url.pathname === "/api"' in (ED / "sw.js").read_text(encoding="utf-8") and
           "wantsRange" in (ED / "sw.js").read_text(encoding="utf-8"))

    # ---- deploy/rollback integration scripts ------------------------------
    deploy_text = DEPLOY.read_text(encoding="utf-8")
    expect("deploy preflight/install includes Mandarin shell, asset installer and smoke tests",
           "courses/mandarin" in deploy_text and "build_mandarin_edition.py" in deploy_text and
           "--install-assets-only" in deploy_text and
           "/courses/mandarin/student/curriculum.json" in deploy_text and
           "/courses/mandarin/audio/manifest.json" in deploy_text)
    rollback_text = ROLLBACK.read_text(encoding="utf-8")
    guard_text = (ROOT / "docs/design/class-enrolment-01/deploy/rollback_guard.py").read_text(encoding="utf-8")
    expect("rollback keeps supplementary/revoked/inactive read-side refusal and INSERT/UPDATE/DELETE write guards",
           "supplementary_course_access" in rollback_text + guard_text and
           "off-primary" in rollback_text + guard_text and "--allow-supplementary" in rollback_text and
           "rollback_course_enrolment_guard_ins" in guard_text and
           "rollback_course_enrolment_guard_del" in guard_text and
           "BEGIN EXCLUSIVE" in rollback_text + guard_text)
    builder = ROOT / "integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py"
    expect("integrated builder exists and declares immutable-only sharing",
           builder.is_file() and "hardlink" in builder.read_text(encoding="utf-8") and
           "install-assets-only" in builder.read_text(encoding="utf-8"))

    # ---- isolated preview (optional if built in this environment) ---------
    if PREVIEW.is_dir():
        edp = PREVIEW / "web/courses/mandarin"
        expect("isolated preview serves real Mandarin edition shell",
               (edp / "student/index.html").is_file() and
               json.loads((edp / "student/curriculum.json").read_text(encoding="utf-8"))["course"]["id"] == "yue-for-mandarin-01")
        expect("isolated preview edition shell matches candidate byte-for-byte",
               all(sha256(p) == sha256(edp / p.relative_to(ED))
                   for p in ED.rglob("*") if p.is_file()),
               [str(p.relative_to(ED)) for p in ED.rglob("*") if p.is_file() and
                (not (edp / p.relative_to(ED)).is_file() or sha256(p) != sha256(edp / p.relative_to(ED)))][:5])
        expect("preview has all 173 narration audio copies and 80 shared audio hardlinks",
               len(list((edp / "audio").glob("nar-zh-*.mp3"))) == 173 and
               all((edp / "audio" / pathlib.Path(e["url"]).name).stat().st_nlink > 1 for e in shared) and
               all((edp / "audio" / (e["resourceId"] + ".mp3")).stat().st_nlink == 1 for e in mandarin))
        for shared_path in ["glon.wasm", "glon-constrained.wasm", "fonts/VF-Canto-Large_monochrome.ttf",
                            "characters/vendor/hanzi-writer.min.js"]:
            expect("preview edition shares immutable asset hardlink: " + shared_path,
                   (edp / shared_path).stat().st_nlink > 1 and
                   (edp / shared_path).stat().st_ino == (PREVIEW / "web" / shared_path).stat().st_ino)
        p = subprocess.run([sys.executable, str(ISO), "check", str(PREVIEW / "web")],
                           text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        res = json.loads(p.stdout or "{}")
        expect("preview full-tree mutable isolation check passes",
               p.returncode == 0 and res.get("problems") == [] and res.get("mutable", 0) >= 450,
               (p.returncode, p.stderr[-300:], res.get("problems")))
        # Resolved block usage is measured separately; check sparse/independent
        # incremental edition size (including genuine Mandarin tutorial) stays under 25 MiB excluding shared links.
        independent = 0
        for base, dirs, files in os.walk(edp):
            for f in files:
                st = os.lstat(os.path.join(base, f))
                if st.st_nlink == 1:
                    independent += st.st_blocks * 512
        expect("preview edition incremental independent storage < 25 MiB",
               0 < independent < 25 * 1024 * 1024, independent)

    if FAILS:
        print("CLASS_MANDARIN_EDITION_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("PASSED %d checks" % PASSES)
    print("CLASS_MANDARIN_EDITION_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
