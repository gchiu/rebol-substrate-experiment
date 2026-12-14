#!/usr/bin/env python3
"""Integration test for teacher recording API, normalisation, drafts, approval."""
import array
import base64
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import wave

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TOOLS = os.path.dirname(os.path.abspath(__file__))
PREVIEW = "/var/tmp/glon-fsi-vocab-01-preview"
BASE = "/var/tmp/glon-fsi-preview-releases/20261210-player-ux-02"
PORT = 9493


def http(method, path, body=None, teacher_header=True):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if teacher_header:
        headers["X-Glon-Recording-Auth"] = "teacher"
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (PORT, path), data=data,
                                 method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ct = r.headers.get("Content-Type", "")
            raw = r.read()
            return r.status, (json.loads(raw.decode("utf-8")) if "json" in ct else raw)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw.decode("utf-8"))
        except Exception:
            return e.code, raw


def make_wav(freq=440.0, dur=0.6, rate=44100, channels=2, amp=0.3, silent=False):
    n = int(rate * dur)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        out = array.array("h")
        for i in range(n):
            v = 0.0 if silent else amp * math.sin(2 * math.pi * freq * i / rate)
            s = int(max(-1.0, min(1.0, v)) * 32767)
            for _ in range(channels):
                out.append(s)
        w.writeframes(out.tobytes())
    return buf.getvalue()


def make_root():
    root = tempfile.mkdtemp(prefix="glon-teacher-audio-", dir="/var/tmp")
    shutil.copy2(os.path.join(PREVIEW, "lexicon.json"), os.path.join(root, "lexicon.json"))
    os.makedirs(os.path.join(root, "audio"))
    shutil.copy2(os.path.join(PREVIEW, "audio", "manifest.json"), os.path.join(root, "audio", "manifest.json"))
    for fn in os.listdir(os.path.join(PREVIEW, "audio")):
        if fn.endswith(".wav"):
            os.symlink(os.path.join(PREVIEW, "audio", fn), os.path.join(root, "audio", fn))
    for d in ("bundles", "narration", "prompt-roles", "student"):
        shutil.copytree(os.path.join(PREVIEW, d), os.path.join(root, d))
    os.makedirs(os.path.join(root, "pronunciation-review"))
    shutil.copy2(os.path.join(PREVIEW, "pronunciation-review", "selection.json"),
                 os.path.join(root, "pronunciation-review", "selection.json"))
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
                st, _ = http("GET", "/pronunciation-review/api/recording/state")
                if st == 200:
                    break
            except Exception:
                time.sleep(0.05)
        else:
            raise AssertionError("recording API did not start")

        # Auth header required at the app boundary (Caddy adds it after teacher auth).
        st, _ = http("GET", "/pronunciation-review/api/recording/state", teacher_header=False)
        assert st == 403, st
        st, _ = http("POST", "/pronunciation-review/api/recording/save", {"lexId": "w:勤力"}, teacher_header=False)
        assert st == 403, st

        st, state = http("GET", "/pronunciation-review/api/recording/state")
        assert st == 200
        assert state["stats"]["missing"] == 8, state["stats"]
        assert state["stats"]["scopeTotal"] == 22
        names = [x["traditional"] for x in state["missing"]]
        assert names == ["勤力", "讀書", "畢唔到業", "結咗婚", "好多", "怕", "每晚", "三年"], names
        first = state["missing"][0]
        assert first["lexId"] == "w:勤力" and first["gloss"] == "hard-working" and first["jyutping"] == "kan4 lik6"
        assert state["missing"][1]["jyutping"] == "duk6 syu1"
        print("queue: 8 missing FSI 25 Session 1 vocabulary entries with Traditional/Jyutping/English")

        # Save a draft (44.1 kHz stereo input should normalise to 24 kHz mono PCM16).
        wav = make_wav(freq=440, dur=0.6, rate=44100, channels=2)
        st, res = http("POST", "/pronunciation-review/api/recording/save", {
            "lexId": "w:勤力", "jyutping": "kan4 lik6", "reviewer": "Teacher Test",
            "audioBase64": base64.b64encode(wav).decode("ascii"), "scopeId": "fsi-original-25-day-01",
        })
        assert st == 200 and res["ok"], res
        draft = res["entry"]
        assert draft["status"] == "draft" and draft["draft"] and not draft["approved"]
        assert draft["resourceId"].startswith("word-teacher-")
        assert draft["sampleRate"] == 24000 and draft["channels"] == 1 and draft["bitDepth"] == 16
        assert abs(draft["rmsDbfs"] - (-16.0)) < 0.4, draft
        draft_path = os.path.join(root, "pronunciation-review", "drafts", draft["resourceId"] + ".wav")
        with wave.open(draft_path, "rb") as w:
            assert (w.getnchannels(), w.getframerate(), w.getsampwidth()) == (1, 24000, 2)
        assert res["state"]["stats"]["missing"] == 7 and res["state"]["stats"]["drafts"] == 1
        # Draft must NOT be in the published lexicon or manifest yet.
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:勤力")
        assert w.get("audio", "") == ""
        manifest = json.load(open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8"))
        assert not any(e.get("lexId") == "w:勤力" and e.get("source") == "teacher" for e in manifest["entries"])
        print("save draft: normalised 24kHz mono PCM16, lexId associated, queue 8->7, not published yet")

        # Pronounce/record second word with a corrected Jyutping and approve it.
        wav2 = make_wav(freq=550, dur=0.5, rate=24000, channels=1)
        st, res = http("POST", "/pronunciation-review/api/recording/save", {
            "lexId": "w:讀書", "jyutping": "duk6 syu2", "reviewer": "Teacher Test",
            "audioBase64": base64.b64encode(wav2).decode("ascii"),
        })
        assert st == 200 and res["ok"], res
        assert res["entry"]["jyutpingCorrected"] is True
        assert res["state"]["stats"]["missing"] == 6 and res["state"]["stats"]["drafts"] == 2
        st, res = http("POST", "/pronunciation-review/api/recording/approve", {
            "lexId": "w:讀書", "reviewer": "Teacher Test",
        })
        assert st == 200 and res["ok"], res
        assert res["state"]["stats"]["missing"] == 6 and res["state"]["stats"]["drafts"] == 1
        assert res["state"]["stats"]["approved"] == 1
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:讀書")
        assert w["audio"].startswith("word-teacher-")
        assert w["audioApproved"] is True and w["audioApprovedBy"] == "Teacher Test"
        assert w["audioStatus"] == "approved" and w["audioSource"] == "teacher"
        assert w["jyutping"] == "duk6 syu2"
        assert [c["jyutping"] for c in w["characters"]] == ["duk6", "syu2"]
        prov = w["audioProvenance"]
        assert prov["lexId"] == "w:讀書" and prov["originalJyutping"] == "duk6 syu1"
        assert prov["recordedJyutping"] == "duk6 syu2" and prov["approvedBy"] == "Teacher Test"
        assert prov["source"] == "teacher" and prov["method"] == "browser-recording-wav"
        manifest = json.load(open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8"))
        me = next(e for e in manifest["entries"] if e.get("lexId") == "w:讀書")
        assert me["approved"] is True and me["approvedBy"] == "Teacher Test"
        assert me["source"] == "teacher" and me["text"] == "讀書"
        assert os.path.exists(os.path.join(root, "audio", me["file"]))
        # Draft file can still be fetched with teacher header.
        st, raw = http("GET", "/pronunciation-review/api/recording/draft?lexId=" + urllib.parse.quote("w:勤力"))
        assert st == 200 and raw[:4] == b"RIFF"
        print("approve: published to audio/manifest + lexicon with teacher approval and provenance")

        # Discard remaining draft -> returns to missing queue.
        st, res = http("POST", "/pronunciation-review/api/recording/discard", {
            "lexId": "w:勤力", "reviewer": "Teacher Test",
        })
        assert st == 200 and res["ok"], res
        assert res["state"]["stats"]["missing"] == 7 and res["state"]["stats"]["drafts"] == 0
        assert [x["traditional"] for x in res["state"]["missing"]][0] == "勤力"
        print("discard draft: queue automatically restores the entry")

        # Validation errors.
        st, res = http("POST", "/pronunciation-review/api/recording/save", {
            "lexId": "w:怕", "jyutping": "paa3 extra", "reviewer": "Teacher Test",
            "audioBase64": base64.b64encode(wav).decode("ascii"),
        })
        assert st == 400 and not res.get("ok"), (st, res)
        st, res = http("POST", "/pronunciation-review/api/recording/save", {
            "lexId": "w:怕", "jyutping": "paa3", "reviewer": "Teacher Test",
            "audioBase64": base64.b64encode(make_wav(silent=True)).decode("ascii"),
        })
        assert st == 400 and not res.get("ok"), (st, res)
        st, res = http("POST", "/pronunciation-review/api/recording/approve", {
            "lexId": "w:勤力", "reviewer": "Teacher Test",
        })
        assert st == 400, (st, res)
        print("validation: syllable/count, silent audio and approve-without-draft rejected")

        # Legitimate contextual readings must not be overwritten when a
        # corrected word reading propagates during later generation.
        sys.path.insert(0, TOOLS)
        import build_vocabulary_preview as bvp
        unit_lex = {"words": [
            {"id": "w:word", "traditional": "讀書", "pos": "verb", "jyutping": "duk6 syu2",
             "characters": [{"char": "讀", "jyutping": "duk6"}, {"char": "書", "jyutping": "syu2"}]},
            {"id": "w:plain", "traditional": "我讀書", "pos": "sentence", "jyutping": "ngo5 duk6 syu1",
             "characters": [{"char": "我", "jyutping": "ngo5"}, {"char": "讀", "jyutping": "duk6"}, {"char": "書", "jyutping": "syu1"}]},
            {"id": "w:context", "traditional": "佢讀書", "pos": "sentence", "jyutping": "keoi5 duk6 syu3",
             "characters": [{"char": "佢", "jyutping": "keoi5"}, {"char": "讀", "jyutping": "duk6"}, {"char": "書", "jyutping": "syu3"}]},
        ]}
        word_unit = unit_lex["words"][0]
        prov = {"jyutpingCorrected": True, "originalJyutping": "duk6 syu1",
                "approvedBy": "Teacher Test", "approvedAt": "2026-12-14T00:00:00Z",
                "resourceId": "word-teacher-unit"}
        bvp.propagate_word_pronunciation_to_sentences(unit_lex, word_unit, prov)
        plain = unit_lex["words"][1]
        context = unit_lex["words"][2]
        assert plain["jyutping"] == "ngo5 duk6 syu2", plain["jyutping"]
        assert [c["jyutping"] for c in plain["characters"]] == ["ngo5", "duk6", "syu2"]
        assert context["jyutping"] == "keoi5 duk6 syu3", context["jyutping"]
        assert [c["jyutping"] for c in context["characters"]] == ["keoi5", "duk6", "syu3"]
        preserves = context.get("contextualPronunciationPreserved") or []
        assert preserves and preserves[0]["preservedContextualOccurrences"][0]["sentenceReading"] == "duk6 syu3"
        # Idempotent second application leaves both sentences unchanged.
        bvp.propagate_word_pronunciation_to_sentences(unit_lex, word_unit, prov)
        assert plain["jyutping"] == "ngo5 duk6 syu2"
        assert context["jyutping"] == "keoi5 duk6 syu3"
        assert len(context.get("contextualPronunciationPreserved") or []) == 1
        print("pronunciation propagation: matching sentence reading updated; legitimate contextual tone change preserved")

        # Subsequent builder run must preserve approved teacher audio + provenance.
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
        lex = json.load(open(os.path.join(root, "lexicon.json"), encoding="utf-8"))
        w = next(x for x in lex["words"] if x["id"] == "w:讀書")
        assert w["audio"].startswith("word-teacher-") and w["audioApproved"] is True
        assert w["jyutping"] == "duk6 syu2"
        print("subsequent builder run: approved teacher recording/provenance preserved; mandatory validator passed")
        print("TEACHER_AUDIO_API_OK")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
