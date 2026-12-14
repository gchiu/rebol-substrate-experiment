#!/usr/bin/env python3
"""Integration test for the isolated pronunciation-review API and builder."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TOOLS = os.path.dirname(os.path.abspath(__file__))
PREVIEW = "/var/tmp/glon-fsi-vocab-01-preview"
BASE = "/var/tmp/glon-fsi-preview-releases/20261210-player-ux-02"
PORT = 9492


def request(method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (PORT, path), data=data, method=method,
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def make_root():
    root = tempfile.mkdtemp(prefix="glon-pron-review-", dir="/var/tmp")
    for d in ("bundles", "narration", "prompt-roles", "student"):
        shutil.copytree(os.path.join(PREVIEW, d), os.path.join(root, d))
    os.symlink(os.path.join(PREVIEW, "audio"), os.path.join(root, "audio"))
    shutil.copy2(os.path.join(PREVIEW, "lexicon.json"), os.path.join(root, "lexicon.json"))
    return root


def main():
    root = make_root()
    proc = subprocess.Popen(
        [sys.executable, "-u", os.path.join(PREVIEW, "pronunciation-review", "server.py"),
         "--root", root, "--host", "127.0.0.1", "--port", str(PORT)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(100):
            try:
                st, health = request("GET", "/pronunciation-review/api/health")
                if st == 200 and health.get("ok"):
                    break
            except Exception:
                time.sleep(0.05)
        else:
            raise AssertionError("review API did not start")
        st, state = request("GET", "/pronunciation-review/api/state")
        assert st == 200, st
        assert state["stats"]["flaggedEntries"] == 209, state["stats"]
        assert state["stats"]["occurrences"] == 281, state["stats"]
        assert state["stats"]["groups"] == 64, state["stats"]
        top = state["groups"][0]
        assert top["key"] == "咁|gam3|gam2" and top["occurrenceCount"] == 30, top["key"]
        sample = state["entries"]["w:雖然我返工好忙，但係我每晚都聽廣東話。"]
        assert sample["traditional"] == "雖然我返工好忙，但係我每晚都聽廣東話。"
        diffs = [t for t in sample["contextualTokens"] if t.get("differs")]
        assert len(diffs) == 1 and diffs[0]["syllable"] == "teng1" and diffs[0]["baseReading"] == "ting1", diffs
        assert sample["audio"]["url"].startswith("../audio/"), sample["audio"]
        print("state: 209 entries / 281 occurrences / 64 groups; sample diff/audio payload OK")

        # Accept a repeated group (30 occurrences) without changing contextual text.
        st, r = request("POST", "/pronunciation-review/api/decision", {
            "scope": "group", "groupKey": "咁|gam3|gam2", "action": "accept", "reviewer": "Test Teacher"})
        assert st == 200 and r["ok"] and r["updated"] == 30, r
        assert r["state"]["stats"]["acceptedOccurrences"] == 30, r["state"]["stats"]
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:咁掉咗佢啦。")
        assert w["jyutping"] == "gam2 diu6 zo2 keoi5 laa1."  # contextual reading preserved
        d = next(x for x in w["pronunciationReview"]["decisions"] if x["char"] == "咁")
        assert d["decision"] == "accepted" and d["reviewer"] == "Test Teacher" and d["reviewedAt"], d
        decisions = json.load(open(os.path.join(root, "pronunciation-decisions.json"), encoding="utf-8"))
        assert "w:咁掉咗佢啦。" in decisions["entries"]
        print("group accept: 30 occurrences persisted with provenance; contextual Jyutping unchanged")

        # Defer a group.
        st, r = request("POST", "/pronunciation-review/api/decision", {
            "scope": "group", "groupKey": "話|waa2|waa6", "action": "defer", "reviewer": "Test Teacher"})
        assert st == 200 and r["ok"] and r["updated"] == 30, r
        assert r["state"]["stats"]["deferredOccurrences"] == 30
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:我都係咁話。")
        assert any(d["decision"] == "deferred" and d["char"] == "話" for d in w["pronunciationReview"]["decisions"])
        print("group defer: 30 occurrences persisted as deferred")

        # Per-entry correction.
        st, r = request("POST", "/pronunciation-review/api/decision", {
            "scope": "entry", "entryId": "w:有啲餓餓哋。", "groupKey": "餓|ngo6|ngo2",
            "action": "correct", "correctedReading": "ngo4", "reviewer": "Test Teacher"})
        assert st == 200 and r["ok"] and r["updated"] == 1, r
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:有啲餓餓哋。")
        assert "ngo4" in w["jyutping"] and "ngo2" not in w["jyutping"], w["jyutping"]
        cd = next(x for x in w["pronunciationReview"]["decisions"]
                  if x["char"] == "餓" and x["decision"] == "corrected")
        assert cd["correctedReading"] == "ngo4" and cd["resultReading"] == "ngo4"
        print("entry correction: contextual Jyutping updated and provenance recorded")

        # Invalid correction must be refused.
        st, r = request("POST", "/pronunciation-review/api/decision", {
            "scope": "group", "groupKey": "聽|ting1|teng1", "action": "correct",
            "correctedReading": "not-a-syllable", "reviewer": "Test Teacher"})
        assert st == 400 and not r.get("ok"), (st, r)
        print("invalid correction rejected with HTTP 400")

        # Correct a prototype-lesson sentence's contextual 聽 back to base ting1,
        # then rebuild the prototype against this isolated temp preview and check
        # that the builder applies the teacher decision via a contextual variant
        # and passes the mandatory validator.
        st, r = request("POST", "/pronunciation-review/api/decision", {
            "scope": "entry", "entryId": "w:雖然我返工好忙，但係我每晚都聽廣東話。",
            "groupKey": "聽|ting1|teng1", "action": "correct",
            "correctedReading": "ting1", "reviewer": "Test Teacher"})
        assert st == 200 and r["ok"], r
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:雖然我返工好忙，但係我每晚都聽廣東話。")
        assert "ting1 gwong2" in w["jyutping"], w["jyutping"]
        vocab_tmp = os.path.join(root, "vocab-out")
        cmd = [
            sys.executable, os.path.join(TOOLS, "build_vocabulary_preview.py"),
            "--source", os.path.join(REPO, "integrations/glon-languages-card-lessons/lessons/fsi-original-25/fsi-original-25-day-01.glon"),
            "--old-sidecar", os.path.join(BASE, "narration/fsi-original-25-day-01.json"),
            "--old-roles", os.path.join(BASE, "prompt-roles/fsi-original-25-day-01.json"),
            "--selection", os.path.join(REPO, "integrations/glon-languages-card-lessons/vocabulary/fsi-original-25-day-01-selection.json"),
            "--lexicon", os.path.join(BASE, "lexicon.json"),
            "--curriculum", os.path.join(BASE, "student/curriculum.json"),
            "--preview", root, "--vocab-dir", vocab_tmp,
        ]
        env = dict(os.environ)
        env["PYTHONPATH"] = TOOLS + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        cp = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        assert cp.returncode == 0, cp.stdout + cp.stderr
        assert "hash" in cp.stdout, cp.stdout
        vlex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        variants = [x for x in vlex["words"] if x["id"].startswith("w:ctx-")]
        assert variants, "expected contextual word variant for corrected 聽"
        assert any("ting1" in v["jyutping"] and "聽" == v.get("traditional") for v in variants), variants
        align = vlex["lessons"]["fsi-original-25-day-01"]["phrases"]["61"]
        tok = [t for t in align["tokens"] if t["surface"] == "聽"]
        assert tok and tok[0]["lexId"].startswith("w:ctx-"), tok
        print("subsequent builder generation: teacher correction respected via contextual variant; mandatory validator passed")

        print("PRONUNCIATION_REVIEW_API_OK")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
