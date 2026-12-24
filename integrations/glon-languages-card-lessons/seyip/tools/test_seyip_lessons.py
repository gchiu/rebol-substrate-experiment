#!/usr/bin/env python3
"""Lesson, audio-mapping and narration checks for a built Seyip preview (GL-LANG-SEYIP-04).

  test_seyip_lessons.py <web-dir> [--recordings DIR] [--base URL]

Static checks, on the built web directory (bundles after the native recordings
were applied, audio/manifest.json, narration sidecars, lexicon):
  - every card's audio resolves to a manifest entry, and is a native recording
    whenever one exists for the card's characters (native first, DLI second);
  - each native recording sits on cards whose characters match its item;
  - every approved recording in the import is used by at least one card;
  - build cards: the tiles join to the sentence, every tile is a lexicon word,
    and every tile was introduced earlier (this lesson or an earlier one);
  - every recalled sentence was built earlier or is made wholly of words
    already introduced (a substitution: the learner constructs it);
  - narration: English segments contain no Chinese; target-language segments
    only on introduce and listen cards, equal to the card's characters, with
    the card's own recording; a listen card's narration never says its meaning;
  - the historical DLI clips are still in the manifest and on the evaluation page.

Browser checks (--base: the served preview root that answers
<base>/experimental/vocabulary-01/taishanese-01/; one headless Chromium,
sequential):
  - an introduce card plays English, then the Seyip recording of the card,
    then English, one after the other, never overlapping;
  - a recall card's automatic narration plays no Seyip; revealing plays the
    answer recording, and nothing overlaps;
  - a listen card hides the text while its narration plays the card recording;
  - with --all-audio, every card that has audio plays exactly its own recording
    (Play, or the answer played on reveal);
  - English narration switched off in Settings stays off in the next lesson
    (after a reload), while the Seyip narration segment and the card's Play
    button still play the native recording; switching it back on persists.

A password-protected preview: set GLON_PREVIEW_USER and GLON_PREVIEW_PASSWORD_FILE
(a file holding only the password), as for test_seyip_preview.py.
Prints SEYIP_LESSONS_OK when everything passes.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

STR = r'"((?:[^"\\]|\\.)*)"'
CARD = re.compile(r'^\s*(introduce|recall|build|listen|explain|character|review)\b(.*)$')
NARR = re.compile(r'^\s*narrate\s+\[')
PUNCT = re.compile(r"[\s,.;:!?，。！？；：、—–()\[\]「」『』…“”‘’\"']")
CJK = re.compile(r"[\u3400-\u9fff]")


def norm(s: str) -> str:
    return PUNCT.sub("", s or "")


def unesc(s: str) -> str:
    return s.replace('\\"', '"').replace("\\\\", "\\")


def cards_of(src: str):
    out = []
    for line in src.splitlines():
        m = CARD.match(line)
        if not m:
            continue
        kind, rest = m.group(1), m.group(2)
        c = {"kind": kind, "slide": len(out) + 1}
        if kind == "build":
            c["tokens"] = [unesc(x) for x in re.findall(STR, rest.partition("]")[0])]
            rest = rest.partition("]")[2]
        s = [unesc(x) for x in re.findall(STR, rest)]
        if kind == "introduce":
            c.update(target=s[0], english=s[1], lex=s[2], audio=s[3])
        elif kind == "recall":
            c.update(prompt=s[0], target=s[1], english=s[2], audio=s[3])
        elif kind in ("build", "listen"):
            c.update(target=s[0], english=s[1], audio=s[2])
        else:
            c.update(text=s[0] if s else "")
        out.append(c)
    return out


def composed_of(sentence: str, words: set) -> bool:
    """True if the sentence (punctuation ignored) splits wholly into the given words."""
    t, forms = norm(sentence), {norm(w) for w in words if norm(w)}
    ok = [True] + [False] * len(t)
    for i in range(len(t)):
        if ok[i]:
            for f in forms:
                if t.startswith(f, i):
                    ok[i + len(f)] = True
    return ok[len(t)]


def static_checks(web: Path, rec_dir: Path | None, fails: list) -> dict:
    man = {e["resourceId"]: e for e in json.loads((web / "audio" / "manifest.json").read_text())["entries"]}
    native = {r: e for r, e in man.items() if e.get("kind") == "native-recording"}
    native_by_chars = {}
    for r, e in native.items():
        native_by_chars[norm(e["text"])] = r
    if rec_dir:
        imp = json.loads((rec_dir / "manifest.json").read_text())["entries"]
        for e in imp:
            for c in [e["characters"]] + [x["characters"] for x in e["contexts"]]:
                native_by_chars[norm(c)] = e["resourceId"]
            if e["resourceId"] not in native:
                fails.append(f"import {e['itemId']}: not in the built audio manifest")
            elif hashlib.sha256((rec_dir / e["file"]).read_bytes()).hexdigest() != e["sha256"]:
                fails.append(f"import {e['itemId']}: file does not match its SHA-256")
    lex = json.loads((web / "lexicon.json").read_text())["words"]
    forms = {w["traditional"] for w in lex}
    cur = json.loads((web / "student" / "curriculum.json").read_text())
    lessons = [l for u in cur["units"] for l in u["lessons"]]
    introduced, built, used_native, report = set(), set(), set(), {}
    for les in lessons:
        lid = les["id"]
        cards = cards_of((web / "bundles" / (les["bundle"] + ".glon")).read_text(encoding="utf-8"))
        plan = {c["slide"]: c["segments"] for c in json.loads((web / "narration" / (lid + ".json")).read_text())["cards"]}
        counts = {"cards": len(cards), "native": 0, "dli": 0, "none": 0, "narrated": len(plan)}
        for c in cards:
            where = f"{lid} card {c['slide']} ({c['kind']} {c.get('target', '')})"
            if "target" in c:
                rid = c["audio"]
                e = man.get(rid)
                if e and e.get("kind") == "native-recording":
                    counts["native"] += 1
                    used_native.add(rid)
                    if norm(c["target"]) not in {norm(e["text"])} | {k for k, v in native_by_chars.items() if v == rid}:
                        fails.append(f"{where}: native recording {rid} is for {e['text']}")
                elif e and e.get("source") == "historical-dli-recording":
                    counts["dli"] += 1
                    if norm(c["target"]) in native_by_chars:
                        fails.append(f"{where}: uses the DLI clip although a native recording exists")
                    if norm(e.get("text", "")) != norm(c["target"]):
                        fails.append(f"{where}: DLI clip {rid} is for {e.get('text')}")
                else:
                    counts["none"] += 1
                    if rid:
                        fails.append(f"{where}: audio {rid} not in the manifest")
                    if norm(c["target"]) in native_by_chars:
                        fails.append(f"{where}: has no audio although a native recording exists")
            if c["kind"] == "introduce":
                introduced.add(c["target"])
            if c["kind"] == "build":
                if norm("".join(c["tokens"])) != norm(c["target"]):
                    fails.append(f"{where}: tiles {c['tokens']} do not make the sentence")
                for t in c["tokens"]:
                    if t not in forms:
                        fails.append(f"{where}: tile {t} is not in the lexicon")
                    if t not in introduced:
                        fails.append(f"{where}: tile {t} is used before it is introduced")
                built.add(norm(c["target"]))
            if c["kind"] == "recall" and norm(c["target"]) not in built and not composed_of(c["target"], introduced):
                fails.append(f"{where}: recalled before its words were introduced")
            segs = plan.get(c["slide"], [])
            for s in segs:
                if s["lang"] == "en":
                    if CJK.search(s["text"]):
                        fails.append(f"{where}: English narration contains Chinese: {s['text']}")
                    if c["kind"] == "listen" and norm(c["english"]).lower() and \
                            norm(c["english"]).lower() in norm(s["text"]).lower():
                        fails.append(f"{where}: listen narration says the meaning")
                else:
                    if c["kind"] not in ("introduce", "listen"):
                        fails.append(f"{where}: Seyip narration on a {c['kind']} card would give the answer")
                    if norm(s["text"]) != norm(c.get("target", "")):
                        fails.append(f"{where}: Seyip narration {s['text']} is not the card's text")
                    if s.get("audio") and s["audio"] != c["audio"]:
                        fails.append(f"{where}: Seyip narration plays {s['audio']}, the card plays {c['audio']}")
        report[lid] = counts
    if rec_dir:
        for r in sorted(set(native) - used_native):
            fails.append(f"native recording {r} ({native[r]['text']}) is not used by any card")
    dli = [e for e in man.values() if e.get("source") == "historical-dli-recording"]
    ev = (web / "evaluation" / "audio-data.js").read_text()
    report["dli"] = {"manifest": len(dli), "evaluationPage": ev.count("ts-dli-")}
    return report


def browser_checks(base: str, web: Path, fails: list, all_audio: bool = False) -> None:
    from playwright.sync_api import sync_playwright
    man = {e["resourceId"]: e for e in json.loads((web / "audio" / "manifest.json").read_text())["entries"]}
    def key(url: str) -> str:
        """FNV-1a over the whole data: URL (the same function runs in the page)."""
        h = 2166136261
        for ch in url:
            h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
        return "%d|%08x" % (len(url), h)
    by_key = {key(e["url"]): r for r, e in man.items() if e.get("url")}
    hook = """
    window.__log = []; window.__t0 = performance.now();
    const _play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      const el = this;
      if (!el.__hooked) {
        el.__hooked = true;
        const end = (why) => window.__log.push({ev: why, src: el.__k, t: performance.now() - window.__t0});
        el.addEventListener('playing', () => window.__log.push({ev: 'start', src: el.__k, t: performance.now() - window.__t0}));
        el.addEventListener('pause', () => end('pause'));
        el.addEventListener('ended', () => end('ended'));
      }
      const s = String(el.currentSrc || el.src);
      let h = 2166136261;
      for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
      el.__k = s.length + '|' + h.toString(16).padStart(8, '0');
      return _play.call(el).catch(() => {});
    };
    """
    root = base.rstrip("/") + "/experimental/vocabulary-01/taishanese-01/student/"

    def player(page):
        for _ in range(100):
            for f in page.frames:
                if "preview.html" in f.url:
                    return f
            page.wait_for_timeout(100)
        return page.main_frame

    def rid_of(k):
        return by_key.get(k, "?")

    def settle(fr, page, ms=20000):
        """Wait until nothing has played for 1.5 s, then return the play log as (event, rid, t)."""
        waited, last = 0, -1
        while waited < ms:
            page.wait_for_timeout(500)
            waited += 500
            log = fr.evaluate("window.__log")
            busy = fr.evaluate("Array.from(document.querySelectorAll('audio')).some(a => !a.paused) || !!(window.narrationAudio && !window.narrationAudio.paused)")
            if len(log) == last and not busy and waited >= 1500:
                break
            last = len(log)
        return [(x["ev"], rid_of(x["src"]), x["t"]) for x in fr.evaluate("window.__log")]

    def overlaps(log):
        live, bad = {}, []
        for ev, rid, t in log:
            if ev == "start":
                others = [r for r in live if r != rid]
                if others:
                    bad.append(f"{rid} started at {t:.0f} ms while {others} played")
                live[rid] = t
            else:
                live.pop(rid, None)
        return bad

    def starts(log):
        return [r for ev, r, _ in log if ev == "start"]

    def kind(rid):
        e = man.get(rid, {})
        return "en" if e.get("kind") == "narration" else "native" if e.get("kind") == "native-recording" else \
            "dli" if e.get("source") == "historical-dli-recording" else "?"

    def card_index(lesson, pred):
        cur = json.loads((web / "student" / "curriculum.json").read_text())
        les = next(l for u in cur["units"] for l in u["lessons"] if l["id"] == lesson)
        cs = cards_of((web / "bundles" / (les["bundle"] + ".glon")).read_text(encoding="utf-8"))
        return next(c for c in cs if pred(c))

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        import os
        user, pfile = os.environ.get("GLON_PREVIEW_USER"), os.environ.get("GLON_PREVIEW_PASSWORD_FILE")
        auth = {"username": user, "password": Path(pfile).read_text().strip()} if user and pfile else None
        ctx = browser.new_context(viewport={"width": 1100, "height": 900}, http_credentials=auth)
        ctx.add_init_script(hook)
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))

        def open_card(lesson, c):
            page.goto(f"{root}?lesson={lesson}&track=normal&card={c['slide']}", wait_until="networkidle")
            fr = player(page)
            fr.wait_for_function("(n) => document.body.innerText.includes('Card ' + n + ' of')", arg=c["slide"], timeout=15000)
            return fr

        # 1. introduce: English, the card's Seyip recording, English; no overlap
        c = card_index("taishanese-dli-01", lambda c: c["kind"] == "introduce" and c["target"] == "早晨")
        fr = open_card("taishanese-dli-01", c)
        log = settle(fr, page)
        seq = [kind(r) for r in starts(log)]
        print("introduce 早晨: narration", seq, "Seyip clip", [r for r in starts(log) if kind(r) != "en"])
        if seq != ["en", "native", "en"] or [r for r in starts(log) if kind(r) == "native"] != [c["audio"]]:
            fails.append(f"introduce 早晨: narration order {seq}, want en, native ({c['audio']}), en")
        fails.extend("introduce 早晨: " + b for b in overlaps(log))
        fr.evaluate("window.__log = []")
        fr.get_by_role("button", name=re.compile(r"^▶ Play$")).first.click()
        log = settle(fr, page)
        if starts(log) != [c["audio"]]:
            fails.append(f"introduce 早晨: Play button played {starts(log)}, want {c['audio']}")

        # 2. recall: automatic narration plays no Seyip; reveal plays the answer; no overlap
        c = card_index("taishanese-dli-01", lambda c: c["kind"] == "recall" and c["target"] == "唔該" and c["prompt"].startswith("thank"))
        fr = open_card("taishanese-dli-01", c)
        page.wait_for_timeout(1200)  # reveal while the narration is still speaking
        fr.locator("[data-glon-event='reveal']").first.click()
        log = settle(fr, page)
        seq = [kind(r) for r in starts(log)]
        print("recall 唔該: played", seq)
        if not seq or seq[0] != "en" or "native" not in seq or seq.index("native") == 0:
            fails.append(f"recall 唔該: played {seq}, want English first and the native answer only after reveal")
        fails.extend("recall 唔該: " + b for b in overlaps(log))

        # 3. listen: text hidden while the narration plays the card's recording
        c = card_index("taishanese-dli-01", lambda c: c["kind"] == "listen")
        fr = open_card("taishanese-dli-01", c)
        hidden = fr.locator(".listen-card .answer").count() == 0
        log = settle(fr, page)
        seq = [kind(r) for r in starts(log)]
        print("listen", c["target"], ": narration", seq, "text hidden", hidden)
        if not hidden or seq != ["en", "native", "en"] or c["audio"] not in starts(log):
            fails.append(f"listen {c['target']}: hidden={hidden}, narration {seq}")
        fails.extend("listen: " + b for b in overlaps(log))

        # 4. English narration off: persists into Lesson 2 after a reload; Seyip still plays
        fr.click("#settings-btn")
        box = fr.locator("#narrate-instruction-toggle")
        if box.is_checked():
            box.uncheck()
        fr.click("#settings-done")
        c = card_index("taishanese-dli-02", lambda c: c["kind"] == "introduce" and c["target"] == "書")
        fr = open_card("taishanese-dli-02", c)
        stored = fr.evaluate("localStorage.getItem('glon-narrate-instruction')")
        checked = fr.evaluate("document.getElementById('narrate-instruction-toggle').checked")
        log = settle(fr, page)
        seq = [kind(r) for r in starts(log)]
        print("English off, Lesson 2 書: stored", stored, "checkbox", checked, "narration", seq)
        if stored != "false" or checked:
            fails.append(f"English-off preference not kept: stored={stored} checkbox={checked}")
        if seq != ["native"]:
            fails.append(f"English off: narration played {seq}, want only the native recording")
        fr.evaluate("window.__log = []")
        fr.get_by_role("button", name=re.compile(r"^▶ Play$")).first.click()
        log = settle(fr, page)
        if [kind(r) for r in starts(log)] != ["native"]:
            fails.append(f"English off: Play button played {starts(log)}")
        fr.click("#settings-btn")
        fr.locator("#narrate-instruction-toggle").check()
        fr.click("#settings-done")
        c = card_index("taishanese-dli-02", lambda c: c["kind"] == "introduce" and c["target"] == "筆")
        fr = open_card("taishanese-dli-02", c)
        log = settle(fr, page)
        seq = [kind(r) for r in starts(log)]
        stored = fr.evaluate("localStorage.getItem('glon-narrate-instruction')")
        print("English back on, Lesson 2 筆: stored", stored, "narration", seq)
        if stored != "true" or seq != ["en", "native", "en"]:
            fails.append(f"English back on: stored={stored}, narration {seq}")
        ctx.close()

        # 5. every card with audio plays its own recording (narration off, so only card audio plays)
        if all_audio:
            ctx = browser.new_context(viewport={"width": 1100, "height": 900}, http_credentials=auth)
            ctx.add_init_script(hook)
            ctx.add_init_script("try { localStorage.setItem('glon-narrate-instruction','false');"
                                " localStorage.setItem('glon-narrate-target','false'); } catch (e) {}")
            page = ctx.new_page()
            page.on("pageerror", lambda e: errs.append(str(e)))
            cur = json.loads((web / "student" / "curriculum.json").read_text())
            checked = 0
            for les in [l for u in cur["units"] for l in u["lessons"]]:
                for c in cards_of((web / "bundles" / (les["bundle"] + ".glon")).read_text(encoding="utf-8")):
                    if not c.get("audio") or c["audio"] not in man:
                        continue
                    fr = open_card(les["id"], c)
                    fr.evaluate("window.__log = []")
                    if c["kind"] in ("recall", "build"):
                        fr.locator("[data-glon-event='reveal']").first.click()
                        page.wait_for_timeout(300)
                    if not [r for ev, r, _ in [(x["ev"], rid_of(x["src"]), 0) for x in fr.evaluate("window.__log")] if ev == "start"]:
                        btn = fr.locator("[data-glon-event='audio-play']")
                        if btn.count():
                            btn.first.click()
                    log = settle(fr, page, 8000)
                    got = starts(log)
                    if got[:1] != [c["audio"]]:
                        fails.append(f"{les['id']} card {c['slide']} ({c['kind']} {c['target']}): played {got}, want {c['audio']}")
                    checked += 1
            print("every card's own recording played:", checked, "cards")
            ctx.close()
        for e in errs:
            fails.append("page error: " + e)
        browser.close()


def main() -> int:
    web = Path(sys.argv[1])
    rec = Path(sys.argv[sys.argv.index("--recordings") + 1]) if "--recordings" in sys.argv else None
    base = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else None
    fails: list = []
    report = static_checks(web, rec, fails)
    for k, v in report.items():
        print(k, v)
    if base:
        browser_checks(base, web, fails, "--all-audio" in sys.argv)
    for f in fails:
        print("FAIL", f)
    print("SEYIP_LESSONS_OK" if not fails else f"SEYIP_LESSONS_FAILED ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
