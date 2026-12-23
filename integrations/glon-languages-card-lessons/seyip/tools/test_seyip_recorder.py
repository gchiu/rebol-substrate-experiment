#!/usr/bin/env python3
"""Acceptance checks for the Seyip recorder workflow (GL-LANG-SEYIP-03).

Every recording these checks make is a disposable test tone, recorded under the
speaker name TEST-DISPOSABLE; remove them afterwards with
  seyip_recorder.py purge-test --data DIR --tag TEST-DISPOSABLE

  test_seyip_recorder.py api --queue queue.json --canto-module server.py
      starts its own recorder on a new data directory and checks the API:
      authentication header, save, re-record, approve, corrections, answers,
      stale-approval refusal, audio fetch, purge.

  test_seyip_recorder.py serve-local --root DIR --recorder URL --port N
      a stand-in for the preview Caddy: serves DIR as /experimental/vocabulary-01/
      and forwards /experimental/vocabulary-01/seyip-recorder/api/* to the
      recorder with the authentication header. For local testing only.

  test_seyip_recorder.py browser BASE [--item ID]
      the speaker's workflow in headless Chromium with a fake microphone that
      plays a test tone: open the queue, record, replay, save, record again,
      save, play the saved take, approve, suggest a correction, answer a
      question, and check the page on a phone-sized screen.

  test_seyip_recorder.py card BASE WEB_DIR --item ID --queue queue.json
      in a preview built with --recordings, open each lesson card for the
      item and check that Play plays the native recording (inline WAV) and
      the card no longer says "Audio unavailable".

BASE is the site root that serves /experimental/vocabulary-01/. For a
password-protected preview set GLON_PREVIEW_USER and GLON_PREVIEW_PASSWORD_FILE
(a file holding only the password); the password is never printed.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

TAG = "TEST-DISPOSABLE"
HERE = Path(__file__).resolve().parent.parent
HOOK = """
window.__played = [];
const _play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function () {
  window.__played.push(String(this.currentSrc || this.src).slice(0, 22));
  return _play.call(this).catch(() => {});
};
"""
CARD = re.compile(r'^\s*(introduce|recall|build|listen|explain|character|review)\b')
AUDIO_CARD = re.compile(r'^\s*(introduce|recall|build|listen)\b(.*)$')
SEG = re.compile(r'"((?:[^"\\]|\\.)*)"')
PUNCT = re.compile(r"[\s,.;:!?，。！？；：、—–()\[\]「」『』…“”‘’\"']")


def tone_wav(seconds=1.2, rate=48000, freq=440.0) -> bytes:
    """A disposable test tone: three short beeps."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        frames = bytearray()
        for i in range(int(seconds * rate)):
            t = i / rate
            on = (t % 0.4) < 0.25
            v = int(12000 * math.sin(2 * math.pi * freq * t)) if on else 0
            frames += v.to_bytes(2, "little", signed=True)
        w.writeframes(bytes(frames))
    return buf.getvalue()


def creds():
    user, pfile = os.environ.get("GLON_PREVIEW_USER"), os.environ.get("GLON_PREVIEW_PASSWORD_FILE")
    if user and pfile:
        return {"username": user, "password": Path(pfile).read_text().strip()}
    return None


# --------------------------------------------------------------------------- api
def cmd_api(a) -> int:
    data = Path(tempfile.mkdtemp(prefix="seyip-recorder-test-"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(HERE / "recorder" / "seyip_recorder.py"), "serve",
                             "--data", str(data), "--queue", a.queue, "--canto-module", a.canto_module,
                             "--port", str(port)], stderr=subprocess.PIPE, text=True)
    base = f"http://127.0.0.1:{port}/seyip-recorder/api/"
    fails = []

    def call(path, body=None, auth=True):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json",
                                              **({"X-Glon-Recording-Auth": "seyip-recorder"} if auth else {})})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if r.headers.get_content_type() == "application/json" else raw)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def check(cond, msg):
        print(("ok   " if cond else "FAIL ") + msg)
        if not cond:
            fails.append(msg)

    try:
        for _ in range(50):
            try:
                if call("state")[0] == 200:
                    break
            except Exception:
                time.sleep(0.1)
        st, s0 = call("state", auth=False)
        check(st == 403, "state without the recorder header is refused (403)")
        st, s0 = call("state")
        check(st == 200 and s0["counts"]["total"] == 74 and s0["counts"]["todo"] == 74, "queue has 74 items, all to record")
        check("Jyutping" not in s0["queue"]["romanisationLabel"], "romanisation label does not say Jyutping")
        check(len(s0["queue"]["questions"]) == 5, "five questions for the speaker")
        item = a.item
        b64 = base64.b64encode(tone_wav()).decode()
        st, r = call("save", {"itemId": item, "speaker": TAG, "audioBase64": b64}, auth=False)
        check(st == 403, "save without the recorder header is refused")
        st, r = call("save", {"itemId": "nope", "speaker": TAG, "audioBase64": b64})
        check(st == 400, "save for an unknown item is refused")
        st, r = call("save", {"itemId": item, "speaker": TAG, "audioBase64": base64.b64encode(b"RIFFjunk").decode()})
        check(st == 400, "a non-WAV upload is refused")
        st, r = call("save", {"itemId": item, "speaker": TAG, "audioBase64": b64})
        check(st == 200 and r["revision"] == 1, "take 1 saved")
        st, r = call("approve", {"itemId": item, "speaker": TAG, "revision": 1})
        check(st == 200, "take 1 approved")
        st, r = call("save", {"itemId": item, "speaker": TAG, "audioBase64": base64.b64encode(tone_wav(freq=660)).decode()})
        check(st == 200 and r["revision"] == 2, "re-record after approval saves take 2")
        it = next(i for i in r["state"]["items"] if i["id"] == item)
        check(it["status"] == "saved" and it["approvedTake"]["revision"] == 1, "item waits for approval; take 1 still the approved one")
        st, r = call("approve", {"itemId": item, "speaker": TAG, "revision": 1})
        check(st == 400, "approving a stale take number is refused")
        st, r = call("approve", {"itemId": item, "speaker": TAG, "revision": 2})
        it = next(i for i in r["state"]["items"] if i["id"] == item)
        check(st == 200 and it["status"] == "approved" and it["approvedTake"]["revision"] == 2, "take 2 approved")
        st, wav = call(f"audio?item={item}&which=approved")
        check(st == 200 and wav[:4] == b"RIFF", "approved take downloads as WAV")
        reg = json.loads((data / "recordings.json").read_text())["entries"][item]
        check(len(reg["history"]) == 2 and all((data / t["original"]).exists() and (data / t["file"]).exists()
                                               for t in reg["history"]), "both takes kept, original and normalised")
        with wave.open(str(data / reg["approved"]["file"])) as w:
            check(w.getframerate() == 24000 and w.getnchannels() == 1, "normalised take is 24 kHz mono")
        st, r = call("correction", {"itemId": item, "speaker": TAG})
        check(st == 400, "an empty correction is refused")
        st, r = call("correction", {"itemId": item, "speaker": TAG, "romanisation": "TEST-romanisation", "comment": "TEST correction"})
        check(st == 200 and r["correction"]["suggested"] == {"romanisation": "TEST-romanisation"}, "correction stored with only the changed field")
        st, r = call("correction", {"itemId": "question:1", "speaker": TAG, "comment": "TEST answer"})
        check(st == 200 and r["state"]["answers"], "answer to question 1 stored")
        st, r = call("save", {"itemId": "w-ts-pen", "speaker": "Real speaker", "audioBase64": b64})
        out = subprocess.run([sys.executable, str(HERE / "recorder" / "seyip_recorder.py"), "purge-test",
                              "--data", str(data), "--tag", TAG], capture_output=True, text=True)
        st, s1 = call("state")
        left = {i["id"]: i["status"] for i in s1["items"] if i["status"] != "todo"}
        check(out.returncode == 0 and left == {"w-ts-pen": "saved"} and s1["counts"]["corrections"] == 0,
              "purge-test removes only TEST-DISPOSABLE takes and corrections")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    print("SEYIP_RECORDER_API_OK" if not fails else f"SEYIP_RECORDER_API_FAILED ({len(fails)})")
    return 0 if not fails else 1


# ------------------------------------------------------------------- serve-local
def cmd_serve_local(a) -> int:
    import http.server
    root, recorder = Path(a.root), a.recorder.rstrip("/")
    prefix = "/experimental/vocabulary-01"

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kw):
            super().__init__(*args, directory=str(root), **kw)

        def log_message(self, *args):
            pass

        def translate_path(self, path):
            if path.startswith(prefix):
                path = path[len(prefix):] or "/"
            return super().translate_path(path)

        def proxy(self):
            path = self.path[len(prefix):]
            body = self.rfile.read(int(self.headers.get("Content-Length", "0") or "0")) if self.command == "POST" else None
            req = urllib.request.Request(recorder + path, data=body, method=self.command,
                                         headers={"Content-Type": self.headers.get("Content-Type", "application/json"),
                                                  "X-Glon-Recording-Auth": "seyip-recorder"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    status, ctype, data = r.status, r.headers.get("Content-Type"), r.read()
            except urllib.error.HTTPError as e:
                status, ctype, data = e.code, e.headers.get("Content-Type"), e.read()
            self.send_response(status)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path.startswith(prefix + "/seyip-recorder/api/"):
                return self.proxy()
            return super().do_GET()

        def do_POST(self):
            if self.path.startswith(prefix + "/seyip-recorder/api/"):
                return self.proxy()
            self.send_error(405)

    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
    return 0


# ----------------------------------------------------------------------- browser
def cmd_browser(a) -> int:
    from playwright.sync_api import sync_playwright
    url = a.base.rstrip("/") + "/experimental/vocabulary-01/seyip-recorder/"
    tone = Path(tempfile.mkdtemp(prefix="seyip-test-tone-")) / "test-disposable-tone.wav"
    tone.write_bytes(tone_wav(seconds=3.0))
    fails, errors = [], []

    def check(cond, msg):
        print(("ok   " if cond else "FAIL ") + msg)
        if not cond:
            fails.append(msg)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                          f"--use-file-for-fake-audio-capture={tone}",
                                          "--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 1000, "height": 900}, http_credentials=creds(),
                                  permissions=["microphone"])
        ctx.add_init_script(HOOK)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        page.goto(url, wait_until="networkidle")
        page.wait_for_function("document.getElementById('counts').innerText.includes('in total')", timeout=20000)
        check("74 in total" in page.inner_text("#counts"), "queue opens with 74 items")
        check("Jyutping" not in page.inner_text("#rom-label"), "romanisation is not labelled Jyutping")
        check(page.evaluate("window.isSecureContext") or url.startswith("http://127.0.0.1"), "secure context")
        page.fill("#speaker", TAG)
        page.dispatch_event("#speaker", "change")
        page.click("#all summary")
        page.click(f"#list tr:has-text('{a.chars}')")
        check(page.inner_text("#han").strip() == a.chars, f"item {a.item} ({a.chars}) opened from the list")
        flags_shown = page.is_visible("#flags")

        def record(seconds=1.5):
            try:
                page.wait_for_function("!document.getElementById('btn-record').disabled", timeout=15000)
            except Exception:
                print("record button stuck:", page.evaluate("({busy, recording, take: !!takeBlob, st: document.getElementById('status').innerText})"))
                raise
            page.click("#btn-record")
            page.wait_for_function("!document.getElementById('btn-stop').disabled", timeout=10000)
            page.wait_for_timeout(int(seconds * 1000))
            page.click("#btn-stop")
            page.wait_for_function("!document.getElementById('new-take').hidden", timeout=10000)

        record()
        check("Recorded" in page.inner_text("#status"), "recorded a take")
        check(not page.is_visible("#saved-take") and page.is_visible("#btn-again"), "new take offers Listen, Record again and Save")
        page.evaluate("window.__played = []")
        page.click("#btn-listen")
        page.wait_for_timeout(500)
        check(any(s.startswith("blob:") for s in page.evaluate("window.__played")), "replayed the new take")
        page.click("#btn-again")
        page.wait_for_function("!document.getElementById('btn-stop').disabled", timeout=10000)
        page.wait_for_timeout(1200)
        page.click("#btn-stop")
        page.wait_for_function("!document.getElementById('new-take').hidden", timeout=10000)
        check("Recorded" in page.inner_text("#status"), "recorded again before saving")
        page.click("#btn-save")
        page.wait_for_function("!document.getElementById('saved-take').hidden", timeout=20000)
        check("take 1" in page.inner_text("#saved-text"), "take 1 saved, waiting for approval")
        check(not page.is_visible("#new-take"), "after saving, the new-take buttons are hidden")
        record()
        page.click("#btn-save")
        page.wait_for_function("document.getElementById('saved-text').innerText.includes('take 2')", timeout=20000)
        check(True, "re-recorded: take 2 saved")
        page.evaluate("window.__played = []")
        page.click("#btn-play-saved")
        page.wait_for_timeout(800)
        check(any(s.startswith("blob:") for s in page.evaluate("window.__played")), "played the saved take from the server")
        page.click("#btn-approve")
        page.wait_for_function("!document.getElementById('approved-take').hidden", timeout=20000)
        check("take 2" in page.inner_text("#approved-text") and "Approved" in page.inner_text("#item-status"),
              "take 2 approved")
        page.click("#correct summary")
        page.fill("#c-rom", "TEST-romanisation")
        page.fill("#c-comment", "TEST-DISPOSABLE correction from the acceptance test")
        page.click("#btn-correct")
        page.wait_for_function("document.getElementById('c-sent').innerText.includes('Suggestion sent')", timeout=20000)
        check(True, "correction suggested")
        page.click("#questions summary")
        page.fill("#q1", "TEST-DISPOSABLE answer from the acceptance test")
        page.click("button[data-q='1']")
        page.wait_for_function("document.getElementById('q-list').innerText.includes('Answer sent')", timeout=20000)
        check(True, "question answered")
        check("1 approved" in page.inner_text("#counts"), "progress shows 1 approved")
        page.click("#btn-next-todo")
        check(page.inner_text("#han").strip() != a.chars, "next-to-record moves on")
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(300)
        over = page.evaluate("document.scrollingElement.scrollWidth - window.innerWidth")
        check(over <= 0, f"phone width: no sideways scrolling ({over}px)")
        tap = page.evaluate("Math.min(...['btn-record','btn-next','btn-prev'].map(id => document.getElementById(id).getBoundingClientRect().height))")
        check(tap >= 44, f"phone width: buttons at least 44 px tall ({tap:.0f})")
        page.screenshot(path=str(tone.parent / "recorder-phone.png"), full_page=False)
        print("flags shown for the test item:", flags_shown, "· screenshot", tone.parent / "recorder-phone.png")
        for e in errors:
            check(False, e)
        ctx.close()
        browser.close()
    print("SEYIP_RECORDER_UI_OK" if not fails else f"SEYIP_RECORDER_UI_FAILED ({len(fails)})")
    return 0 if not fails else 1


# -------------------------------------------------------------------------- card
def cmd_card(a) -> int:
    from playwright.sync_api import sync_playwright
    web = Path(a.web)
    queue = json.loads(Path(a.queue).read_text(encoding="utf-8"))
    it = next(i for i in queue["items"] if i["id"] == a.item)
    want = {PUNCT.sub("", c["characters"]) for c in it["contexts"]} | {PUNCT.sub("", it["characters"])}
    native = json.loads((web / "audio" / "manifest.json").read_text(encoding="utf-8"))["entries"]
    rid = next(e["resourceId"] for e in native if e.get("itemId") == a.item)
    cur = json.loads((web / "student" / "curriculum.json").read_text(encoding="utf-8"))
    lessons = [l for u in cur["units"] for l in u["lessons"]]
    targets = []
    for les in lessons:
        n = 0
        for line in (web / "bundles" / (les["bundle"] + ".glon")).read_text(encoding="utf-8").splitlines():
            if not CARD.match(line):
                continue
            n += 1
            m = AUDIO_CARD.match(line)
            if not m:
                continue
            strs = SEG.findall(m.group(2).partition("]")[2] if m.group(1) == "build" else m.group(2))
            target = strs[1] if m.group(1) == "recall" else strs[0]
            if PUNCT.sub("", target) in want:
                tiles = SEG.findall(m.group(2).partition("]")[0]) if m.group(1) == "build" else []
                targets.append((les["id"], n, m.group(1), strs[-1], tiles))
    fails = []

    def check(cond, msg):
        print(("ok   " if cond else "FAIL ") + msg)
        if not cond:
            fails.append(msg)

    check(targets and all(t[3] == rid for t in targets), f"{len(targets)} cards for {a.item} point at {rid}")
    root = a.base.rstrip("/") + "/experimental/vocabulary-01/taishanese-01/student/"
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 1100, "height": 900}, http_credentials=creds())
        ctx.add_init_script(HOOK)
        page = ctx.new_page()
        for lid, n, kind, _, tiles in targets:
            page.goto(f"{root}?lesson={lid}&track=normal&card={n}", wait_until="networkidle")
            fr = next((f for _ in range(100) for f in page.frames if "preview.html" in f.url), None) or page.main_frame
            fr.wait_for_function("(n) => document.body.innerText.includes('Card ' + n + ' of')", arg=n, timeout=15000)
            fr.evaluate("window.__played = []")
            if kind == "recall":
                fr.get_by_role("button", name=re.compile("Show the answer", re.I)).first.click()
                page.wait_for_timeout(700)   # the answer plays when it is shown
            if kind == "build":              # tap the tiles in order; the sentence plays when it is right
                for t in tiles:
                    fr.locator("button").filter(has_text=re.compile("^" + re.escape(t) + "$")).first.click()
                    page.wait_for_timeout(150)
                build_ok = "Correct order" in fr.inner_text("body")
                check(build_ok, f"{lid} card {n}: tiles accepted in order")
                fr.get_by_role("button", name=re.compile("Show the sentence", re.I)).first.click()
                page.wait_for_timeout(500)
            text = fr.inner_text("body")
            if not fr.evaluate("window.__played"):
                play = fr.get_by_role("button", name=re.compile(r"^▶ (Play|Play answer)$"))
                if play.count():
                    play.first.click()
                    page.wait_for_timeout(500)
            played = fr.evaluate("window.__played")
            check("Audio unavailable" not in text and any(s.startswith("data:audio/wav") for s in played),
                  f"{lid} card {n} ({kind}): native recording plays, no 'Audio unavailable'")
        ctx.close()
        browser.close()
    print("SEYIP_RECORDING_CARD_OK" if not fails else f"SEYIP_RECORDING_CARD_FAILED ({len(fails)})")
    return 0 if not fails else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("api"); s.add_argument("--queue", required=True); s.add_argument("--canto-module", required=True)
    s.add_argument("--item", default="w-ts-book")
    s = sub.add_parser("serve-local"); s.add_argument("--root", required=True); s.add_argument("--recorder", required=True)
    s.add_argument("--port", type=int, required=True)
    s = sub.add_parser("browser"); s.add_argument("base"); s.add_argument("--item", default="w-ts-book")
    s.add_argument("--chars", default="書")
    s = sub.add_parser("card"); s.add_argument("base"); s.add_argument("web"); s.add_argument("--item", default="w-ts-book")
    s.add_argument("--queue", required=True)
    a = ap.parse_args()
    return {"api": cmd_api, "serve-local": cmd_serve_local, "browser": cmd_browser, "card": cmd_card}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
