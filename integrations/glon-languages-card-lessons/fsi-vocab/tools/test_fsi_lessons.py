#!/usr/bin/env python3
"""Checks for the vocabulary-first FSI lessons in a built preview tree.

  test_fsi_lessons.py BASE_URL WEB_DIR [--lessons ID,ID] [--browser-lessons PREFIX,PREFIX]
                      [--mobile] [--static-only] [--narration]

Static checks (always):
  - each overlay lesson is in the curriculum, its bundle loads within the cell cap,
    and its narration sidecar matches the bundle (FNV-1a hash);
  - English narration has audio and no Han characters; Cantonese narration
    segments are only on introduce and listen cards and play that card's own
    recording; recall and build narration never contains the answer;
  - every card's audio resolves (manifest id, or lexicon id with audio) or is in
    the tutor recording queue;
  - token alignment: surfaces join to the target; every word has a lexicon entry
    with one Jyutping syllable per character and tones 1-6;
  - every word in a build, recall or listen target was introduced earlier
    (foundation lessons, an earlier session, or earlier in this session).
Browser checks (every card; desktop, or phone size with --mobile):
  - the card counter, no page or console errors, no sideways scroll on a phone;
  - recall: the answer is hidden until reveal, then shown, and its own recording
    plays when it has one; listen: the text is hidden, Play plays its recording;
    introduce: Play plays the word's own recording;
  - with --narration: narration order (English, the card's Cantonese, English)
    and no overlap, and the English-narration switch persisting across lessons
    without silencing the Cantonese.
BASE_URL serves WEB_DIR at /experimental/vocabulary-01/.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsivocab  # noqa: E402

CARD = re.compile(r'^\s*(introduce|recall|build|listen|explain|character|review)\b(.*)$')
NARRATE = re.compile(r'^\s*narrate\s+\[(.*)\]\s*$')
SEG = re.compile(r'"((?:[^"\\]|\\.)*)"')
HAN = re.compile(r"[\u3400-\u9fff]")
JYUT = re.compile(r"^[a-z]+[1-6]$")
OVERLAY = Path(__file__).resolve().parent.parent / "overlay"
QUEUE = Path(__file__).resolve().parent.parent / "recording-queue" / "queue.json"
HOOK = """
window.__played = []; window.__log = []; window.__t0 = performance.now();
const _play = HTMLMediaElement.prototype.play;
HTMLMediaElement.prototype.play = function () {
  const el = this, s = String(el.currentSrc || el.src);
  window.__played.push(s);
  if (!el.__hooked) {
    el.__hooked = true;
    const ev = (why) => window.__log.push({ev: why, src: String(el.currentSrc || el.src), t: performance.now() - window.__t0});
    el.addEventListener('playing', () => ev('start'));
    el.addEventListener('pause', () => ev('pause'));
    el.addEventListener('ended', () => ev('ended'));
  }
  return _play.call(el).catch(() => {});
};
"""


def unesc(s):
    return s.replace('\\"', '"').replace("\\\\", "\\")


def cards_of(src):
    out, slide = [], 0
    for line in src.splitlines():
        m = CARD.match(line)
        if m:
            slide += 1
            kind, rest = m.groups()
            tiles = SEG.findall(rest.partition("]")[0]) if kind == "build" else []
            strs = [unesc(x) for x in SEG.findall(rest.partition("]")[2] if kind == "build" else rest)]
            c = {"slide": slide, "kind": kind, "strs": strs, "tiles": [unesc(t) for t in tiles], "narr": []}
            if kind == "introduce":
                c.update(target=strs[0], audio=strs[3])
            elif kind == "recall":
                c.update(prompt=strs[0], target=strs[1], audio=strs[3])
            elif kind == "build":
                c.update(target=strs[0], audio=strs[2])
            elif kind == "listen":
                c.update(target=strs[0], audio=strs[2])
            elif kind == "character":
                c.update(target=strs[0])
            out.append(c)
            continue
        m = NARRATE.match(line)
        if m and out:
            out[-1]["narr"] = [unesc(x) for x in SEG.findall(m.group(1))]
    return out


def static_checks(web: Path, lessons, fails):
    lex = json.loads((web / "lexicon.json").read_text(encoding="utf-8"))
    words = {w["id"]: w for w in lex["words"]}
    man = {e["resourceId"]: e for e in json.loads((web / "audio" / "manifest.json").read_text())["entries"]}
    queued = {fsivocab.norm(x["text"]) for x in json.loads(QUEUE.read_text(encoding="utf-8"))["items"]}
    cur = json.loads((web / "student" / "curriculum.json").read_text(encoding="utf-8"))
    in_cur = {l["id"] for u in cur["units"] for l in u["lessons"]}
    order = [l["id"] for u in cur["units"] for l in u["lessons"]]
    # what the learner knows before each lesson: foundation words + everything introduced earlier
    import importlib.util
    spec = importlib.util.spec_from_file_location("fk", OVERLAY.parent / "plans" / "foundation_known.py")
    fk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fk)
    base = fsivocab.Base(web)
    known = set(fk.known(base))
    resolved = {}
    stats = {"cards": 0, "audio": 0, "queued": 0}
    for lid in lessons:
        if lid not in in_cur:
            fails.append(f"{lid}: not in curriculum")
            continue
        m16 = re.match(r"fsi-original-(\d\d)-", lid)
        if m16 and int(m16.group(1)) >= 16:   # FSI 16 Session 1 is known from chapter 16 on, as in the generator
            known |= set(fk.known(base, upto=16))
        src = (web / "bundles" / (lid + ".glon")).read_text(encoding="utf-8")
        cs = cards_of(src)
        plan = json.loads((web / "narration" / (lid + ".json")).read_text(encoding="utf-8"))
        if plan["bundleHash"] != fsivocab.bundle_hash(src):
            fails.append(f"{lid}: sidecar hash {plan['bundleHash']} != bundle {fsivocab.bundle_hash(src)}")
        by_slide = {c["slide"]: c for c in plan["cards"]}
        align = lex["lessons"].get(lid, {}).get("phrases", {})
        for c in cs:
            stats["cards"] += 1
            k, s = c["kind"], c["slide"]
            a = c.get("audio")
            if a is not None:
                r = a if a in man else (words.get(a, {}).get("audio") if words.get(a, {}).get("audio") in man else "")
                resolved[(lid, s)] = r
                if r:
                    stats["audio"] += 1
                elif fsivocab.norm(c["target"]) in queued:
                    stats["queued"] += 1
                else:
                    fails.append(f"{lid} card {s}: no recording for {c['target']} and not in the recording queue")
            for seg in c["narr"]:
                lang, _, text = seg.partition(":")
                if lang == "en" and HAN.search(text):
                    fails.append(f"{lid} card {s}: Han in English narration")
                if lang == "yue" and k not in ("introduce", "listen"):
                    fails.append(f"{lid} card {s}: Cantonese narration on a {k} card (could give the answer away)")
                if lang == "yue" and text != c.get("target"):
                    fails.append(f"{lid} card {s}: Cantonese narration {text} is not the card's own expression")
            ps = by_slide.get(s, {}).get("segments", [])
            for seg in ps:
                if seg["lang"] == "en" and seg.get("audio") not in man:
                    fails.append(f"{lid} card {s}: English narration without audio: {seg['text']}")
                if seg["lang"] != "en" and seg.get("audio") != resolved.get((lid, s)):
                    fails.append(f"{lid} card {s}: Cantonese narration plays {seg.get('audio')}, card has {resolved.get((lid, s))}")
            if k in ("introduce", "recall", "build", "listen", "character"):
                ph = align.get(str(s))
                if not ph:
                    fails.append(f"{lid} card {s}: no token alignment")
                    continue
                if "".join(t["surface"] for t in ph["tokens"]) != c["target"]:
                    fails.append(f"{lid} card {s}: alignment does not join to {c['target']}")
                for t in ph["tokens"]:
                    if not t["lexId"]:
                        continue
                    w = words.get(t["lexId"])
                    if not w:
                        fails.append(f"{lid} card {s}: {t['lexId']} not in lexicon")
                        continue
                    syl = [x for x in re.split(r"[\s,.!?;:…—]+", w["jyutping"]) if x]
                    if len(syl) != len(HAN.findall(w["traditional"])) or not all(JYUT.match(x) for x in syl):
                        fails.append(f"{lid} card {s}: {w['traditional']} Jyutping {w['jyutping']!r}")
                if k in ("build", "listen") or (k == "recall" and len(ph["tokens"]) > 1):
                    new = [t["surface"] for t in ph["tokens"] if t["lexId"] and t["surface"] not in known]
                    if new:
                        fails.append(f"{lid} card {s}: {c['target']} uses {new} before they are introduced")
                if k == "introduce":
                    known.add(c["target"])
    print(f"static: {len(lessons)} lessons, {stats['cards']} cards; card audio: {stats['audio']} with a recording, "
          f"{stats['queued']} waiting for the tutor (all in the queue)")
    return resolved, man


def player(page):
    for _ in range(100):
        for f in page.frames:
            if "preview.html" in f.url:
                return f
        page.wait_for_timeout(100)
    return page.main_frame


def browser_checks(base, web, lessons, resolved, man, mobile, narration, fails):
    from playwright.sync_api import sync_playwright
    root = base.rstrip("/") + "/experimental/vocabulary-01/student/"
    url_of = {r: e["url"].split("?")[0] for r, e in man.items() if e.get("url")}

    def played_rids(fr):
        out = []
        for s in fr.evaluate("window.__played"):
            path = s.split("?")[0]
            out.append(next((r for r, u in url_of.items() if path.endswith("/" + u)), path))
        return out

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1100, "height": 900},
                                  is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(HOOK)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)

        def open_card(lid, n):
            page.goto(f"{root}?lesson={lid}&track=normal&card={n}", wait_until="networkidle")
            fr = player(page)
            fr.wait_for_function("(n) => document.body.innerText.includes('Card ' + n + ' of')", arg=n, timeout=20000)
            return fr

        # all cards: settle narration quickly by switching it off for the sweep
        fr0 = open_card(lessons[0], 1)
        fr0.evaluate("localStorage.setItem('glon-narrate-instruction','false'); localStorage.setItem('glon-narrate-target','false')")
        for lid in lessons:
            src = (web / "bundles" / (lid + ".glon")).read_text(encoding="utf-8")
            cs = cards_of(src)
            total, played_ok, with_audio = len(cs), 0, 0
            for c in cs:
                n = c["slide"]
                errors.clear()
                if os.environ.get("FSI_TEST_TRACE"):
                    print(f"  .. {lid} card {n} {c['kind']}", flush=True)
                try:
                    fr = open_card(lid, n)
                except Exception as e:
                    fails.append(f"{lid} card {n}: did not open ({str(e)[:80]})")
                    continue
                text = fr.inner_text("body")
                m = re.search(r"Card (\d+) of (\d+)", text)
                if not m or int(m.group(2)) != total:
                    fails.append(f"{lid} card {n}: counter {m.group(0) if m else 'missing'} (want of {total})")
                if mobile and fr.evaluate("document.scrollingElement.scrollWidth - window.innerWidth") > 0:
                    fails.append(f"{lid} card {n}: scrolls sideways at phone width")
                want = resolved.get((lid, n), "")
                k = c["kind"]
                if k in ("recall", "listen"):
                    if c["target"] in text:
                        fails.append(f"{lid} card {n}: {k} shows the answer {c['target']} before reveal")
                    fr.evaluate("window.__played = []")
                    if k == "listen":
                        fr.get_by_role("button", name=re.compile(r"Play")).first.click()
                        page.wait_for_timeout(500)
                    rv = fr.locator("[data-glon-event='reveal']")
                    if not rv.count():
                        fails.append(f"{lid} card {n}: no reveal control on a {k} card")
                    else:
                        rv.first.click()
                        page.wait_for_timeout(600)
                        if c["target"] not in fr.inner_text("body"):
                            fails.append(f"{lid} card {n}: reveal did not show {c['target']}")
                    if k == "recall" and want:
                        pb = fr.get_by_role("button", name=re.compile(r"^▶ Play|Play answer"))
                        if not [r for r in played_rids(fr) if r == want] and pb.count():
                            pb.first.click()
                            page.wait_for_timeout(500)
                elif k == "introduce":
                    fr.evaluate("window.__played = []")
                    pb = fr.get_by_role("button", name=re.compile(r"^▶ Play"))
                    if pb.count():
                        pb.first.click()
                        page.wait_for_timeout(500)
                    elif want:
                        fails.append(f"{lid} card {n}: no Play button on a word with a recording")
                if want and k in ("introduce", "recall", "listen"):
                    with_audio += 1
                    got = played_rids(fr)
                    if want in got:
                        played_ok += 1
                    else:
                        fails.append(f"{lid} card {n}: {k} {c['target']} played {got}, want {want}")
                for e in errors:
                    if "[prompt-roles]" not in e:
                        fails.append(f"{lid} card {n}: {e}")
            print(f"{lid}: {total} cards opened ({'phone' if mobile else 'desktop'}); own recording played on "
                  f"{played_ok}/{with_audio} cards that have one", flush=True)

        if narration:
            narration_checks(page, open_card, lessons, web, resolved, man, played_rids, fails)
        ctx.close()
        browser.close()


def narration_checks(page, open_card, lessons, web, resolved, man, played_rids, fails):
    kind = lambda r: "en" if man.get(r, {}).get("lang") == "en" else "yue"
    url_of = {r: e["url"].split("?")[0] for r, e in man.items() if e.get("url")}

    def settle(fr, ms=25000):
        waited, last = 0, -1
        while waited < ms:
            page.wait_for_timeout(500)
            waited += 500
            n = len(fr.evaluate("window.__log"))
            busy = fr.evaluate("Array.from(document.querySelectorAll('audio')).some(a => !a.paused) || "
                               "!!(window.narrationAudio && !window.narrationAudio.paused)")
            if n == last and not busy and waited >= 1500:
                break
            last = n
        out = []
        for x in fr.evaluate("window.__log"):
            path = x["src"].split("?")[0]
            rid = next((r for r, u in url_of.items() if path.endswith("/" + u)), path)
            out.append((x["ev"], rid, x["t"]))
        return out

    def overlaps(log):
        live, bad = {}, []
        for ev, rid, t in log:
            if ev == "start":
                if [r for r in live if r != rid]:
                    bad.append(f"{rid} started while {list(live)} played")
                live[rid] = t
            else:
                live.pop(rid, None)
        return bad

    starts = lambda log: [r for ev, r, _ in log if ev == "start"]
    fr = open_card(lessons[0], 1)
    fr.evaluate("localStorage.setItem('glon-narrate-instruction','true'); localStorage.setItem('glon-narrate-target','true')")
    picked = {}
    for lid in lessons:
        for c in cards_of((web / "bundles" / (lid + ".glon")).read_text(encoding="utf-8")):
            if resolved.get((lid, c["slide"])) and c["kind"] in ("introduce", "listen", "recall"):
                picked.setdefault(c["kind"], (lid, c))
    for k, (lid, c) in sorted(picked.items()):
        fr = open_card(lid, c["slide"])  # the init hook starts a fresh log on each page load
        if k == "recall":
            page.wait_for_timeout(1500)
            fr.locator("[data-glon-event='reveal']").first.click()
        log = settle(fr)
        seq = [kind(r) for r in starts(log)]
        want = resolved[(lid, c["slide"])]
        print(f"narration {k} {lid} card {c['slide']} {c['target']}: {seq}")
        if k in ("introduce", "listen") and (seq[:1] != ["en"] or want not in starts(log) or seq[-1:] != ["en"]):
            fails.append(f"narration {k} {lid}/{c['slide']}: order {seq}, want English, {want}, English")
        if k == "recall" and (not seq or seq[0] != "en" or want not in starts(log)
                              or starts(log).index(want) < seq.index("en")):
            fails.append(f"narration recall {lid}/{c['slide']}: {seq}; the answer must come only after reveal")
        fails.extend(f"narration {k} {lid}/{c['slide']}: " + b for b in overlaps(log))
    # English narration off: persists into another lesson; Cantonese still plays
    lid, c = picked["introduce"]
    fr = open_card(lid, c["slide"])
    fr.click("#settings-btn")
    box = fr.locator("#narrate-instruction-toggle")
    if box.is_checked():
        box.uncheck()
    fr.click("#settings-done")
    other = next((l for l in lessons if l != lid), lid)
    oc = next((x for x in cards_of((web / "bundles" / (other + ".glon")).read_text(encoding="utf-8"))
               if x["kind"] == "introduce" and resolved.get((other, x["slide"]))), c)
    fr = open_card(other if oc is not c else lid, oc["slide"])
    fr.evaluate("window.__log = []; window.__played = []")
    stored = fr.evaluate("localStorage.getItem('glon-narrate-instruction')")
    log = settle(fr)
    seq = [kind(r) for r in starts(log)]
    fr.get_by_role("button", name=re.compile(r"^▶ Play")).first.click()
    page.wait_for_timeout(800)
    got = played_rids(fr)
    print(f"English narration off: stored {stored}, automatic {seq}, Play {got[-1:]} ")
    if stored != "false" or "en" in seq or resolved[(other if oc is not c else lid, oc["slide"])] not in got:
        fails.append(f"English-off: stored {stored}, played {seq}, Play gave {got}")
    fr.click("#settings-btn")
    fr.locator("#narrate-instruction-toggle").check()
    fr.click("#settings-done")


def main() -> int:
    base, web = sys.argv[1], Path(sys.argv[2])
    args = sys.argv[3:]
    ov = json.loads((OVERLAY / "curriculum-overlay.json").read_text(encoding="utf-8"))
    ours = {l["id"] for u in ov["units"] + ov.get("extend", []) for l in u["lessons"]}
    cur = json.loads((web / "student" / "curriculum.json").read_text(encoding="utf-8"))
    lessons = [l["id"] for u in cur["units"] for l in u["lessons"] if l["id"] in ours]   # course order
    missing = ours - set(lessons)
    if missing:
        print("FAIL overlay lessons not in the built curriculum:", sorted(missing))
        return 1
    if "--lessons" in args:
        want = args[args.index("--lessons") + 1].split(",")
        lessons = [l for l in lessons if l in want or any(l.startswith(w) for w in want)]
    fails = []
    resolved, man = static_checks(web, lessons, fails)
    blessons = lessons
    if "--browser-lessons" in args:   # browser part only; the static checks still see every lesson in order
        bw = args[args.index("--browser-lessons") + 1].split(",")
        blessons = [l for l in lessons if any(l.startswith(w) for w in bw)]
    if "--static-only" not in args:
        browser_checks(base, web, blessons, resolved, man, "--mobile" in args, "--narration" in args, fails)
    for f in fails:
        print("FAIL", f)
    print("FSI_VOCAB_LESSONS_OK" if not fails else f"FSI_VOCAB_LESSONS_FAILED ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
