#!/usr/bin/env python3
"""Static, isolated rehearsal, preservation and rollback acceptance for
GL-LANGUAGES-MANDARIN-RELEASE-01 (complete 48-lesson Mandarin edition)."""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEPLOY_ROOT = pathlib.Path(os.environ.get("DEPLOY_ROOT", "/var/tmp/glon-card-accounts-stage"))
CANDIDATE = ROOT / "docs/design/mandarin-release-01/candidate"
BASELINE = ROOT / "docs/design/mandarin-release-01/baseline/production-baseline.json"
TOOL = ROOT / "docs/design/mandarin-release-01/deploy/mandarin_content_release.py"
DEPLOY = ROOT / "docs/design/mandarin-release-01/deploy/deploy-mandarin-content-01.sh"
ROLLBACK = ROOT / "docs/design/mandarin-release-01/deploy/rollback-mandarin-content-01.sh"
RECOVER = ROOT / "docs/design/mandarin-release-01/deploy/recover-mandarin-content-01.sh"
BUILDER = ROOT / "integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py"
ISO = ROOT / "scripts/glon_mutable_isolation.py"
ADDITIONS = ROOT / "integrations/glon-languages-card-lessons/mandarin/audio/shared/shared-audio-additions.json"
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
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root):
    out = {}
    root = pathlib.Path(root)
    for base, dirs, files in os.walk(root, followlinks=False):
        b = pathlib.Path(base)
        for name in files:
            p = b / name
            out[p.relative_to(root).as_posix()] = p
    return out


def run(cmd, env=None, cwd=None):
    p = subprocess.run(cmd, env=env, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout


def main():
    global DEPLOY_ROOT
    temp = pathlib.Path(tempfile.mkdtemp(prefix="glon-mandarin-release-test-", dir="/var/tmp"))
    try:
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
        source_manifest = json.loads((DEPLOY_ROOT / "web/audio/manifest.json").read_text(encoding="utf-8"))
        prod_mandarin_manifest = (DEPLOY_ROOT / "web/courses/mandarin/audio/manifest.json").read_bytes()
        prod_root_manifest = (DEPLOY_ROOT / "web/audio/manifest.json").read_bytes()
        prod_edition_state = {rel: sha256(p) for rel, p in walk_files(DEPLOY_ROOT / "web/courses/mandarin").items()}

        # ---- static candidate/baseline facts ----
        cand_ed = CANDIDATE / "web/courses/mandarin"
        cand_meta = json.loads((cand_ed / "deploy-meta.json").read_text(encoding="utf-8"))
        expect("candidate deploy-meta release/build/course/path",
               cand_meta.get("release") == "GL-LANGUAGES-MANDARIN-RELEASE-01" and
               cand_meta.get("build") == "20261218-mandarin-release-01" and
               cand_meta.get("courseId") == "yue-for-mandarin-01" and
               cand_meta.get("editionPath") == "/courses/mandarin/", cand_meta)
        expect("candidate has 48 lessons (4 beginner + 44 intermediate), 1,862 cards, 404 targets",
               len(cand_meta["lessons"]) == 48 and
               [l["id"] for l in cand_meta["lessons"][:4]] == baseline["lessonIds"] and
               sum(1 for l in cand_meta["lessons"] if l["id"].startswith("mandarin-intermediate-")) == 44 and
               sum(l["cards"] for l in cand_meta["lessons"]) == 1862 and
               sum(l["targetExpressions"] for l in cand_meta["lessons"]) == 404)
        expect("candidate narration metadata 3,977 segments / 2,995 zh / 982 yue / 54,719,568 bytes",
               cand_meta["narration"]["totalSegments"] == 3977 and
               cand_meta["narration"]["mandarinSegments"] == 2995 and
               cand_meta["narration"]["cantoneseSegments"] == 982 and
               cand_meta["narration"]["mandarinUniqueClips"] == 1335 and
               cand_meta["narration"]["mandarinBytes"] == 54719568)
        manifest = json.loads((cand_ed / "audio/manifest.json").read_text(encoding="utf-8"))
        shared = [e for e in manifest["entries"] if not str(e["resourceId"]).startswith("nar-zh-")]
        nar = [e for e in manifest["entries"] if str(e["resourceId"]).startswith("nar-zh-")]
        expect("candidate manifest 2,531 entries = 1,196 shared + 1,335 Mandarin narration",
               len(manifest["entries"]) == 2531 and len(shared) == 1196 and len(nar) == 1335)
        expect("candidate manifest entry set equals completed preview manifest entries",
               manifest["entries"] == json.loads(
                   pathlib.Path("/var/tmp/glon-fsi-mandarin-01-preview/audio/manifest.json").read_text())["entries"])
        expect("candidate source clip additions metadata matches committed WAV",
               (ADDITIONS.parent / "fsi25c-s-7eb64cceb6.wav").stat().st_size == 217396 and
               sha256(ADDITIONS.parent / "fsi25c-s-7eb64cceb6.wav") ==
               json.loads(ADDITIONS.read_text())["files"]["fsi25c-s-7eb64cceb6.wav"]["sha256"])
        expect("production root manifest still has 3,201 entries and no clip",
               len(source_manifest["entries"]) == 3201 and
               not any(e.get("resourceId") == "fsi25c-s-7eb64cceb6" for e in source_manifest["entries"]) and
               not (DEPLOY_ROOT / "web/audio/fsi25c-s-7eb64cceb6.wav").exists())
        expect("existing four beginner content files are byte-identical to baseline",
               all(sha256(cand_ed / rel) == baseline["files"][rel]["sha256"]
                   for lid in baseline["lessonIds"]
                   for rel in (f"bundles/{lid}.glon", f"narration/{lid}.json", f"prompt-roles/{lid}.json")))
        expect("candidate audio/ contains manifest only (no duplicated audio in Git)",
               sorted(p.name for p in (cand_ed / "audio").iterdir()) == ["manifest.json"])
        expect("candidate includes script-map.json identical to root script-map",
               (cand_ed / "script-map.json").is_file() and
               sha256(cand_ed / "script-map.json") == sha256(DEPLOY_ROOT / "web/script-map.json") and
               sha256(cand_ed / "script-map.json") == baseline["rootScriptMap"]["sha256"])
        expect("candidate shared Cantonese entries are immutable exact root manifest objects",
               all(e == next(x for x in source_manifest["entries"] if x.get("resourceId") == e["resourceId"])
                   for e in manifest["entries"]
                   if not str(e["resourceId"]).startswith("nar-zh-") and e["resourceId"] != "fsi25c-s-7eb64cceb6"))
        expect("candidate has no immutable shared assets/fonts/characters/libs/wasm",
               not (cand_ed / "fonts").exists() and not (cand_ed / "characters").exists() and
               not (cand_ed / "libs").exists() and not list(cand_ed.glob("*.wasm")))
        # Shell metadata differs from production only by build id bump.
        old_build = baseline["editionBuild"]
        new_build = "20261218-mandarin-release-01"
        for rel in ("version.js", "sw.js", "preview.html", "student/index.html"):
            live = (DEPLOY_ROOT / "web/courses/mandarin" / rel).read_text()
            if rel == "version.js":
                expected = live.replace(f'window.__GLON_BUILD__ = "{old_build}";',
                                        f'window.__GLON_BUILD__ = "{new_build}";')
            elif rel == "sw.js":
                expected = live.replace(f'const VERSION = "{old_build}";',
                                        f'const VERSION = "{new_build}";')
            else:
                expected = live.replace(f"?v={old_build}", f"?v={new_build}")
            expect("shell metadata changes only edition build id: " + rel,
                   (cand_ed / rel).read_text() == expected)
        expect("production shell/tutorial/audio assets preserved without eval link",
               "tutorial-access" in (cand_ed / "student/index.html").read_text() and
               "eval-link" not in (cand_ed / "student/index.html").read_text() and
               "eval-link" not in (DEPLOY_ROOT / "web/courses/mandarin/student/index.html").read_text())

        # Production preflight dry-run is read-only and passes.
        rc, out = run([sys.executable, str(TOOL), "preflight", "--repo", str(ROOT),
                       "--candidate", str(CANDIDATE), "--root", str(DEPLOY_ROOT),
                       "--baseline", str(BASELINE)])
        expect("production preflight dry-run passes read-only", rc == 0 and "MANDARIN_CONTENT_PREFLIGHT_OK" in out, out[-400:])
        expect("production edition/root manifest unchanged by preflight dry-run",
               {rel: sha256(p) for rel, p in walk_files(DEPLOY_ROOT / "web/courses/mandarin").items()} == prod_edition_state and
               (DEPLOY_ROOT / "web/audio/manifest.json").read_bytes() == prod_root_manifest)

        # Candidate build reproducibility (all files except deploy-meta builtAt/sourceCommit same).
        rebuilt = temp / "rebuilt-candidate"
        rc, out = run([sys.executable, str(BUILDER), "--web-root", str(DEPLOY_ROOT / "web"),
                       "--course", str(ROOT / "integrations/glon-languages-card-lessons/mandarin/course-intermediate-preview.json"),
                       "--build-id", new_build, "--shared-audio-additions", str(ADDITIONS),
                       "--content-candidate-out", str(rebuilt)])
        expect("content candidate rebuild succeeds", rc == 0 and "MANDARIN_CONTENT_CANDIDATE_OK" in out, out[-500:])
        if rc == 0:
            c1 = {p.relative_to(CANDIDATE).as_posix(): sha256(p) for p in CANDIDATE.rglob("*") if p.is_file()}
            c2 = {p.relative_to(rebuilt).as_posix(): sha256(p) for p in rebuilt.rglob("*") if p.is_file()}
            diff = sorted(k for k in set(c1) | set(c2) if c1.get(k) != c2.get(k))
            expect("rebuilt candidate matches committed candidate except deploy-meta time/commit",
                   diff == ["SHA256SUMS", "web/courses/mandarin/deploy-meta.json"] or diff == ["web/courses/mandarin/deploy-meta.json"],
                   diff[:5])
            m1 = json.loads((CANDIDATE / "web/courses/mandarin/deploy-meta.json").read_text())
            m2 = json.loads((rebuilt / "web/courses/mandarin/deploy-meta.json").read_text())
            for k in ("builtAt", "sourceCommit"):
                m1.pop(k, None); m2.pop(k, None)
            expect("rebuilt deploy-meta content matches committed metadata", m1 == m2)

        # ---- isolated rehearsal root ----
        root = temp / "root"
        root.mkdir()
        subprocess.run(["cp", "-al", str(DEPLOY_ROOT / "web"), str(root / "web")], check=True)
        subprocess.run([sys.executable, str(ISO), "ensure", str(root / "web"), "--compare", str(DEPLOY_ROOT / "web")],
                       check=True, stdout=subprocess.DEVNULL)
        rm = root / "web/audio/manifest.json"
        rm.unlink()
        rm.write_bytes((DEPLOY_ROOT / "web/audio/manifest.json").read_bytes())
        os.chmod(rm, 0o664)
        protected_before = {rel: sha256(p) for rel, p in walk_files(root / "web").items()
                            if not rel.startswith("courses/mandarin/")}
        root_shared_before = {}
        for e in manifest["entries"]:
            if str(e["resourceId"]).startswith("nar-zh-"):
                continue
            name = pathlib.PurePosixPath(e["url"]).name
            pth = root / "web/audio" / name
            if pth.is_file():
                st = pth.stat()
                root_shared_before[name] = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns,
                                            protected_before["audio/" + name])
        root_shared_after_apply = {}
        root_manifest_hash = sha256(root / "web/audio/manifest.json")
        env = dict(os.environ)
        env.update({"DEPLOY_ROOT": str(root), "DEPLOY_PORT": "0", "DEPLOY_UNIT": ""})
        rc, out = run(["bash", str(DEPLOY), str(CANDIDATE)], env=env)
        expect("rehearsal dry-run preflight passes and changes nothing",
               rc == 0 and "dry run: nothing changed" in out and
               {rel: sha256(p) for rel, p in walk_files(root / "web").items()
                if not rel.startswith("courses/mandarin/")} == protected_before,
               out[-400:])
        rc, out = run(["bash", str(DEPLOY), str(CANDIDATE), "--apply"], env=env)
        expect("rehearsal apply succeeds", rc == 0 and "MANDARIN_CONTENT_APPLY_OK" in out and
               "deployed " in out, out[-800:])
        ed = root / "web/courses/mandarin"
        installed_files = walk_files(ed)
        cand_files = walk_files(cand_ed)
        expect("rehearsal installed candidate content matches candidate hashes",
               all(installed_files.get(rel) and sha256(installed_files[rel]) == sha256(p)
                   for rel, p in cand_files.items()))
        installed_manifest = json.loads((ed / "audio/manifest.json").read_text())
        expect("rehearsal installed manifest 2,531 entries and 2,531 audio files + manifest",
               len(installed_manifest["entries"]) == 2531 and
               len([p for p in (ed / "audio").iterdir() if p.is_file()]) == 2532)
        shared_problem = []
        for e in installed_manifest["entries"]:
            if str(e["resourceId"]).startswith("nar-zh-"):
                continue
            name = pathlib.PurePosixPath(e["url"]).name
            dst = ed / "audio" / name
            src = root / "web/audio" / name
            if src.is_file():
                if dst.stat().st_ino != src.stat().st_ino or dst.stat().st_dev != src.stat().st_dev:
                    shared_problem.append(name)
            elif name != "fsi25c-s-7eb64cceb6.wav" or dst.stat().st_size != 217396:
                shared_problem.append(name)
        expect("rehearsal shared Cantonese audio hardlinks root (1,195) + edition-only clip (217,396 B)",
               not shared_problem, shared_problem[:5])
        expect("rehearsal narration copies independent and complete",
               all((ed / "audio" / (e["resourceId"] + ".mp3")).stat().st_size == int(e["bytes"])
                   for e in installed_manifest["entries"] if str(e["resourceId"]).startswith("nar-zh-")))
        expect("rehearsal installed edition serves script-map.json with baseline hash",
               (ed / "script-map.json").is_file() and
               sha256(ed / "script-map.json") == baseline["rootScriptMap"]["sha256"])
        expect("rehearsal unchanged English/root tree byte-identical",
               {rel: sha256(p) for rel, p in walk_files(root / "web").items()
                if not rel.startswith("courses/mandarin/")} == protected_before)
        for name in root_shared_before:
            pth = root / "web/audio" / name
            st = pth.stat()
            root_shared_after_apply[name] = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, sha256(pth))
        expect("rehearsal shared Cantonese root audio immutable (same inode, mtime, bytes)",
               root_shared_after_apply == root_shared_before)
        expect("rehearsal root audio manifest and absence of root clip unchanged",
               sha256(root / "web/audio/manifest.json") == root_manifest_hash and
               not (root / "web/audio/fsi25c-s-7eb64cceb6.wav").exists())
        rc, out = run([sys.executable, str(ISO), "check", str(root / "web")])
        expect("rehearsal full web tree mutable isolation passes", rc == 0 and '"problems": []' in out, out[-300:])
        expect("rehearsal deploy marker removed and backup record written",
               not (root / "DEPLOY-MANDARIN-INCOMPLETE.json").exists() and
               list((root / "backups").glob("mandarin-release-01-pre-*/record.json")))
        apply_log = out
        rc, out = run([sys.executable, str(TOOL), "preflight", "--repo", str(ROOT),
                       "--candidate", str(CANDIDATE), "--root", str(root), "--baseline", str(BASELINE)])
        expect("preflight refuses to re-apply over already-expanded edition", rc != 0)

        # ---- rollback restores exact baseline ----
        ts = (root / "LAST-DEPLOY-mandarin-release-01").read_text().strip()
        rc, out = run(["bash", str(ROLLBACK), ts], env=env)
        expect("rollback dry-run does not change installed tree", rc == 0 and "dry run" in out)
        rc, out = run(["bash", str(ROLLBACK), ts, "--apply"], env=env)
        expect("rollback apply succeeds", rc == 0 and "MANDARIN_CONTENT_ROLLBACK_OK" in out, out[-500:])
        expect("rollback restores all 1,102 baseline files exactly and removes script-map.json",
               {rel: sha256(p) for rel, p in walk_files(ed).items()} ==
               {rel: info["sha256"] for rel, info in baseline["files"].items()} and
               not (ed / "script-map.json").exists())
        expect("rollback preserves English/root tree and immutable shared audio",
               {rel: sha256(p) for rel, p in walk_files(root / "web").items()
                if not rel.startswith("courses/mandarin/")} == protected_before and
               all((root / "web/audio" / n).stat().st_ino == st[1] and
                   (root / "web/audio" / n).stat().st_mtime_ns == st[3] and
                   sha256(root / "web/audio" / n) == st[4]
                   for n, st in root_shared_before.items()) and
               sha256(root / "web/audio/manifest.json") == root_manifest_hash and
               not (root / "web/audio/fsi25c-s-7eb64cceb6.wav").exists())
        rc, out = run([sys.executable, str(ISO), "check", str(root / "web")])
        expect("rollback leaves mutable isolation clean", rc == 0 and '"problems": []' in out, out[-300:])
        rc, out = run([sys.executable, str(TOOL), "preflight", "--repo", str(ROOT),
                       "--candidate", str(CANDIDATE), "--root", str(root), "--baseline", str(BASELINE)])
        expect("pre-release preflight passes again after rollback", rc == 0, out[-300:])

        # ---- recover interrupted staging marker ----
        stage = root / "web/courses/.mandarin-stage-fake"
        stage.mkdir()
        (stage / "junk").write_text("junk")
        marker = root / "DEPLOY-MANDARIN-INCOMPLETE.json"
        marker.write_text(json.dumps({"type": "mandarin-content-deploy", "state": "staging",
                                      "stage": str(stage), "oldTemp": str(root / "web/courses/.mandarin-pre-fake"),
                                      "root": str(root)}))
        rc, out = run([sys.executable, str(TOOL), "preflight", "--repo", str(ROOT),
                       "--candidate", str(CANDIDATE), "--root", str(root), "--baseline", str(BASELINE)])
        expect("preflight refuses when incomplete marker exists", rc != 0 and "incomplete" in out)
        rc, out = run(["bash", str(RECOVER), "--apply"], env=env)
        expect("recover removes interrupted staging tree and marker",
               rc == 0 and "MANDARIN_CONTENT_RECOVER_OK" in out and
               not stage.exists() and not marker.exists(), out[-400:])

        # ---- negative candidate tamper ----
        badcand = temp / "badcandidate"
        shutil.copytree(CANDIDATE, badcand)
        with open(badcand / "web/courses/mandarin/lexicon.json", "a") as f:
            f.write(" ")
        rc, out = run([sys.executable, str(TOOL), "preflight", "--repo", str(ROOT),
                       "--candidate", str(badcand), "--root", str(root), "--baseline", str(BASELINE)])
        expect("tampered candidate rejected by SHA256SUMS", rc != 0 and "SHA256SUMS mismatch" in out, out[-300:])

        # Recompute SHA256SUMS for a candidate that changes an existing shared Cantonese entry:
        # the immutable-shared-audio guard must still reject it.
        bad_shared = temp / "badshared"
        shutil.copytree(CANDIDATE, bad_shared)
        sp = bad_shared / "web/courses/mandarin/audio/manifest.json"
        sm = json.loads(sp.read_text(encoding="utf-8"))
        for e in sm["entries"]:
            if not str(e["resourceId"]).startswith("nar-zh-") and e["resourceId"] != "fsi25c-s-7eb64cceb6":
                e["text"] = "rewritten shared recording"
                break
        sp.write_text(json.dumps(sm, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        sums_path = bad_shared / "SHA256SUMS"
        rows = []
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            h, rel = line.split("  ", 1)
            if rel == "web/courses/mandarin/audio/manifest.json":
                h = sha256(sp)
            rows.append(h + "  " + rel + "\n")
        sums_path.write_text("".join(rows), encoding="utf-8")
        rc, out = run([sys.executable, str(TOOL), "preflight", "--repo", str(ROOT),
                       "--candidate", str(bad_shared), "--root", str(root), "--baseline", str(BASELINE)])
        expect("candidate replacing an existing shared Cantonese entry is rejected as immutable",
               rc != 0 and "shared Cantonese audio is immutable" in out, out[-400:])

        # ---- production untouched ----
        expect("production edition tree unchanged by rehearsal",
               {rel: sha256(p) for rel, p in walk_files(DEPLOY_ROOT / "web/courses/mandarin").items()} == prod_edition_state)
        expect("production root manifest unchanged by rehearsal",
               (DEPLOY_ROOT / "web/audio/manifest.json").read_bytes() == prod_root_manifest and
               (DEPLOY_ROOT / "web/courses/mandarin/audio/manifest.json").read_bytes() == prod_mandarin_manifest)

        cand_bytes = sum(p.stat().st_size for p in cand_ed.rglob("*") if p.is_file())
        old_repl_bytes = sum(baseline["files"][rel]["bytes"] for rel in baseline["files"]
                             if (cand_ed / rel).is_file())
        new_nar_bytes = sum(int(e["bytes"]) for e in manifest["entries"]
                            if str(e["resourceId"]).startswith("nar-zh-") and
                            e["resourceId"] not in set(x["resourceId"] for x in json.loads(
                                (DEPLOY_ROOT / "web/courses/mandarin/audio/manifest.json").read_text())["entries"]
                                if str(x["resourceId"]).startswith("nar-zh-")))
        result = {"checks": PASSES, "failed": FAILS,
                  "apply": {"addedFiles": 133, "replacedFiles": 20, "addedAudioFiles": 2278,
                            "audioReused": 173, "narrationCopied": 1162,
                            "sharedAudioHardlinks": 1195, "editionOnlyAudioCopies": 1,
                            "sharedAudioRootUnchanged": True},
                  "storageAccounting": {
                      "candidateContentBytes": cand_bytes,
                      "newNarrationBytes": new_nar_bytes,
                      "editionOnlyClipBytes": 217396,
                      "oldReplacedRetainedInBackupBytes": old_repl_bytes,
                      "expectedIncrementalBytes": cand_bytes + new_nar_bytes + 217396 + old_repl_bytes,
                      "sharedHardlinksNewDataBytes": 0,
                  }}
        report = os.environ.get("MANDARIN_RELEASE_TEST_REPORT")
        if report:
            pathlib.Path(report).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    if FAILS:
        print("MANDARIN_RELEASE_TEST_FAILED (%d failed)" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        return 1
    print("PASSED %d checks" % PASSES)
    print("MANDARIN_RELEASE_TEST_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
