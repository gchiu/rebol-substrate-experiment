#!/usr/bin/env python3
"""Validate genuine versioned Pilot-12 tutorial packages before deployment.

Production mode (default) requires real media and real verification evidence:
  * English package:
      web/student/tutorial.html +
      web/student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}
  * separate Simplified-Chinese Mandarin package:
      web/courses/mandarin/student/tutorial.html +
      web/courses/mandarin/student/tutorial/{TESTED-BUILD.json,tutorial.css,img/,video/}

The validator verifies the exact classroom build id, a new asset_version, every
asset SHA-256, real PNG dimensions/file sizes (rejects 1x1 fixtures), MP4 box
structure/duration/video+audio tracks and codecs, VTT cue count/timing/coverage,
metadata passing test results (tests/tutorial.js and tools/check_tutorial.py),
actual browser evidence (URL/build/browser/check counts and a hashed PASS log),
required guide sections, Simplified-Chinese Mandarin lang/voice requirements,
and rejects rehearsal/synthetic fixture markers.

Rehearsal fixtures are separate: `--rehearsal-fixture` accepts ONLY packages
explicitly marked `"rehearsal_fixture": true` for deployment-mechanics tests;
the production deployment path never passes that mode and rejects such packages.
"""
import hashlib
import json
import pathlib
import re
import struct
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
FIXTURE_MARKERS = (
    "rehearsal_fixture",
    "rehearsal fixture",
    "synthetic fixture",
    "synthetic deployment fixture",
    "synthetic tutorial",
    "not final tutorial",
    "not production evidence",
    "tutorial-fixture",
    "fixture only",
    "rehearsal-only",
    "rehearsal only",
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fail(msg):
    raise AssertionError(msg)


def parse_png(path):
    data = path.read_bytes()
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        fail("not a valid PNG: %s" % path.name)
    if data[12:16] != b"IHDR":
        fail("PNG missing IHDR: %s" % path.name)
    w, h = struct.unpack(">II", data[16:24])
    return w, h, len(data)


def check_png(path, label, min_w, min_h, min_area, min_bytes):
    w, h, size = parse_png(path)
    if w < min_w or h < min_h or w * h < min_area or size < min_bytes:
        fail("%s PNG is too small/synthetic looking: %s (%dx%d, %d bytes)" % (label, path.name, w, h, size))


def mp4_boxes(data, start, end, depth=0):
    i = start
    out = []
    while i + 8 <= end:
        size = struct.unpack(">I", data[i:i + 4])[0]
        typ = data[i + 4:i + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if i + 16 > end:
                fail("truncated MP4 extended box")
            size = struct.unpack(">Q", data[i + 8:i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            fail("invalid MP4 box size for %r" % typ)
        out.append((typ, i, hdr, size, i + hdr, i + size, depth))
        if typ in ("moov", "trak", "mdia", "minf", "stbl"):
            out.extend(mp4_boxes(data, i + hdr, i + size, depth + 1))
        i += size
    if i != end:
        fail("trailing bytes in MP4 box structure")
    return out


def parse_mp4(path):
    data = path.read_bytes()
    if len(data) < 1024:
        fail("MP4 is too small to be a real walkthrough: %s" % path.name)
    boxes = mp4_boxes(data, 0, len(data))
    top = [b for b in boxes if b[6] == 0]
    top_types = [b[0] for b in top]
    for required in ("ftyp", "moov", "mdat"):
        if required not in top_types:
            fail("MP4 missing %s box: %s" % (required, path.name))
    ftyp = next(b for b in top if b[0] == "ftyp")
    if ftyp[4] + 8 > ftyp[5]:
        fail("MP4 ftyp box has no brand")
    mdat = next(b for b in top if b[0] == "mdat")
    mdat_payload = mdat[3] - mdat[2]
    if mdat_payload < 50000:
        fail("MP4 mdat payload is too small (%d bytes); fake video fixture rejected" % mdat_payload)
    mvhd = next((b for b in boxes if b[0] == "mvhd"), None)
    if not mvhd:
        fail("MP4 missing mvhd")
    p = mvhd[4]
    version = data[p]
    if version == 1:
        timescale, duration = struct.unpack(">IQ", data[p + 20:p + 32])
    else:
        timescale, duration = struct.unpack(">II", data[p + 12:p + 20])
    if timescale <= 0 or duration <= 0:
        fail("MP4 has invalid timescale/duration")
    seconds = duration / float(timescale)
    tracks = []
    for box in boxes:
        if box[0] != "trak" or box[6] != 1:
            continue  # direct children of moov only
        # find this trak's descendants
        tstart, tend = box[4], box[5]
        sub = [b for b in boxes if tstart <= b[1] < tend]
        handler = None
        codecs = []
        samples = 0
        for b in sub:
            if b[0] == "hdlr" and b[4] + 12 <= b[5]:
                handler = data[b[4] + 8:b[4] + 12].decode("latin1")
            if b[0] == "stsd" and b[4] + 8 <= b[5]:
                ep = b[4]
                count = struct.unpack(">I", data[ep + 4:ep + 8])[0]
                off = ep + 8
                for _ in range(count):
                    if off + 16 > b[5]:
                        break
                    esize = struct.unpack(">I", data[off:off + 4])[0]
                    fmt = data[off + 4:off + 8].decode("latin1")
                    codecs.append(fmt)
                    if esize < 8:
                        break
                    off += esize
            if b[0] in ("stsz", "stz2") and b[4] + 12 <= b[5]:
                if b[0] == "stsz":
                    samples = max(samples, struct.unpack(">I", data[b[4] + 8:b[4] + 12])[0])
                else:
                    samples = max(samples, struct.unpack(">I", data[b[4] + 8:b[4] + 12])[0])
            if b[0] in ("stco", "co64") and b[4] + 8 <= b[5]:
                chunks = struct.unpack(">I", data[b[4] + 4:b[4] + 8])[0]
                if chunks <= 0:
                    fail("MP4 track has no sample chunks: %s" % path.name)
        if handler:
            tracks.append({"handler": handler, "codecs": codecs, "samples": samples})
    video = [t for t in tracks if t["handler"] == "vide"]
    audio = [t for t in tracks if t["handler"] == "soun"]
    video_codecs = {"avc1", "hvc1", "hev1", "vp09", "av01", "mp4v"}
    audio_codecs = {"mp4a", "opus", "ac-3", "ec-3"}
    if not video:
        fail("MP4 has no video stream: %s" % path.name)
    if not any(c in video_codecs for c in video[0]["codecs"]):
        fail("MP4 video stream has no recognised codec: %s" % video[0]["codecs"])
    if video[0]["samples"] <= 0:
        fail("MP4 video stream has zero samples: %s" % path.name)
    for a in audio:
        if not any(c in audio_codecs for c in a["codecs"]):
            fail("MP4 audio stream has no recognised codec: %s" % a["codecs"])
        if a["samples"] <= 0:
            fail("MP4 audio stream has zero samples: %s" % path.name)
    return seconds, tracks, mdat_payload


def parse_ts(text):
    m = re.match(r"(?:(\d+):)?(\d{2}):(\d{2})\.(\d{3})$", text)
    if not m:
        return None
    h = int(m.group(1) or 0)
    return h * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000.0


def parse_vtt(path, duration, kind):
    text = path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
    if not text.startswith("WEBVTT"):
        fail("caption file is not WEBVTT: %s" % path.name)
    lines = text.splitlines()
    cues = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = re.match(r"^(\S+)\s+-->\s+(\S+)(?:\s+.*)?$", line)
        if m:
            start = parse_ts(m.group(1))
            end = parse_ts(m.group(2))
            if start is None or end is None:
                fail("invalid VTT cue timestamp in %s: %r" % (path.name, line))
            i += 1
            body = []
            while i < len(lines) and lines[i].strip() != "":
                body.append(lines[i].strip())
                i += 1
            cues.append((start, end, " ".join(body)))
            continue
        i += 1
    if len(cues) < 20:
        fail("%s has only %d VTT cues (need >=20)" % (path.name, len(cues)))
    prev_start = -1.0
    prev_end = -1.0
    unique_texts = set()
    for start, end, body in cues:
        if end <= start:
            fail("VTT cue end must be after start in %s" % path.name)
        if start < prev_start - 0.001 or start < prev_end - 0.05:
            fail("VTT cues are not ordered/non-overlapping in %s" % path.name)
        if not body:
            fail("VTT cue has no caption text in %s" % path.name)
        prev_start, prev_end = start, end
        unique_texts.add(body)
        if kind == "Mandarin" and not re.search(r"[\u4e00-\u9fff]", body):
            fail("Mandarin caption cue has no Chinese text: %r" % body[:60])
        if kind == "English" and not re.search(r"[A-Za-z]", body):
            fail("English caption cue has no text: %r" % body[:60])
    if len(unique_texts) < 10:
        fail("%s has too few distinct caption cues (%d); fake fixture rejected" % (path.name, len(unique_texts)))
    if abs(prev_end - duration) > 5.0:
        fail("VTT captions do not cover the video duration (last %.3fs vs video %.3fs)" % (prev_end, duration))
    return len(cues)


def unpack_checks(meta, kind):
    checks = meta.get("checks")
    if not isinstance(checks, dict):
        fail("%s TESTED-BUILD.json has no checks evidence" % kind)
    for key, minimum in (("tests/tutorial.js", 20), ("tools/check_tutorial.py", 12)):
        val = checks.get(key)
        if not isinstance(val, str) or not val.strip():
            fail("%s TESTED-BUILD.json checks[%r] missing" % (kind, key))
        if re.search(r"(?i)\bFAIL", val):
            fail("%s TESTED-BUILD.json checks[%r] records a failure: %s" % (kind, key, val))
        m = re.search(r"\b(\d+)\s*/\s*(\d+)\b", val)
        if not m:
            fail("%s TESTED-BUILD.json checks[%r] has no N/N result: %s" % (kind, key, val))
        passed, total = int(m.group(1)), int(m.group(2))
        if passed != total or total < minimum:
            fail("%s TESTED-BUILD.json checks[%r] is not a full pass (need >=%d): %s" % (kind, key, minimum, val))
        if not re.search(r"(?i)\b(PASS|OK)\b", val):
            fail("%s TESTED-BUILD.json checks[%r] does not say PASS/OK: %s" % (kind, key, val))
    frame = checks.get("frame_review")
    if not isinstance(frame, str) or len(frame.strip()) < 10 or re.search(r"(?i)\bFAIL", frame):
        fail("%s TESTED-BUILD.json checks.frame_review is missing or failed" % kind)


def validate_browser_evidence(meta, student_dir, kind, new_build):
    be = meta.get("browser_evidence")
    if not isinstance(be, dict):
        fail("%s TESTED-BUILD.json has no actual browser_evidence object" % kind)
    if str(be.get("result") or "").upper() != "PASS":
        fail("%s browser_evidence.result must be PASS" % kind)
    for field in ("browser", "url", "captured_at"):
        if not isinstance(be.get(field), str) or len(be[field].strip()) < 3:
            fail("%s browser_evidence.%s missing" % (kind, field))
    if be.get("build") != new_build:
        fail("%s browser_evidence.build is not %s" % (kind, new_build))
    expected_suffix = "/student/tutorial.html" if kind == "English" else "/courses/mandarin/student/tutorial.html"
    url_path = be["url"].split("?", 1)[0].split("#", 1)[0]
    if not url_path.endswith(expected_suffix):
        fail("%s browser_evidence.url must end %s (got %s)" % (kind, expected_suffix, be["url"]))
    passed, total = be.get("checks_passed"), be.get("checks_total")
    if isinstance(passed, bool) or isinstance(total, bool) or not isinstance(passed, int) or not isinstance(total, int):
        fail("%s browser_evidence check counts must be integers" % kind)
    if passed != total or total < 20:
        fail("%s browser_evidence is not a full browser pass (need >=20 checks): %s/%s" % (kind, passed, total))
    log_path = be.get("log_path")
    if not isinstance(log_path, str) or not log_path.startswith("tutorial/") or ".." in pathlib.PurePosixPath(log_path).parts:
        fail("%s browser_evidence.log_path must be a tutorial/ relative path" % kind)
    lp = student_dir / log_path
    if not lp.is_file():
        fail("%s browser_evidence log missing: %s" % (kind, log_path))
    actual = sha256(lp)
    if not isinstance(be.get("log_sha256"), str) or actual != be["log_sha256"].lower():
        fail("%s browser_evidence log_sha256 mismatch" % kind)
    log_text = lp.read_text(encoding="utf-8", errors="replace")
    if "PASS" not in log_text or re.search(r"(?m)^\s*(FAIL|FAILURES)\b", log_text):
        fail("%s browser_evidence log does not record a passing run" % kind)
    if str(passed) + "/" + str(total) not in log_text:
        fail("%s browser_evidence log does not contain %d/%d" % (kind, passed, total))


def validate_package(student_dir, new_build, kind, rehearsal=False):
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
    if rehearsal:
        if meta.get("rehearsal_fixture") is not True:
            fail("%s package is not marked rehearsal_fixture; rehearsal mode only accepts explicit test fixtures" % kind)
        if "REHEARSAL" not in meta_text.upper() or "NOT PRODUCTION" not in meta_text.upper():
            fail("%s rehearsal fixture metadata must clearly say REHEARSAL / NOT PRODUCTION" % kind)
    else:
        low = (meta_text + "\n" + html).lower()
        for marker in FIXTURE_MARKERS:
            if marker in low:
                fail("%s package contains synthetic/rehearsal fixture marker %r; production deployment requires genuine tutorial packages" % (kind, marker))
        if meta.get("rehearsal_fixture"):
            fail("%s package is a rehearsal fixture; production validation rejects it" % kind)
        for key in meta.get("assets", {}) if isinstance(meta.get("assets"), dict) else {}:
            if re.search(r"(?i)(^|/)[^/]*(?:fixture|-test)\.(?:png|jpg|jpeg|webp)$", key):
                fail("%s package has synthetic fixture asset name %r" % (kind, key))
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
    if not isinstance(meta.get("captured_at"), str) or len(meta["captured_at"].strip()) < 4:
        fail("%s TESTED-BUILD.json missing captured_at" % kind)

    assets = meta.get("assets")
    if not isinstance(assets, dict) or len(assets) < 30:
        fail("%s TESTED-BUILD.json assets map is missing or too small" % kind)
    for key in REQUIRED_ASSET_FILES:
        if key not in assets:
            fail("%s TESTED-BUILD.json assets missing %s" % (kind, key))
    image_hashes = set()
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
            image_hashes.add(digest.lower())
    if images < 30:
        fail("%s tutorial assets include only %d screenshots (need >=30)" % (kind, images))

    img_tags = len(re.findall(r"<img\b", html, re.I))
    if img_tags < 30:
        fail("%s tutorial.html has only %d screenshots (need >=30)" % (kind, img_tags))
    refs = re.findall(r'(?:src|href|poster)="([^"#?]+)', html)
    for ref in refs:
        if ref.startswith("tutorial/") and not (student_dir / ref).is_file():
            fail("%s tutorial.html references missing asset %s" % (kind, ref))

    if rehearsal:
        return html, meta

    if len(image_hashes) < max(20, images // 2):
        fail("%s has too few distinct screenshot images (%d unique of %d); synthetic fixture rejected" % (kind, len(image_hashes), images))
    for key in assets:
        if key.startswith("tutorial/img/") and key.lower().endswith(".png"):
            check_png(student_dir / key, kind + " screenshot", 200, 60, 15000, 2000)
    poster = student_dir / "tutorial/video/walkthrough-poster.png"
    check_png(poster, kind + " video poster", 640, 360, 230000, 10000)
    duration, tracks, mdat_payload = parse_mp4(student_dir / "tutorial/video/walkthrough.mp4")
    max_dur = 120.0 if kind == "English" else 240.0
    if duration < 60.0 or duration > max_dur:
        fail("%s walkthrough MP4 duration %.3fs is outside 60..%.0fs" % (kind, duration, max_dur))
    handlers = [t["handler"] for t in tracks]
    if "vide" not in handlers:
        fail("%s walkthrough MP4 missing video stream" % kind)
    if kind == "Mandarin" and "soun" not in handlers:
        fail("Mandarin walkthrough MP4 missing narration audio stream")
    parse_vtt(student_dir / "tutorial/video/walkthrough.vtt", duration, kind)
    unpack_checks(meta, kind)
    validate_browser_evidence(meta, student_dir, kind, new_build)
    return html, meta


def main(argv):
    args = argv[1:]
    rehearsal = False
    if args and args[0] == "--rehearsal-fixture":
        rehearsal = True
        args = args[1:]
    if len(args) < 2:
        print("usage: validate_tutorial.py [--rehearsal-fixture] WEB_ROOT NEW_BUILD")
        return 2
    web_root = pathlib.Path(args[0])
    new_build = args[1]
    try:
        if rehearsal:
            en_html, en_meta = validate_package(web_root / "student", new_build, "English", rehearsal=True)
            for term in REQUIRED_EN:
                if term not in en_html:
                    fail("English rehearsal tutorial missing required section text: " + term)
            m_dir = web_root / "courses/mandarin/student"
            zh_html, zh_meta = validate_package(m_dir, new_build, "Mandarin", rehearsal=True)
            if not re.search(r'<html\b[^>]*\blang=["\']zh-Hans["\']', zh_html, re.I):
                fail("Mandarin tutorial.html is not lang=zh-Hans")
            if zh_meta.get("language") != "zh-Hans":
                fail("Mandarin TESTED-BUILD.json does not declare language zh-Hans")
            narr = zh_meta.get("narration") if isinstance(zh_meta.get("narration"), dict) else (zh_meta.get("classroom_player") or {}).get("narration")
            if not isinstance(narr, dict) or narr.get("voice") != "zh-CN-XiaoxiaoNeural" or narr.get("rate") != "-5%":
                fail("Mandarin TESTED-BUILD.json must declare narration voice zh-CN-XiaoxiaoNeural rate -5%")
            for term in ("班级", "补充", "密码"):
                if term not in zh_html:
                    fail("Mandarin rehearsal tutorial.html missing Simplified-Chinese section term: " + term)
            print("REHEARSAL-ONLY tutorial fixture validated (NOT production evidence): English asset_version=%s; Mandarin asset_version=%s" % (
                en_meta.get("asset_version"), zh_meta.get("asset_version")))
            return 0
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
        narr = zh_meta.get("narration") if isinstance(zh_meta.get("narration"), dict) else (zh_meta.get("classroom_player") or {}).get("narration")
        if not isinstance(narr, dict) or narr.get("voice") != "zh-CN-XiaoxiaoNeural" or narr.get("rate") != "-5%":
            fail("Mandarin TESTED-BUILD.json must declare narration voice zh-CN-XiaoxiaoNeural rate -5%")
        for term in ("班级", "补充", "密码"):
            if term not in zh_html:
                fail("Mandarin tutorial.html missing Simplified-Chinese section term: " + term)
        if "tutorial.html" not in (web_root / "courses/mandarin/student/index.html").read_text(encoding="utf-8", errors="replace"):
            fail("Mandarin edition header is missing the visible tutorial link")
    except AssertionError as e:
        print("STOP: tutorial package invalid: " + str(e))
        return 1
    print("genuine versioned tutorial packages verified (production evidence): English asset_version=%s; Mandarin asset_version=%s" % (
        en_meta.get("asset_version"), zh_meta.get("asset_version")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
