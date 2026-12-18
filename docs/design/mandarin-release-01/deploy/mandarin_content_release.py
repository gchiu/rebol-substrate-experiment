#!/usr/bin/env python3
"""Content-only release tooling for the complete 48-lesson Mandarin edition.

Deploys only the mutable content/metadata/cache-version files of
``/courses/mandarin/`` plus the new audio files. It never edits the runtime,
SQLite database, account code, teacher interface, English course files or root
shared audio manifest. Shared Cantonese recordings remain hard links to the
target web root's ``audio/`` directory; the one verified shared clip absent
from the Pilot-12 root is copied from the committed additions source into the
Mandarin edition only.

Subcommands:
  preflight  validate candidate + target baseline (read-only)
  apply      backup, stage, swap and verify (fail-closed marker)
  rollback   atomically restore the pre-deploy edition from a deployment record
  recover    resolve an incomplete deploy marker (fail-closed)
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import ssl
import urllib.request

RELEASE_ID = "GL-LANGUAGES-MANDARIN-RELEASE-01"
BUILD_ID = "20261218-mandarin-release-01"
MARKER_NAME = "DEPLOY-MANDARIN-INCOMPLETE.json"
ROLLBACK_MARKER_NAME = "ROLLBACK-MANDARIN-INCOMPLETE.json"
LAST_DEPLOY_NAME = "LAST-DEPLOY-mandarin-release-01"
LESSON_BEGINNER = ["mandarin-01-day-01", "mandarin-02-day-01", "mandarin-03-day-01", "mandarin-04-day-01"]
NARRATION_VOICE = "zh-CN-XiaoxiaoNeural"
INSTRUCTION_RATE = "-5%"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def write_json(path, obj):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def atomic_write_json(path, obj):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".mandarin-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def atomic_copy_file(src, dst, mode=0o644):
    src, dst = pathlib.Path(src), pathlib.Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".mandarin-copy-", dir=str(dst.parent))
    try:
        with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def walk_files(root):
    root = pathlib.Path(root)
    out = {}
    if not root.is_dir():
        return out
    for base, dirs, files in os.walk(root, followlinks=False):
        b = pathlib.Path(base)
        for name in files:
            p = b / name
            rel = p.relative_to(root).as_posix()
            out[rel] = p
    return out


def fail(msg):
    raise SystemExit("STOP: " + msg)


def run_isolation(repo, command, root, compare=None):
    tool = repo / "scripts/glon_mutable_isolation.py"
    if not tool.is_file():
        fail("missing mutable isolation tool: " + str(tool))
    args = [sys.executable, str(tool), command, str(root)]
    if compare:
        args += ["--compare", str(compare)]
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        res = json.loads(p.stdout or "{}")
    except Exception:
        res = {}
    if p.returncode != 0 or res.get("problems"):
        fail("mutable isolation check failed: " + (p.stderr or p.stdout)[-500:])
    return res


# --------------------------------------------------------------------------
# Candidate / baseline validation
# --------------------------------------------------------------------------

def verify_candidate_sums(candidate):
    sums = candidate / "SHA256SUMS"
    if not sums.is_file():
        fail("candidate SHA256SUMS missing")
    rows = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, rel = line.split("  ", 1)
        if rel in rows:
            fail("duplicate SHA256SUMS entry: " + rel)
        rows[rel] = h
    actual = {p.relative_to(candidate).as_posix(): p for p in candidate.rglob("*") if p.is_file()}
    expected_keys = set(actual) - {"SHA256SUMS"}
    if set(rows) != expected_keys:
        fail("candidate SHA256SUMS file list mismatch: missing=%s extra=%s" %
             (sorted(expected_keys - set(rows))[:5], sorted(set(rows) - expected_keys)[:5]))
    for rel, h in rows.items():
        if sha256(actual[rel]) != h:
            fail("candidate SHA256SUMS mismatch: " + rel)
    return {rel: rows[rel] for rel in sorted(rows)}


def add_text_markers(text, old_build, new_build, rel):
    if rel == "version.js":
        old = f'window.__GLON_BUILD__ = "{old_build}";'
        new = f'window.__GLON_BUILD__ = "{new_build}";'
        if text.count(old) != 1:
            fail(f"{rel}: expected exactly one build marker")
        return text.replace(old, new, 1)
    if rel == "sw.js":
        old = f'const VERSION = "{old_build}";'
        new = f'const VERSION = "{new_build}";'
        if text.count(old) != 1:
            fail(f"{rel}: expected exactly one sw VERSION marker")
        return text.replace(old, new, 1)
    needle = f"?v={old_build}"
    if needle not in text:
        fail(f"{rel}: missing versioned query marker")
    return text.replace(needle, f"?v={new_build}")


def load_additions(repo):
    path = repo / "integrations/glon-languages-card-lessons/mandarin/audio/shared/shared-audio-additions.json"
    if not path.is_file():
        fail("shared audio additions metadata missing: " + str(path))
    data = load_json(path)
    if data.get("schema") != "glon-shared-audio-additions":
        fail("bad shared audio additions schema")
    entries = {}
    files = data.get("files") or {}
    for entry in data.get("entries") or []:
        rid = entry.get("resourceId")
        url = entry.get("url", "")
        name = pathlib.PurePosixPath(url).name
        src = path.parent / name
        if not src.is_file():
            fail("shared addition file missing: " + str(src))
        info = files.get(name) or {}
        if info.get("bytes") is not None and src.stat().st_size != int(info["bytes"]):
            fail("shared addition size mismatch: " + name)
        if info.get("sha256") and sha256(src) != info["sha256"]:
            fail("shared addition sha256 mismatch: " + name)
        entries[url] = {"entry": entry, "path": src}
    return entries


def narration_source_dirs(repo):
    base = repo / "integrations/glon-languages-card-lessons/mandarin"
    return [base / "audio/narration", base / "intermediate/audio/narration"]


def find_narration_source(repo, name, expected_bytes=None):
    hits = []
    for d in narration_source_dirs(repo):
        p = d / name
        if p.is_file():
            hits.append(p)
    if expected_bytes is not None:
        hits = [p for p in hits if p.stat().st_size == int(expected_bytes)]
    return hits


def validate_candidate(repo, candidate, root, baseline):
    sums = verify_candidate_sums(candidate)
    ed = candidate / "web/courses/mandarin"
    if not ed.is_dir():
        fail("candidate edition directory missing")
    files = walk_files(ed)
    # Candidate is content + four cache/build metadata shell files only.
    expected_prefixes = ("bundles/", "narration/", "prompt-roles/")
    fixed = {"deploy-meta.json", "lexicon.json", "audio/manifest.json", "student/curriculum.json",
             "version.js", "sw.js", "preview.html", "student/index.html", "script-map.json"}
    unexpected = []
    for rel in files:
        if rel in fixed or rel.startswith(expected_prefixes):
            continue
        unexpected.append(rel)
    if unexpected:
        fail("candidate contains unexpected shell/asset files: " + ", ".join(sorted(unexpected)[:8]))
    if list((ed / "audio").glob("*")) != [ed / "audio/manifest.json"]:
        fail("candidate audio/ must contain only manifest.json")
    root_script_map = root / "web/script-map.json"
    if not root_script_map.is_file():
        fail("target root script-map.json missing")
    root_script_info = baseline.get("rootScriptMap") or {}
    if not root_script_info or sha256(root_script_map) != root_script_info.get("sha256"):
        fail("target root script-map.json differs from accepted baseline")
    if "script-map.json" not in files:
        fail("candidate script-map.json missing")
    cand_script_map = files["script-map.json"]
    if cand_script_map.stat().st_size != int(root_script_info.get("bytes", -1)) or sha256(cand_script_map) != root_script_info.get("sha256"):
        fail("candidate script-map.json differs from accepted root script-map.json")

    meta = load_json(ed / "deploy-meta.json")
    if meta.get("build") != BUILD_ID or meta.get("release") != RELEASE_ID:
        fail("candidate deploy-meta build/release mismatch")
    if meta.get("courseId") != "yue-for-mandarin-01" or meta.get("editionPath") != "/courses/mandarin/":
        fail("candidate deploy-meta courseId/editionPath mismatch")
    lessons = meta.get("lessons") or []
    ids = [x.get("id") for x in lessons]
    if len(lessons) != 48 or len(set(ids)) != 48:
        fail("candidate deploy-meta must have 48 unique lessons")
    if ids[:4] != LESSON_BEGINNER:
        fail("candidate deploy-meta beginner lesson order/ids changed")
    intermediate = [x for x in ids if x.startswith("mandarin-intermediate-")]
    if len(intermediate) != 44:
        fail("candidate deploy-meta must have 44 intermediate lessons")
    if sum(int(x.get("cards", 0)) for x in lessons) != 1862:
        fail("candidate deploy-meta card total is not 1862")
    if sum(int(x.get("targetExpressions", 0)) for x in lessons) != 404:
        fail("candidate deploy-meta target total is not 404")
    if meta.get("targetExpressions") != 404:
        fail("candidate deploy-meta targetExpressions is not 404")
    nar = meta.get("narration") or {}
    expected_nar = {
        "instructionVoice": NARRATION_VOICE, "instructionRate": INSTRUCTION_RATE,
        "instructionFormat": "audio-24khz-48kbitrate-mono-mp3",
        "instructionLang": "zh", "targetLang": "yue", "lessonCount": 48,
        "cardsWithNarration": 1862, "totalSegments": 3977, "mandarinSegments": 2995,
        "mandarinUniqueClips": 1335, "cantoneseSegments": 982,
        "cantoneseUniqueClips": 702, "mandarinBytes": 54719568,
    }
    for k, v in expected_nar.items():
        if nar.get(k) != v:
            fail(f"candidate narration.{k}={nar.get(k)!r}, expected {v!r}")

    cur = load_json(ed / "student/curriculum.json")
    if cur.get("course", {}).get("id") != "yue-for-mandarin-01":
        fail("candidate curriculum course id changed")
    main_units = cur.get("mainUnits") or []
    if [m.get("id") for m in main_units] != ["main-1", "main-2"]:
        fail("candidate curriculum mainUnits changed")
    units = cur.get("units") or []
    if len(units) != 7 or cur.get("preview", {}).get("lessons") != 48:
        fail("candidate curriculum unit/lesson count mismatch")
    if cur.get("preview", {}).get("targetExpressions") != 404:
        fail("candidate curriculum target total mismatch")
    unit_ids = {u.get("id"): u for u in units}
    if [l.get("id") for l in unit_ids.get("unit-1", {}).get("lessons", [])] != LESSON_BEGINNER:
        fail("candidate curriculum unit-1 beginner lessons changed")
    total_ids = []
    for u in units:
        total_ids.extend(l.get("id") for l in u.get("lessons", []))
    if sorted(total_ids) != sorted(ids):
        fail("candidate curriculum lesson ids differ from deploy-meta")
    for ch in range(25, 31):
        uid = f"unit-fsi-original-{ch}"
        if uid not in unit_ids:
            fail("candidate curriculum missing " + uid)
        if not all(l.get("id", "").startswith(f"mandarin-intermediate-{ch}-") for l in unit_ids[uid].get("lessons", [])):
            fail("candidate curriculum chapter mismatch: " + uid)
    if sum(1 for u in units for l in u.get("lessons", []) if l.get("id", "").startswith("mandarin-intermediate-")) != 44:
        fail("candidate curriculum intermediate lesson total is not 44")

    lex = load_json(ed / "lexicon.json")
    if len(lex.get("words") or []) != 920:
        fail("candidate lexicon word count is not 920")

    manifest = load_json(ed / "audio/manifest.json")
    entries = manifest.get("entries") or []
    if len(entries) != 2531:
        fail("candidate manifest entries is not 2531")
    rids = [e.get("resourceId") for e in entries]
    if len(set(rids)) != len(rids):
        fail("candidate manifest resourceIds not unique")
    narration = [e for e in entries if str(e.get("resourceId", "")).startswith("nar-zh-")]
    shared = [e for e in entries if not str(e.get("resourceId", "")).startswith("nar-zh-")]
    if len(narration) != 1335 or len(shared) != 1196:
        fail("candidate manifest split is not 1196 shared + 1335 narration")
    if int(manifest.get("narration", {}).get("mandarinUniqueClips", 0) or 0) != 1335:
        fail("candidate manifest narration summary mismatch")
    for e in narration:
        rid = e["resourceId"]
        name = rid + ".mp3"
        if e.get("voice") != NARRATION_VOICE or e.get("rate") != INSTRUCTION_RATE or e.get("lang") != "zh":
            fail("candidate narration provenance mismatch: " + rid)
        if e.get("url") != "audio/" + name:
            fail("candidate narration URL mismatch: " + rid)
        if not find_narration_source(repo, name, e.get("bytes")):
            fail("candidate narration source missing/wrong size: " + rid)
    additions = load_additions(repo)
    root_audio = root / "web/audio"
    root_manifest = load_json(root / "web/audio/manifest.json")
    root_by_rid = {e.get("resourceId"): e for e in root_manifest.get("entries") or []}
    missing_shared = []
    for e in shared:
        rid = e["resourceId"]
        name = pathlib.PurePosixPath(e["url"]).name
        if not str(e.get("voice", "")).startswith("zh-HK-"):
            fail("candidate shared audio voice is not Cantonese: " + rid)
        root_src = root_audio / name
        if rid in root_by_rid:
            # Shared Cantonese audio is immutable: existing root recordings and
            # their manifest entries must not be rewritten or redescribed. A
            # future replacement must install a new file/inode (and new name or
            # atomically updated root metadata) so existing hard links keep the
            # old bytes.
            if root_by_rid[rid] != e:
                fail("shared Cantonese audio is immutable: manifest entry changed for %s; "
                     "replacement requires a new file/resource id and inode" % rid)
            if not root_src.is_file():
                fail("root shared audio missing for manifest entry: " + name)
            if e.get("bytes") is not None and root_src.stat().st_size != int(e["bytes"]):
                fail("candidate shared audio size differs from root: " + name)
        else:
            if root_src.is_file():
                fail("shared Cantonese audio is immutable: replacement must use a new file/inode, "
                     "not an existing root file: " + name)
            missing_shared.append(e["url"])
            if e["url"] not in additions:
                fail("candidate shared audio missing from root and additions: " + e["url"])
            if additions[e["url"]]["entry"] != e:
                fail("candidate shared audio entry differs from additions metadata: " + rid)
    expected_missing = [u for u in baseline.get("rootSharedAudioMissing") or []]
    if sorted(missing_shared) != sorted(expected_missing):
        fail("candidate shared audio root-missing set changed: " + repr(missing_shared))

    for lid in LESSON_BEGINNER:
        for rel in (f"bundles/{lid}.glon", f"narration/{lid}.json", f"prompt-roles/{lid}.json"):
            if rel not in files or rel not in baseline.get("files", {}):
                fail("baseline/candidate missing beginner file: " + rel)
            if sha256(files[rel]) != baseline["files"][rel]["sha256"]:
                fail("beginner lesson file changed from accepted baseline: " + rel)
    bundle_names = sorted(p.name for p in (ed / "bundles").glob("*.glon"))
    if len(bundle_names) != 48:
        fail("candidate bundle count is not 48")
    if sorted(p[:-len(".glon")] for p in bundle_names) != sorted(ids):
        fail("candidate bundle ids differ from deploy-meta lessons")
    for prefix in ("narration/", "prompt-roles/"):
        names = sorted(rel[len(prefix):] for rel in files if rel.startswith(prefix))
        if len(names) != 48 or names != sorted(lid + ".json" for lid in ids):
            fail("candidate " + prefix + " files differ from deploy-meta lessons")
    # Existing 253 manifest entries must be unchanged objects.
    live_manifest = load_json(root / "web/courses/mandarin/audio/manifest.json")
    cand_by_rid = {e["resourceId"]: e for e in entries}
    for old in live_manifest.get("entries") or []:
        if cand_by_rid.get(old.get("resourceId")) != old:
            fail("existing manifest entry changed: " + str(old.get("resourceId")))
    return {
        "files": files,
        "sums": sums,
        "meta": meta,
        "curriculum": cur,
        "lexiconWords": len(lex.get("words") or []),
        "manifest": manifest,
        "entries": entries,
        "sharedEntries": shared,
        "narrationEntries": narration,
        "sharedMissing": sorted(missing_shared),
        "additions": additions,
    }


def validate_baseline_tree(edition, baseline):
    files = walk_files(edition)
    expected = baseline.get("files") or {}
    if set(files) != set(expected):
        fail("target edition file set differs from baseline: missing=%s extra=%s" %
             (sorted(set(expected) - set(files))[:5], sorted(set(files) - set(expected))[:5]))
    for rel, info in expected.items():
        p = files[rel]
        if p.stat().st_size != int(info["bytes"]):
            fail("target baseline size mismatch: " + rel)
        if sha256(p) != info["sha256"]:
            fail("target baseline hash mismatch: " + rel)
    return len(files)


def preflight(repo, candidate, root, baseline_path):
    root = pathlib.Path(root).resolve()
    repo = pathlib.Path(repo).resolve()
    candidate = pathlib.Path(candidate).resolve()
    baseline_path = pathlib.Path(baseline_path).resolve()
    baseline = load_json(baseline_path)
    web = root / "web"
    edition = web / "courses/mandarin"
    if not web.is_dir() or not edition.is_dir():
        fail("target web root or Mandarin edition missing: " + str(edition))
    if (root / MARKER_NAME).exists():
        fail("incomplete Mandarin deploy marker exists; run recover first")
    if (root / ROLLBACK_MARKER_NAME).exists():
        fail("incomplete Mandarin rollback marker exists; run recover first")
    root_version = (web / "version.js").read_text(encoding="utf-8")
    if f'__GLON_BUILD__ = "{baseline["rootBuild"]}"' not in root_version:
        fail("target root version.js is not the expected Pilot-12 build")
    baseline_count = validate_baseline_tree(edition, baseline)
    cand = validate_candidate(repo, candidate, root, baseline)

    # Candidate shell metadata must be exactly the live shell with only the
    # edition build id bumped in the four allowlisted cache/build files.
    old_build = baseline["editionBuild"]
    for rel in ("version.js", "sw.js", "preview.html", "student/index.html"):
        live_text = (edition / rel).read_text(encoding="utf-8")
        expected = add_text_markers(live_text, old_build, BUILD_ID, rel)
        candidate_text = (cand["files"][rel]).read_text(encoding="utf-8")
        if candidate_text != expected:
            fail("candidate shell metadata differs beyond build id: " + rel)
    # The root shared audio clip must remain absent in the English root during
    # this content-only release (it is installed inside the edition only).
    for rel in baseline.get("rootSharedAudioMissing") or []:
        if (web / rel).exists():
            fail("target root audio already contains unexpected release clip: " + rel)
    root_manifest = load_json(web / "audio/manifest.json")
    root_rids = {e.get("resourceId") for e in root_manifest.get("entries") or []}
    for e in cand["sharedEntries"]:
        if e["url"] in cand["sharedMissing"] and e["resourceId"] in root_rids:
            fail("target root audio manifest unexpectedly already contains addition: " + e["resourceId"])
    summary = {
        "mode": "preflight",
        "root": str(root),
        "candidate": str(candidate),
        "build": BUILD_ID,
        "release": RELEASE_ID,
        "baseline": str(baseline_path),
        "baselineFiles": baseline_count,
        "candidateFiles": len(cand["files"]),
        "lessons": len(cand["meta"]["lessons"]),
        "cards": sum(int(x["cards"]) for x in cand["meta"]["lessons"]),
        "lexiconWords": cand["lexiconWords"],
        "manifestEntries": len(cand["entries"]),
        "sharedAudioEntries": len(cand["sharedEntries"]),
        "narrationEntries": len(cand["narrationEntries"]),
        "sharedAudioAdditions": cand["sharedMissing"],
        "candidateRoot": str(candidate),
    }
    return summary, cand, baseline


# --------------------------------------------------------------------------
# Apply / rollback / recovery
# --------------------------------------------------------------------------

def protected_hashes(web):
    rels = [
        "version.js", "sw.js", "audio/manifest.json", "lexicon.json", "host.js", "style.css",
        "script-map.json",
        "student/app.js", "student/cloud.js", "student/index.html", "student/style.css",
        "student/learner.js", "student/scheduler.js", "student/scheduler.glon",
        "classroom/progress.html", "classroom/teacher.html",
    ]
    out = {}
    for rel in rels:
        p = web / rel
        if p.is_file():
            out[rel] = sha256(p)
    # Preserve all top-level non-Mandarin course lesson bundles as well.
    for base in ("bundles", "narration", "prompt-roles"):
        d = web / base
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file():
                    out[p.relative_to(web).as_posix()] = sha256(p)
    return out


def copy_tree_hardlink(src, dst):
    dst = pathlib.Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(["cp", "-al", str(src), str(dst)], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        fail("cp -al failed: " + p.stdout[-500:])


def staging_paths(root, ts):
    web = root / "web"
    return {
        "stage": web / "courses" / (".mandarin-stage-" + ts),
        "old_temp": web / "courses" / (".mandarin-pre-" + ts),
        "backup": root / "backups" / ("mandarin-release-01-pre-" + ts),
        "backup_files": root / "backups" / ("mandarin-release-01-pre-" + ts) / "files",
    }


def shared_audio_fingerprint(web_root, manifest):
    """Read-only fingerprint of root shared Cantonese recordings (name, inode,
    size, mtime, SHA-256). Used to prove release operations never rewrite or
    replace shared audio in place; future replacements must use a new file or
    inode."""
    root_audio = pathlib.Path(web_root) / "audio"
    out = {}
    for e in manifest.get("entries") or []:
        if str(e.get("resourceId", "")).startswith("nar-zh-"):
            continue
        name = pathlib.PurePosixPath(e["url"]).name
        p = root_audio / name
        if p.is_file():
            st = p.stat()
            out[name] = {"bytes": st.st_size, "dev": st.st_dev, "ino": st.st_ino,
                         "mtime_ns": st.st_mtime_ns, "sha256": sha256(p)}
        else:
            out[name] = None
    return out


def edition_is_baseline(edition, baseline):
    edition = pathlib.Path(edition)
    if not edition.is_dir():
        return False
    files = walk_files(edition)
    expected = baseline.get("files") or {}
    if set(files) != set(expected):
        return False
    for rel, info in expected.items():
        try:
            p = files[rel]
            if p.stat().st_size != int(info["bytes"]) or sha256(p) != info["sha256"]:
                return False
        except OSError:
            return False
    return True


def reset_path(path):
    path = pathlib.Path(path)
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def candidate_for_recovery(marker, record, repo):
    for source in (marker, record):
        if source and source.get("candidate"):
            p = pathlib.Path(source["candidate"])
            if p.is_dir():
                return p
    return pathlib.Path(repo) / "docs/design/mandarin-release-01" / "candidate"


def verify_release_installed(edition, repo, root, baseline, candidate):
    edition = pathlib.Path(edition)
    if not edition.is_dir():
        fail("live Mandarin edition directory is missing")
    candidate = pathlib.Path(candidate)
    if not candidate.is_dir():
        fail("candidate path unavailable during recovery: " + str(candidate))
    cand = validate_candidate(repo, candidate, root, baseline)
    verify_installed_edition(edition, cand, baseline)
    return cand


def verify_installed_edition(ed, cand, baseline):
    """Strong installed-tree verification with targeted audio checks."""
    files = walk_files(ed)
    for rel, info in cand["sums"].items():
        prefix = "web/courses/mandarin/"
        if not rel.startswith(prefix):
            fail("unexpected candidate SHA path: " + rel)
        erel = rel[len(prefix):]
        p = ed / erel
        if not p.is_file():
            fail("installed candidate file missing: " + erel)
        if sha256(p) != info:
            fail("installed candidate hash mismatch: " + erel)
    manifest = cand["manifest"]
    expected_audio = {"manifest.json"}
    for e in manifest["entries"]:
        name = pathlib.PurePosixPath(e["url"]).name
        expected_audio.add(name)
    actual_audio = {p.name for p in (ed / "audio").iterdir() if p.is_file()}
    if actual_audio != expected_audio:
        fail("installed audio file set mismatch: missing=%s extra=%s" %
             (sorted(expected_audio - actual_audio)[:5], sorted(actual_audio - expected_audio)[:5]))
    root_audio = ed.parent.parent / "audio"  # web/audio
    for e in manifest["entries"]:
        name = pathlib.PurePosixPath(e["url"]).name
        p = ed / "audio" / name
        if not p.is_file():
            fail("installed audio missing: " + name)
        if e.get("bytes") is not None and p.stat().st_size != int(e["bytes"]):
            fail("installed audio size mismatch: " + name)
        if not str(e.get("resourceId", "")).startswith("nar-zh-"):
            root_p = root_audio / name
            if root_p.is_file():
                if p.stat().st_ino != root_p.stat().st_ino or p.stat().st_dev != root_p.stat().st_dev:
                    fail("shared audio is not hardlinked to root audio: " + name)
            else:
                # The one clip absent from root must carry the additions file hash.
                add = cand["additions"].get(e["url"])
                if not add or sha256(p) != sha256(add["path"]):
                    fail("edition-only shared audio hash mismatch: " + name)
    # Existing beginner lesson content remains byte-identical to baseline.
    for lid in LESSON_BEGINNER:
        for rel in (f"bundles/{lid}.glon", f"narration/{lid}.json", f"prompt-roles/{lid}.json"):
            if rel not in files or rel not in baseline["files"]:
                fail("beginner file missing after install: " + rel)
            if sha256(files[rel]) != baseline["files"][rel]["sha256"]:
                fail("beginner file changed after install: " + rel)
    # Unchanged shell/tutorial files remain byte-identical to baseline except
    # the four allowlisted build metadata files and content replaced from candidate.
    cand_rels = {rel[len("web/courses/mandarin/"):] for rel in cand["sums"]}
    changed_allowed = {"version.js", "sw.js", "preview.html", "student/index.html"}
    for rel, info in baseline["files"].items():
        if rel.startswith("audio/") or rel in cand_rels or rel in changed_allowed:
            continue
        p = ed / rel
        if not p.is_file() or sha256(p) != info["sha256"]:
            fail("unchanged baseline file modified: " + rel)
    return len(files)


def apply(repo, candidate, root, baseline_path, ts):
    repo = pathlib.Path(repo).resolve()
    root = pathlib.Path(root).resolve()
    candidate = pathlib.Path(candidate).resolve()
    baseline_path = pathlib.Path(baseline_path).resolve()
    summary, cand, baseline = preflight(repo, candidate, root, baseline_path)
    if not ts or "/" in ts or ts in (".", ".."):
        fail("invalid timestamp")
    web = root / "web"
    edition = web / "courses/mandarin"
    paths = staging_paths(root, ts)
    backup, backup_files = paths["backup"], paths["backup_files"]
    stage, old_temp = paths["stage"], paths["old_temp"]
    marker = root / MARKER_NAME
    for p in (backup, stage, old_temp):
        if p.exists():
            fail("deployment path already exists: " + str(p))
    os.umask(0o022)
    protected_before = protected_hashes(web)
    shared_before = shared_audio_fingerprint(web, cand["manifest"])
    live_files = walk_files(edition)
    cand_ed = candidate / "web/courses/mandarin"
    cand_rels = sorted(rel[len("web/courses/mandarin/"):] for rel in cand["sums"])
    replaced = sorted(rel for rel in cand_rels if rel in live_files)
    added = sorted(rel for rel in cand_rels if rel not in live_files)
    old_audio_names = sorted(p.name for p in (edition / "audio").iterdir() if p.is_file() and p.name != "manifest.json")
    new_audio_names = sorted(pathlib.PurePosixPath(e["url"]).name for e in cand["entries"])
    added_audio = sorted(set(new_audio_names) - set(old_audio_names))

    # Backup overwritten files and record before any live change.
    backup.mkdir(parents=True, mode=0o700)
    for rel in replaced:
        atomic_copy_file(edition / rel, backup_files / rel, mode=0o644)
    shutil.copyfile(baseline_path, backup / "baseline.json")
    os.chmod(backup / "baseline.json", 0o600)
    backup_rows = []
    for rel in replaced:
        backup_rows.append(f"{sha256(backup_files / rel)}  {rel}\n")
    (backup / "SHA256SUMS").write_text("".join(backup_rows), encoding="utf-8")
    os.chmod(backup / "SHA256SUMS", 0o600)
    record = {
        "schema": "glon-mandarin-content-release-record",
        "release": RELEASE_ID,
        "build": BUILD_ID,
        "previousBuild": baseline["editionBuild"],
        "ts": ts,
        "backupDir": str(backup),
        "replacedFiles": replaced,
        "addedFiles": added,
        "addedAudioFiles": added_audio,
        "oldAudioFiles": old_audio_names,
        "installedCandidateHashes": {rel: cand["sums"]["web/courses/mandarin/" + rel] for rel in cand_rels},
        "installedManifestEntries": len(cand["entries"]),
        "protectedHashesBefore": protected_before,
        "candidate": str(candidate),
        "status": "prepared",
    }
    write_json(backup / "record.json", record)
    os.chmod(backup / "record.json", 0o600)
    marker_base = {
        "type": "mandarin-content-deploy", "ts": ts,
        "build": BUILD_ID, "release": RELEASE_ID, "backupDir": str(backup),
        "stage": str(stage), "oldTemp": str(old_temp), "root": str(root),
        "candidate": str(candidate),
    }
    atomic_write_json(marker, dict(marker_base, state="staging"))

    try:
        copy_tree_hardlink(edition, stage)
        run_isolation(repo, "ensure", stage, compare=edition)
        # Replace all content metadata/bundles/sidecars/prompt-roles/file shell metadata.
        for child in (stage / "bundles").iterdir():
            if child.name == "cards":
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
        for dname in ("narration", "prompt-roles"):
            d = stage / dname
            if d.exists():
                shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)
        for rel in cand_rels:
            atomic_copy_file(cand_ed / rel, stage / rel, mode=0o644)
        # Install audio: reuse existing beginner files in staging if bytes match;
        # copy new Mandarin narration; hardlink shared Cantonese from root;
        # copy the one verified clip absent from root into edition only.
        audio_dir = stage / "audio"
        reused = 0
        narration_copied = 0
        shared_links = 0
        clip_copies = 0
        for e in cand["entries"]:
            rid = e["resourceId"]
            name = pathlib.PurePosixPath(e["url"]).name
            dst = audio_dir / name
            if str(rid).startswith("nar-zh-"):
                src_hits = find_narration_source(repo, name, e.get("bytes"))
                if not src_hits:
                    fail("narration source missing/wrong size: " + name)
                src = src_hits[0]
                if dst.is_file() and dst.stat().st_size == src.stat().st_size and sha256(dst) == sha256(src):
                    reused += 1
                    continue
                atomic_copy_file(src, dst, mode=0o644)
                narration_copied += 1
            else:
                root_src = web / "audio" / name
                if root_src.is_file():
                    if dst.exists() or dst.is_symlink():
                        if dst.is_file() and dst.stat().st_ino == root_src.stat().st_ino and dst.stat().st_dev == root_src.stat().st_dev:
                            shared_links += 1
                            continue
                        dst.unlink()
                    os.link(root_src, dst)
                    shared_links += 1
                else:
                    add = cand["additions"].get(e["url"])
                    if not add:
                        fail("shared audio source missing: " + name)
                    src = add["path"]
                    if dst.is_file() and dst.stat().st_size == src.stat().st_size and sha256(dst) == sha256(src):
                        clip_copies += 1
                        continue
                    atomic_copy_file(src, dst, mode=0o644)
                    clip_copies += 1
        # Remove any unexpected stale audio files in staging.
        allowed_audio = {"manifest.json"} | {pathlib.PurePosixPath(e["url"]).name for e in cand["entries"]}
        for p in list(audio_dir.iterdir()):
            if p.name not in allowed_audio and (p.is_file() or p.is_symlink()):
                p.unlink()
        verify_installed_edition(stage, cand, baseline)
        run_isolation(repo, "check", stage, compare=edition)
        summary.update({
            "replacedFiles": len(replaced), "addedFiles": len(added),
            "addedAudioFiles": len(added_audio),
            "audioReused": reused, "narrationCopied": narration_copied,
            "sharedAudioHardlinks": shared_links, "editionOnlyAudioCopies": clip_copies,
            "sharedAudioRootUnchanged": True, "backupDir": str(backup),
        })
        atomic_write_json(marker, dict(marker_base, state="staged"))
        # Write the swapping marker before the first rename so a kill between
        # the two renames is recoverable from the old tree.
        atomic_write_json(marker, dict(marker_base, state="swapping"))
        # Atomic directory swap: live -> old temp, staged -> live.
        os.rename(edition, old_temp)
        try:
            os.rename(stage, edition)
        except Exception:
            os.rename(old_temp, edition)
            raise
        atomic_write_json(marker, dict(marker_base, state="swapped"))
        # Verify installed live tree and protected English/app files.
        try:
            verify_installed_edition(edition, cand, baseline)
            if protected_hashes(web) != protected_before:
                fail("protected English/root web files changed during content install")
            if shared_audio_fingerprint(web, cand["manifest"]) != shared_before:
                fail("shared Cantonese audio root files changed or were rewritten during content install")
            run_isolation(repo, "check", web)
            if (web / "audio/fsi25c-s-7eb64cceb6.wav").exists():
                fail("edition-only clip leaked into root audio")
        except Exception:
            # Restore the original live tree before surfacing the failure.
            if old_temp.exists():
                broken = web / "courses" / (".mandarin-broken-" + ts)
                if edition.exists():
                    os.rename(edition, broken)
                os.rename(old_temp, edition)
                if broken.exists():
                    shutil.rmtree(broken, ignore_errors=True)
                if marker.exists():
                    marker.unlink()
            raise
        atomic_write_json(marker, dict(marker_base, state="verified"))
        # Success: remove old tree (all old mutable blocks are backed up; old
        # audio inodes remain in the new tree via the cp -al staging links).
        shutil.rmtree(old_temp, ignore_errors=True)
        record["status"] = "deployed"
        record["summary"] = summary
        record["protectedHashesAfter"] = protected_hashes(web)
        write_json(backup / "record.json", record)
        os.chmod(backup / "record.json", 0o600)
        (root / LAST_DEPLOY_NAME).write_text(ts + "\n", encoding="utf-8")
        atomic_write_json(root / "LAST-DEPLOY-mandarin-meta.json", {
            "ts": ts, "release": RELEASE_ID, "build": BUILD_ID,
            "backup": backup.name, "lessons": summary["lessons"],
        })
        marker.unlink()
        return summary
    except Exception:
        # If staging failed before swap, live is untouched; leave marker only
        # when live swap state is ambiguous; recover cleans it. For pre-swap
        # errors clean staging and marker here.
        if marker.exists():
            try:
                m = load_json(marker)
            except Exception:
                m = {}
            if m.get("state") in ("staging", "staged") and edition.is_dir() and not old_temp.exists():
                if stage.exists():
                    shutil.rmtree(stage, ignore_errors=True)
                marker.unlink()
        raise


def verify_live_matches_candidate(ed, cand, baseline):
    return verify_installed_edition(ed, cand, baseline)


def rollback(repo, root, record_path, ts):
    repo = pathlib.Path(repo).resolve()
    root = pathlib.Path(root).resolve()
    record_path = pathlib.Path(record_path).resolve()
    if not record_path.is_file():
        fail("deployment record missing: " + str(record_path))
    record = load_json(record_path)
    backup = pathlib.Path(record["backupDir"])
    baseline = load_json(backup / "baseline.json")
    baseline_path = backup / "baseline.json"
    web = root / "web"
    edition = web / "courses/mandarin"
    marker = root / ROLLBACK_MARKER_NAME
    if (root / MARKER_NAME).exists():
        fail("incomplete deploy marker exists; recover first")
    if marker.exists():
        fail("incomplete rollback marker exists; recover first")
    # Verify current live edition is the deployed release before changing it.
    installed = record.get("installedCandidateHashes") or {}
    for rel, expected in installed.items():
        p = edition / rel
        if not p.is_file() or sha256(p) != expected:
            fail("current live edition does not match deployed release file: " + rel)
    shared_manifest = load_json(edition / "audio/manifest.json")
    shared_before = shared_audio_fingerprint(web, shared_manifest)
    # Verify backup files against backup SHA256SUMS.
    for line in (backup / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, rel = line.split("  ", 1)
        p = backup / "files" / rel
        if not p.is_file() or sha256(p) != h:
            fail("backup file missing/corrupt: " + rel)
    paths = staging_paths(root, ts)
    stage = paths["stage"]
    old_temp = paths["old_temp"]
    for p in (stage, old_temp):
        if p.exists():
            fail("rollback path already exists: " + str(p))
    if not ts or "/" in ts or ts in (".", ".."):
        fail("invalid timestamp")
    rollback_base = {
        "type": "mandarin-content-rollback", "ts": ts,
        "root": str(root), "backupDir": str(backup), "stage": str(stage),
        "oldTemp": str(old_temp), "build": record["build"],
        "record": str(record_path),
        "candidate": str(candidate_for_recovery({}, record, repo)),
    }
    atomic_write_json(marker, dict(rollback_base, state="staging"))
    try:
        copy_tree_hardlink(edition, stage)
        run_isolation(repo, "ensure", stage, compare=edition)
        # Remove files added by the release.
        for rel in record.get("addedFiles") or []:
            p = stage / rel
            if p.exists() or p.is_symlink():
                p.unlink()
        for name in record.get("addedAudioFiles") or []:
            p = stage / "audio" / name
            if p.exists() or p.is_symlink():
                p.unlink()
        # Restore overwritten files from backup (independent copies).
        for rel in record.get("replacedFiles") or []:
            atomic_copy_file(backup / "files" / rel, stage / rel, mode=0o644)
        # Verify restored staging equals baseline exactly.
        if set(walk_files(stage)) != set(baseline["files"]):
            missing = sorted(set(baseline["files"]) - set(walk_files(stage)))[:5]
            extra = sorted(set(walk_files(stage)) - set(baseline["files"]))[:5]
            fail("rollback staging file set differs from baseline: missing=%s extra=%s" % (missing, extra))
        validate_baseline_tree(stage, baseline)
        run_isolation(repo, "check", stage, compare=edition)
        atomic_write_json(marker, dict(rollback_base, state="swapping"))
        os.rename(edition, old_temp)
        try:
            os.rename(stage, edition)
        except Exception:
            os.rename(old_temp, edition)
            raise
        atomic_write_json(marker, dict(rollback_base, state="swapped"))
        validate_baseline_tree(edition, baseline)
        if shared_audio_fingerprint(web, shared_manifest) != shared_before:
            fail("shared Cantonese audio root files changed during rollback")
        run_isolation(repo, "check", web)
        atomic_write_json(marker, dict(rollback_base, state="verified"))
        shutil.rmtree(old_temp, ignore_errors=True)
        marker.unlink()
        (root / "LAST-ROLLBACK-mandarin-release-01").write_text(ts + "\n", encoding="utf-8")
        return {"mode": "rollback", "ts": ts, "restoredBuild": baseline["editionBuild"],
                "removedFiles": len(record.get("addedFiles") or []) + len(record.get("addedAudioFiles") or []),
                "restoredFiles": len(record.get("replacedFiles") or []),
                "baselineFiles": len(baseline["files"])}
    except Exception:
        if marker.exists():
            try:
                m = load_json(marker)
            except Exception:
                m = {}
            if m.get("state") == "staging" and stage.exists() and edition.is_dir():
                shutil.rmtree(stage, ignore_errors=True)
                marker.unlink()
        raise


def _recover_deploy(repo, root, baseline, dm, ts):
    m = load_json(dm)
    web = root / "web"
    edition = web / "courses/mandarin"
    state = m.get("state")
    stage = pathlib.Path(m.get("stage", ""))
    old_temp = pathlib.Path(m.get("oldTemp", ""))
    backup = pathlib.Path(m.get("backupDir", ""))
    record_path = backup / "record.json"
    record = load_json(record_path) if record_path.is_file() else {}
    candidate = candidate_for_recovery(m, record, repo)
    broken = web / "courses" / (".mandarin-broken-" + ts)

    def result(state_name, live, detail=None):
        if not edition.is_dir():
            fail("recovery would report success with a missing Mandarin edition directory")
        out = {"mode": "recover", "changed": True, "state": state_name,
               "live": live, "verified": True}
        if detail:
            out.update(detail)
        return out

    # R-M3: a verified deploy is complete; remove any leftover old tree only
    # after verifying the installed release tree.
    if state == "verified":
        verify_release_installed(edition, repo, root, baseline, candidate)
        reset_path(old_temp)
        reset_path(stage)
        reset_path(broken)
        dm.unlink()
        return result("deploy-completed", "release")

    # R-M1: decide from what exists. If the live beginner edition is intact,
    # clean staging/old leftovers and keep beginner.
    if edition.is_dir() and edition_is_baseline(edition, baseline):
        reset_path(stage)
        reset_path(old_temp)
        reset_path(broken)
        if not edition_is_baseline(edition, baseline):
            fail("recovery cleaned staging but live beginner edition failed verification")
        dm.unlink()
        return result("deploy-staging-cleaned" if state in ("staging", "staged") else "deploy-restored",
                      "beginner")

    # D3/D4/D5: oldTemp is the complete pre-release beginner tree. Restore it
    # whether the edition is absent (D3) or currently the release/mixed tree
    # (D4/D5); validate the old tree and the restored live tree before removing
    # the marker.
    if old_temp.exists():
        if not old_temp.is_dir():
            fail("deploy oldTemp exists but is not a directory")
        validate_baseline_tree(old_temp, baseline)
        if edition.exists() or edition.is_symlink():
            reset_path(broken)
            os.rename(edition, broken)
        try:
            os.rename(old_temp, edition)
            validate_baseline_tree(edition, baseline)
        except Exception:
            if not edition.exists() and broken.exists():
                os.rename(broken, edition)
            raise
        reset_path(stage)
        reset_path(broken)
        if not edition_is_baseline(edition, baseline):
            fail("restored beginner edition failed verification")
        dm.unlink()
        return result("deploy-restored", "beginner")

    # No old tree left: if a complete release is live, verify it and finish.
    if edition.is_dir():
        verify_release_installed(edition, repo, root, baseline, candidate)
        reset_path(stage)
        reset_path(broken)
        dm.unlink()
        return result("deploy-completed", "release")

    fail("deploy recovery cannot find a complete live edition (missing course directory); marker left in place")


def _recover_rollback(repo, root, baseline, rm, ts):
    m = load_json(rm)
    web = root / "web"
    edition = web / "courses/mandarin"
    state = m.get("state")
    stage = pathlib.Path(m.get("stage", ""))
    old_temp = pathlib.Path(m.get("oldTemp", ""))
    backup = pathlib.Path(m.get("backupDir", ""))
    record_path = pathlib.Path(m.get("record", "")) if m.get("record") else backup / "record.json"
    if not record_path.is_file():
        record_path = backup / "record.json"
    record = load_json(record_path) if record_path.is_file() else {}
    candidate = candidate_for_recovery(m, record, repo)
    broken = web / "courses" / (".mandarin-broken-" + ts)

    def result(state_name, live, detail=None):
        if not edition.is_dir():
            fail("recovery would report success with a missing Mandarin edition directory")
        out = {"mode": "recover", "changed": True, "state": state_name,
               "live": live, "verified": True}
        if detail:
            out.update(detail)
        return out

    # R-M2/R4: a rollback that completed its renames has the verified beginner
    # tree live and the release tree in oldTemp (if cleanup was interrupted).
    # Remove oldTemp (never put the release back live), validate beginner, then
    # remove the marker.
    if edition.is_dir() and edition_is_baseline(edition, baseline):
        reset_path(old_temp)
        reset_path(stage)
        reset_path(broken)
        validate_baseline_tree(edition, baseline)
        rm.unlink()
        return result("rollback-completed", "beginner")

    # R-M2/R3: between the two rollback renames the edition is absent, the
    # stage is the verified beginner tree and oldTemp is the old release.
    # Complete the rollback from the stage after validating it, or restore the
    # release if no stage exists.
    if not edition.is_dir():
        if stage.is_dir():
            validate_baseline_tree(stage, baseline)
            os.rename(stage, edition)
            reset_path(old_temp)
            reset_path(broken)
            validate_baseline_tree(edition, baseline)
            rm.unlink()
            return result("rollback-completed", "beginner")
        if old_temp.is_dir():
            os.rename(old_temp, edition)
            verify_release_installed(edition, repo, root, baseline, candidate)
            reset_path(stage)
            reset_path(broken)
            rm.unlink()
            return result("rollback-restored", "release")
        fail("rollback recovery cannot find a complete live edition (missing course directory); marker left in place")

    # R-M2/R1/R2: live is still the installed release (rollback not started or
    # killed while staging/before the swap). Validate the release, drop the
    # rollback stage and marker, and leave the release live.
    try:
        verify_release_installed(edition, repo, root, baseline, candidate)
    except SystemExit as e:
        fail("rollback recovery found a live edition that is neither verified beginner nor verified release: " + str(e))
    reset_path(stage)
    reset_path(old_temp)
    reset_path(broken)
    if not edition.is_dir():
        fail("rollback recovery lost the live edition directory")
    rm.unlink()
    return result("rollback-staging-cleaned", "release")


def recover(repo, root, baseline_path, ts):
    repo = pathlib.Path(repo).resolve()
    root = pathlib.Path(root).resolve()
    baseline = load_json(baseline_path)
    dm = root / MARKER_NAME
    rm = root / ROLLBACK_MARKER_NAME
    if not dm.exists() and not rm.exists():
        print("MANDARIN_CONTENT_RECOVER_NOTHING_TO_DO")
        return {"mode": "recover", "changed": False}
    if dm.exists() and rm.exists():
        fail("both deploy and rollback markers exist; manual inspection required")
    if dm.exists():
        res = _recover_deploy(repo, root, baseline, dm, ts)
    else:
        res = _recover_rollback(repo, root, baseline, rm, ts)
    print("MANDARIN_CONTENT_RECOVER_LIVE: %s verified=%s" % (res["live"], str(res["verified"]).lower()))
    return res


def smoke(repo, root, baseline_path, port, scheme="https"):
    baseline = load_json(baseline_path)
    base = f"{scheme}://127.0.0.1:{port}/courses/mandarin/"
    ctx = ssl._create_unverified_context()

    def get(url, timeout=15):
        req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=timeout) as r:
                return r.status, r.read()
        except Exception as e:
            fail("smoke request failed: " + url + ": " + str(e))

    def get_json(url):
        st, body = get(url)
        if st != 200:
            fail(f"HTTP {st}: {url}")
        return json.loads(body.decode("utf-8"))

    cur = get_json(base + "student/curriculum.json")
    if cur.get("course", {}).get("id") != "yue-for-mandarin-01":
        fail("smoke: curriculum course id")
    if len(cur.get("mainUnits") or []) != 2 or sum(len(u.get("lessons") or []) for u in cur.get("units") or []) != 48:
        fail("smoke: curriculum counts")
    meta = get_json(base + "deploy-meta.json")
    if meta.get("build") != BUILD_ID or meta.get("release") != RELEASE_ID or len(meta.get("lessons") or []) != 48:
        fail("smoke: deploy-meta")
    manifest = get_json(base + "audio/manifest.json")
    if len(manifest.get("entries") or []) != 2531:
        fail("smoke: manifest entries")
    st, ver = get(base + "version.js")
    if st != 200 or BUILD_ID.encode() not in ver:
        fail("smoke: version.js")
    st, sw = get(base + "sw.js")
    if st != 200 or f'const VERSION = "{BUILD_ID}";'.encode() not in sw:
        fail("smoke: sw.js")
    st, idx = get(base + "student/index.html")
    if st != 200 or b'tutorial-access' not in idx or BUILD_ID.encode() not in idx:
        fail("smoke: student/index.html")
    st, tut = get(base + "student/tutorial.html")
    if st != 200 or baseline["editionBuild"].encode() not in tut:
        fail("smoke: preserved Mandarin tutorial")
    # New lesson bundle/narration/audio, existing beginner lesson, and the
    # edition-only shared clip must all be served.
    new_lid = "mandarin-intermediate-26-day-01"
    urls = [
        ("bundles/" + new_lid + ".glon", None),
        ("narration/" + new_lid + ".json", None),
        ("prompt-roles/" + new_lid + ".json", None),
        ("bundles/mandarin-01-day-01.glon", None),
        ("script-map.json", None),
        ("audio/nar-zh-7bcf262572.mp3", 15000),
        ("audio/word-zoi3-gin3.wav", None),
        ("audio/fsi25c-s-7eb64cceb6.wav", 217396),
    ]
    for rel, min_bytes in urls:
        st, body = get(base + rel)
        if st != 200 or not body:
            fail("smoke: missing " + rel)
        if min_bytes is not None and len(body) < min_bytes:
            fail("smoke: short body " + rel)
    smap = get_json(base + "script-map.json")
    if smap.get("schema") != "glon-script-map" or len(smap.get("map") or []) != 30:
        fail("smoke: script-map.json content")
    # Root English build remains Pilot-12.
    root_ctx = ssl._create_unverified_context()
    req = urllib.request.Request(f"{scheme}://127.0.0.1:{port}/version.js", headers={"Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, context=root_ctx, timeout=15) as r:
            root_ver = r.read()
    except Exception as e:
        fail("smoke root version request failed: " + str(e))
    if baseline["rootBuild"].encode() not in root_ver:
        fail("smoke: root English build changed")
    return {"mode": "smoke", "port": port, "lessons": 48, "manifestEntries": 2531}


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preflight")
    p.add_argument("--repo", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--baseline", required=True)
    sm = sub.add_parser("smoke")
    sm.add_argument("--repo", required=True)
    sm.add_argument("--root", required=True)
    sm.add_argument("--baseline", required=True)
    sm.add_argument("--port", type=int, required=True)
    sm.add_argument("--scheme", default="https")
    for name in ("apply", "rollback", "recover"):
        q = sub.add_parser(name)
        q.add_argument("--repo", required=True)
        q.add_argument("--root", required=True)
        q.add_argument("--baseline", required=True) if name in ("apply", "recover") else None
        if name in ("apply",):
            q.add_argument("--candidate", required=True)
        if name in ("apply", "rollback"):
            q.add_argument("--ts", required=True)
        if name == "rollback":
            q.add_argument("--record", required=True)
        if name == "recover":
            q.add_argument("--ts", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "preflight":
        summary, _, _ = preflight(args.repo, args.candidate, args.root, args.baseline)
        print("MANDARIN_CONTENT_PREFLIGHT_OK:", json.dumps(summary, sort_keys=True))
        return 0
    if args.cmd == "apply":
        res = apply(args.repo, args.candidate, args.root, args.baseline, args.ts)
        print("MANDARIN_CONTENT_APPLY_OK:", json.dumps(res, sort_keys=True))
        return 0
    if args.cmd == "smoke":
        res = smoke(args.repo, args.root, args.baseline, args.port, scheme=args.scheme)
        print("MANDARIN_CONTENT_SMOKE_OK:", json.dumps(res, sort_keys=True))
        return 0
    if args.cmd == "rollback":
        res = rollback(args.repo, args.root, args.record, args.ts)
        print("MANDARIN_CONTENT_ROLLBACK_OK:", json.dumps(res, sort_keys=True))
        return 0
    if args.cmd == "recover":
        res = recover(args.repo, args.root, args.baseline, args.ts)
        print("MANDARIN_CONTENT_RECOVER_OK:", json.dumps(res, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
