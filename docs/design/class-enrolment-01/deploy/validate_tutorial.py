#!/usr/bin/env python3
"""Validate genuine versioned Pilot-12 tutorial packages before deployment.

Required packages (never relabelled from Pilot-11):
  web/student/tutorial.html + web/student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}
  web/courses/mandarin/student/tutorial.html +
    web/courses/mandarin/student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}

TESTED-BUILD.json asset keys are relative to the student/ directory (for
example tutorial.html and tutorial/img/d01-signed-out.png) and every listed
SHA-256 must match. The metadata must name the exact classroom build
20261216-srs9-pilot-12 (or the build passed on the command line), carry a new
asset_version (not the Pilot-11 tut-20261216a), and record tests/tutorial.js and
tools/check_tutorial.py results. The Mandarin tutorial must be Simplified
Chinese (lang="zh-Hans", language "zh-Hans") with accepted Mandarin narration
(zh-CN-XiaoxiaoNeural, rate -5%).
"""
import hashlib
import json
import pathlib
import re
import sys

OLD_BUILD = "20261215-srs9-pilot-11"
OLD_ASSET = "tut-20261216a"
REQUIRED_EN = [
    "Which site are you using?",
    "Quick start",
    "A short walkthrough",
    "Signing in",
    "Your password",
    "Changing your password",
    "If you forget your password",
    "Change temporary password",
    "Password change required before studying",
    "Devices that are offline",
    "Your class",
    "Supplementary course",
]
REQUIRED_ASSET_FILES = [
    "tutorial.html",
    "tutorial/tutorial.css",
    "tutorial/video/walkthrough.mp4",
    "tutorial/video/walkthrough.vtt",
    "tutorial/video/walkthrough-poster.png",
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fail(msg):
    raise AssertionError(msg)


def validate_package(student_dir, new_build, kind):
    html_path = student_dir / "tutorial.html"
    if not html_path.is_file():
        fail("missing %s tutorial.html" % kind)
    html = html_path.read_text(encoding="utf-8", errors="replace")
    if new_build not in html:
        fail("%s tutorial.html does not name classroom build %s" % (kind, new_build))
    if OLD_BUILD in html:
        fail("%s tutorial.html still contains old build %s" % (kind, OLD_BUILD))
    if OLD_ASSET in html:
        fail("%s tutorial.html still contains old tutorial asset version %s" % (kind, OLD_ASSET))

    meta_path = student_dir / "tutorial/TESTED-BUILD.json"
    if not meta_path.is_file():
        fail("missing %s tutorial/TESTED-BUILD.json" % kind)
    meta_text = meta_path.read_text(encoding="utf-8", errors="replace")
    try:
        meta = json.loads(meta_text)
    except Exception as e:
        fail("%s TESTED-BUILD.json is not valid JSON: %s" % (kind, e))
    if not isinstance(meta, dict):
        fail("%s TESTED-BUILD.json is not an object" % kind)
    if OLD_BUILD in meta_text:
        fail("%s TESTED-BUILD.json still contains old build %s" % (kind, OLD_BUILD))
    if OLD_ASSET in meta_text:
        fail("%s TESTED-BUILD.json still contains old asset version %s" % (kind, OLD_ASSET))
    cp = meta.get("classroom_player")
    if not isinstance(cp, dict) or cp.get("build") != new_build:
        fail("%s TESTED-BUILD.json classroom_player.build is not %s" % (kind, new_build))
    asset_version = meta.get("asset_version")
    if not isinstance(asset_version, str) or not asset_version.startswith("tut-") or asset_version == OLD_ASSET:
        fail("%s TESTED-BUILD.json needs a new asset_version (not %s)" % (kind, OLD_ASSET))
    title = str(meta.get("tutorial") or "")
    if not title or "pilot-11" in title.lower():
        fail("%s TESTED-BUILD.json tutorial title is missing or still names Pilot-11" % kind)
    checks = meta.get("checks")
    if not isinstance(checks, dict):
        fail("%s TESTED-BUILD.json has no checks evidence" % kind)
    for key in ("tests/tutorial.js", "tools/check_tutorial.py"):
        val = str(checks.get(key) or "")
        if not val or not re.search(r"(PASS|OK|\b\d+\s*/\s*\d+\b)", val, re.I) or re.search(r"\bFAIL", val, re.I):
            fail("%s TESTED-BUILD.json checks[%r] does not record a passing result" % (kind, key))

    assets = meta.get("assets")
    if not isinstance(assets, dict) or len(assets) < 30:
        fail("%s TESTED-BUILD.json assets map is missing or too small" % kind)
    for key in REQUIRED_ASSET_FILES:
        if key not in assets:
            fail("%s TESTED-BUILD.json assets missing %s" % (kind, key))
    images = 0
    for key, digest in assets.items():
        if not isinstance(key, str) or key.startswith("/") or ".." in pathlib.PurePosixPath(key).parts:
            fail("%s TESTED-BUILD.json has unsafe asset path %r" % (kind, key))
        p = student_dir / key
        if not p.is_file():
            fail("%s tutorial asset missing: %s" % (kind, key))
        if not isinstance(digest, str) or sha256(p) != digest.lower():
            fail("%s tutorial asset hash mismatch: %s" % (kind, key))
        if key.startswith("tutorial/img/") and key.lower().endswith(".png"):
            images += 1
    if images < 30:
        fail("%s tutorial assets include only %d screenshots (need >=30)" % (kind, images))

    img_tags = len(re.findall(r"<img\b", html, re.I))
    if img_tags < 30:
        fail("%s tutorial.html has only %d screenshots (need >=30)" % (kind, img_tags))
    refs = re.findall(r'(?:src|href|poster)="([^"#?]+)', html)
    for ref in refs:
        if ref.startswith("tutorial/"):
            if not (student_dir / ref).is_file():
                fail("%s tutorial.html references missing asset %s" % (kind, ref))
    return html, meta


def main(argv):
    if len(argv) < 3:
        print("usage: validate_tutorial.py WEB_ROOT NEW_BUILD [OLD_BUILD]")
        return 2
    web_root = pathlib.Path(argv[1])
    new_build = argv[2]
    try:
        en_html, en_meta = validate_package(web_root / "student", new_build, "English")
        for term in REQUIRED_EN:
            if term not in en_html:
                fail("English tutorial.html missing required section text: " + term)
        m_dir = web_root / "courses/mandarin/student"
        zh_html, zh_meta = validate_package(m_dir, new_build, "Mandarin")
        if not re.search(r'<html\b[^>]*\blang=["\']zh-Hans["\']', zh_html, re.I):
            fail("Mandarin tutorial.html is not lang=zh-Hans")
        if zh_meta.get("language") != "zh-Hans":
            fail("Mandarin TESTED-BUILD.json does not declare language zh-Hans")
        narr = zh_meta.get("narration")
        if not isinstance(narr, dict):
            narr = (zh_meta.get("classroom_player") or {}).get("narration")
        if not isinstance(narr, dict) or narr.get("voice") != "zh-CN-XiaoxiaoNeural" or narr.get("rate") != "-5%":
            fail("Mandarin TESTED-BUILD.json must declare narration voice zh-CN-XiaoxiaoNeural rate -5%")
        for term in ("班级", "补充", "密码"):
            if term not in zh_html:
                fail("Mandarin tutorial.html missing Simplified-Chinese section term: " + term)
    except AssertionError as e:
        print("STOP: tutorial package invalid: " + str(e))
        return 1
    print("tutorial packages ok: English asset_version=%s; Mandarin asset_version=%s" % (
        en_meta.get("asset_version"), zh_meta.get("asset_version")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
