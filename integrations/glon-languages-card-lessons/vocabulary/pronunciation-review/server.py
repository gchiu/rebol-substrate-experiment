#!/usr/bin/env python3
"""Teacher pronunciation-review persistence service (isolated preview only).

Bound to loopback by default and reverse-proxied by the preview Caddy under
/pronunciation-review/api/. Reads/writes the isolated preview lexicon.json and
pronunciation-decisions.json atomically. Does not touch the live classroom.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REVIEW_ID = "GL-LANGUAGES-PRONUNCIATION-REVIEW-01"
PUNCT = ",.;:!?，。！？；：、—–-()[]「」『』…“”‘’\"'"
HAN = re.compile(r"[\u3400-\u9fff]")
SYLLABLE = re.compile(r"^[a-z]+[1-6]$")
TOKEN_RE = re.compile(r"^([^A-Za-z0-9]*)([A-Za-z0-9]+)([^A-Za-z0-9]*)$")
LOCK = threading.Lock()


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clip(s):
    return (s or "").strip(PUNCT)


def syllables(jyutping):
    out = []
    for tok in re.split(r"\s+", (jyutping or "").strip()):
        tok = clip(tok)
        if tok and re.search(r"[A-Za-z]", tok):
            out.append(tok)
    return out


def token_parts(raw):
    m = TOKEN_RE.match(raw)
    if not m:
        return {"prefix": "", "syllable": "", "suffix": raw}
    return {"prefix": m.group(1), "syllable": m.group(2), "suffix": m.group(3)}


def contextual_tokens(jyutping, chars):
    raw_tokens = [t for t in re.split(r"\s+", (jyutping or "").strip()) if t]
    tokens = []
    ci = 0
    for raw in raw_tokens:
        parts = token_parts(raw)
        syll = clip(parts["syllable"])
        if syll and re.search(r"[A-Za-z]", syll):
            ch = chars[ci] if ci < len(chars) else None
            base = clean_char_jyutping(ch) if ch else ""
            tokens.append({
                "text": raw,
                "prefix": parts["prefix"],
                "syllable": syll,
                "suffix": parts["suffix"],
                "charIndex": ci if ch else None,
                "char": ch.get("char") if ch else None,
                "baseReading": base,
                "contextualReading": syll,
                "differs": bool(ch and base != syll),
            })
            ci += 1
        else:
            tokens.append({
                "text": raw, "prefix": "", "syllable": "", "suffix": raw,
                "charIndex": None, "char": None, "baseReading": "",
                "contextualReading": "", "differs": False,
            })
    return tokens


def clean_char_jyutping(c):
    return clip((c or {}).get("jyutping"))


def replace_syllable(jyutping, char_index, new_syllable):
    """Replace the char_index-th letter-syllable in a sentence Jyutping string."""
    pieces = []
    ci = 0
    replaced = False
    for raw in re.split(r"\s+", (jyutping or "").strip()):
        if not raw:
            continue
        parts = token_parts(raw)
        clean = clip(parts["syllable"])
        if clean and re.search(r"[A-Za-z]", clean):
            if ci == char_index:
                raw = parts["prefix"] + new_syllable + parts["suffix"]
                replaced = True
            ci += 1
        pieces.append(raw)
    if not replaced:
        raise ValueError("charIndex %d not found in Jyutping" % char_index)
    return " ".join(pieces)


def parse_han_chars(traditional):
    return HAN.findall(traditional or "")


class Store:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.lexicon_path = os.path.join(self.root, "lexicon.json")
        self.manifest_path = os.path.join(self.root, "audio", "manifest.json")
        self.decisions_path = os.path.join(self.root, "pronunciation-decisions.json")
        self.review_dir = os.path.join(self.root, "pronunciation-review")
        os.makedirs(self.review_dir, exist_ok=True)

    def load(self):
        with open(self.lexicon_path, encoding="utf-8") as f:
            lex = json.load(f)
        with open(self.manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
        return lex, manifest

    def save(self, lex, manifest):
        # Atomic lexicon write.
        tmp = self.lexicon_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(lex, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, self.lexicon_path)
        decisions = {
            "schema": "glon-pronunciation-decisions",
            "version": 1,
            "reviewId": REVIEW_ID,
            "updatedAt": now_utc(),
            "entries": {},
        }
        for w in lex.get("words", []):
            pr = w.get("pronunciationReview")
            if pr and pr.get("decisions"):
                decisions["entries"][w["id"]] = {
                    "status": pr.get("status"),
                    "reviewId": pr.get("reviewId", REVIEW_ID),
                    "reviewedBy": pr.get("reviewedBy", ""),
                    "reviewedAt": pr.get("reviewedAt", ""),
                    "originalJyutping": pr.get("originalJyutping", ""),
                    "jyutping": w.get("jyutping", ""),
                    "decisions": pr.get("decisions", []),
                }
        for path in (self.decisions_path, os.path.join(self.review_dir, "decisions.json")):
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(decisions, f, ensure_ascii=False, indent=2)
                f.write("\n")
            os.replace(tmp, path)
        return decisions


def resolve_audio(word, words_by_surface, manifest, manifest_by_text):
    ref = word.get("audio") or word.get("traditional") or ""
    entry = manifest.get(ref)
    if not entry:
        w = words_by_surface.get(ref)
        if w and w.get("audio") in manifest:
            entry = manifest[w["audio"]]
        elif w and w.get("traditional") in manifest:
            entry = manifest[w["traditional"]]
    if not entry:
        entry = manifest_by_text.get(word.get("traditional"))
    if not entry:
        return {"resourceId": "", "url": ""}
    ver = entry.get("generatedAt") or entry.get("revision") or ""
    url = "/" + entry.get("url", "")
    if ver:
        url += ("&" if "?" in url else "?") + "v=" + ver
    return {"resourceId": entry.get("resourceId", ""), "url": url}


def find_decision(word, char_index, contextual, base):
    pr = word.get("pronunciationReview") or {}
    for d in reversed(pr.get("decisions", [])):
        if d.get("charIndex") == char_index and d.get("contextualReading") == contextual:
            return d
        # a corrected decision whose result is still different from base keeps
        # the same charIndex; match by char/base/index when contextual changed
        if d.get("charIndex") == char_index and d.get("baseReading") == base and \
                d.get("decision") == "corrected" and d.get("resultReading") == contextual:
            return d
    return None


def entry_payload(word, words_by_surface, manifest, manifest_by_text, words_by_id):
    trad = word.get("traditional", "")
    chars = word.get("characters") or []
    han = parse_han_chars(trad)
    base_readings = [clean_char_jyutping(c) for c in chars]
    ctx_sylls = syllables(word.get("jyutping", ""))
    tokens = contextual_tokens(word.get("jyutping", ""), chars)
    diffs = []
    if len(base_readings) == len(ctx_sylls):
        for i, (c, base, ctx) in enumerate(zip(chars, base_readings, ctx_sylls)):
            if base != ctx:
                dec = find_decision(word, i, ctx, base)
                if dec and dec.get("decision") in ("accepted", "corrected", "deferred"):
                    decision = dec.get("decision")
                    corrected = dec.get("correctedReading")
                    reviewed_by = dec.get("reviewer", "")
                    reviewed_at = dec.get("reviewedAt", "")
                    note = dec.get("note", "")
                else:
                    decision, corrected, reviewed_by, reviewed_at, note = None, None, "", "", ""
                diffs.append({
                    "entryId": word["id"],
                    "charIndex": i,
                    "char": c.get("char"),
                    "baseReading": base,
                    "contextualReading": ctx,
                    "decision": decision,
                    "correctedReading": corrected,
                    "resultReading": corrected if decision == "corrected" else ctx,
                    "reviewer": reviewed_by,
                    "reviewedAt": reviewed_at,
                    "note": note,
                })
    # Chinese display segments preserving punctuation.
    char_parts = []
    hi = 0
    diff_indices = {d["charIndex"] for d in diffs}
    for ch in trad:
        if HAN.match(ch):
            idx = hi
            hi += 1
            char_parts.append({"text": ch, "charIndex": idx,
                               "differs": idx in diff_indices})
        else:
            char_parts.append({"text": ch, "charIndex": None, "differs": False})
    base_display = []
    if len(base_readings) == len(han):
        for i, (ch, base) in enumerate(zip(han, base_readings)):
            base_display.append({"char": ch, "reading": base,
                                 "differs": i in diff_indices})
    else:
        for i, c in enumerate(chars):
            base_display.append({"char": c.get("char"), "reading": base_readings[i],
                                 "differs": i in diff_indices})
    audio = resolve_audio(word, words_by_surface, manifest, manifest_by_text)
    decisions = (word.get("pronunciationReview") or {}).get("decisions", [])
    # review state for this entry given active diffs
    active_states = [d["decision"] for d in diffs]
    if not diffs:
        state = "reviewed" if decisions else "clean"
    elif any(s is None for s in active_states):
        state = "partial" if any(s is not None for s in active_states) else "pending"
    elif all(s == "deferred" for s in active_states):
        state = "deferred"
    elif all(s == "accepted" for s in active_states):
        state = "accepted"
    elif all(s == "corrected" for s in active_states):
        state = "corrected"
    else:
        state = "mixed"
    return {
        "id": word["id"],
        "traditional": trad,
        "contextualJyutping": word.get("jyutping", ""),
        "baseJyutping": " ".join(base_readings),
        "chars": chars,
        "charParts": char_parts,
        "contextualTokens": tokens,
        "baseReadings": base_display,
        "diffs": diffs,
        "reviewState": state,
        "audio": audio,
        "audioText": word.get("text", ""),
        "provenance": word.get("pronunciationReview"),
        "decisions": decisions,
    }


def build_state(root):
    with open(os.path.join(root, "lexicon.json"), encoding="utf-8") as f:
        lex = json.load(f)
    with open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    manifest_by_id = {e["resourceId"]: e for e in manifest.get("entries", [])}
    manifest_by_text = {}
    for e in manifest.get("entries", []):
        if e.get("text") and e["text"] not in manifest_by_text:
            manifest_by_text[e["text"]] = e
    words_by_surface = {}
    words_by_id = {}
    for w in lex.get("words", []):
        if w.get("id"):
            words_by_id[w["id"]] = w
        for key in ("traditional", "simplified"):
            if w.get(key) and w[key] not in words_by_surface:
                words_by_surface[w[key]] = w
    entries = {}
    groups = {}
    for w in lex.get("words", []):
        if w.get("pos") != "sentence" or not w.get("characters"):
            continue
        payload = entry_payload(w, words_by_surface, manifest_by_id, manifest_by_text, words_by_id)
        # Include entries with current discrepancies or prior pronunciation provenance.
        if not payload["diffs"] and not w.get("pronunciationReview"):
            continue
        entries[w["id"]] = payload
        for d in payload["diffs"]:
            key = "%s|%s|%s" % (d["char"], d["baseReading"], d["contextualReading"])
            g = groups.setdefault(key, {
                "key": key,
                "char": d["char"],
                "baseReading": d["baseReading"],
                "contextualReading": d["contextualReading"],
                "occurrences": [],
                "entryIds": [],
            })
            g["occurrences"].append({
                "entryId": w["id"],
                "charIndex": d["charIndex"],
                "decision": d["decision"],
                "correctedReading": d["correctedReading"],
                "reviewer": d["reviewer"],
                "reviewedAt": d["reviewedAt"],
            })
            if w["id"] not in g["entryIds"]:
                g["entryIds"].append(w["id"])
    group_list = []
    for g in groups.values():
        states = [o["decision"] for o in g["occurrences"]]
        g["occurrenceCount"] = len(g["occurrences"])
        g["entryCount"] = len(g["entryIds"])
        g["statusCounts"] = {
            "pending": sum(1 for s in states if s is None),
            "accepted": sum(1 for s in states if s == "accepted"),
            "corrected": sum(1 for s in states if s == "corrected"),
            "deferred": sum(1 for s in states if s == "deferred"),
        }
        g["pending"] = g["statusCounts"]["pending"] + g["statusCounts"]["deferred"]
        group_list.append(g)
    group_list.sort(key=lambda g: (-g["occurrenceCount"], g["key"]))
    # Decisions log (including corrected-to-base entries that left active groups).
    decisions_log = []
    for wid, payload in entries.items():
        if payload.get("provenance") and payload["provenance"].get("decisions"):
            decisions_log.append({
                "id": wid,
                "traditional": payload["traditional"],
                "contextualJyutping": payload["contextualJyutping"],
                "status": payload["provenance"].get("status", ""),
                "reviewedBy": payload["provenance"].get("reviewedBy", ""),
                "reviewedAt": payload["provenance"].get("reviewedAt", ""),
                "decisions": payload["provenance"].get("decisions", []),
            })
    active_entries = {wid for wid, p in entries.items() if p["diffs"]}
    all_decisions = [d for p in entries.values() for d in p["diffs"] if d["decision"]]
    stats = {
        "flaggedEntries": len(active_entries),
        "entriesWithProvenance": len(decisions_log),
        "occurrences": sum(len(p["diffs"]) for p in entries.values()),
        "groups": len(group_list),
        "pendingOccurrences": sum(1 for p in entries.values() for d in p["diffs"] if not d["decision"]),
        "acceptedOccurrences": sum(1 for p in entries.values() for d in p["diffs"] if d["decision"] == "accepted"),
        "correctedOccurrences": sum(1 for p in entries.values() for d in p["diffs"] if d["decision"] == "corrected"),
        "deferredOccurrences": sum(1 for p in entries.values() for d in p["diffs"] if d["decision"] == "deferred"),
    }
    return {
        "schema": "glon-pronunciation-review-state",
        "version": 1,
        "reviewId": REVIEW_ID,
        "generatedAt": now_utc(),
        "stats": stats,
        "groups": group_list,
        "entries": entries,
        "decisionsLog": decisions_log,
    }


def apply_decision(root, payload):
    action = payload.get("action")
    scope = payload.get("scope", "group")
    reviewer = str(payload.get("reviewer") or "Teacher").strip()[:80] or "Teacher"
    note = str(payload.get("note") or "").strip()[:500]
    corrected = str(payload.get("correctedReading") or "").strip()
    if action not in ("accept", "correct", "defer"):
        raise ValueError("invalid action")
    if action == "correct" and not SYLLABLE.match(corrected):
        raise ValueError("correctedReading must be a Jyutping syllable with tone 1-6 (for example gam2)")
    with open(os.path.join(root, "lexicon.json"), encoding="utf-8") as f:
        lex = json.load(f)
    words = lex.get("words", [])
    by_id = {w.get("id"): w for w in words}
    # Build current occurrences map grouped by signature.
    occurrences = []
    for w in words:
        if w.get("pos") != "sentence" or not w.get("characters"):
            continue
        base = [clean_char_jyutping(c) for c in w["characters"]]
        ctx = syllables(w.get("jyutping", ""))
        if len(base) != len(ctx):
            continue
        for i, (b, c) in enumerate(zip(base, ctx)):
            if b != c:
                char = w["characters"][i].get("char")
                occurrences.append({
                    "word": w, "entryId": w["id"], "charIndex": i,
                    "char": char, "baseReading": b, "contextualReading": c,
                    "groupKey": "%s|%s|%s" % (char, b, c),
                })
    targets = []
    if scope == "group":
        gkey = payload.get("groupKey", "")
        targets = [o for o in occurrences if o["groupKey"] == gkey]
        if not targets:
            raise ValueError("no unresolved occurrences for group")
    elif scope == "entry":
        eid = payload.get("entryId", "")
        gkey = payload.get("groupKey", "")
        if gkey:
            targets = [o for o in occurrences if o["entryId"] == eid and o["groupKey"] == gkey]
        else:
            ci = payload.get("charIndex")
            try:
                ci = int(ci)
            except Exception:
                raise ValueError("charIndex or groupKey required")
            targets = [o for o in occurrences if o["entryId"] == eid and o["charIndex"] == ci]
        if not targets:
            raise ValueError("no unresolved occurrence for entry")
    else:
        raise ValueError("invalid scope")
    stamp = now_utc()
    touched = set()
    for o in targets:
        w = o["word"]
        pr = w.get("pronunciationReview") or {}
        pr.setdefault("reviewId", REVIEW_ID)
        pr.setdefault("originalJyutping", w.get("jyutping", ""))
        pr.setdefault("decisions", [])
        # remove prior decision for same char index (replace decision)
        pr["decisions"] = [d for d in pr["decisions"] if d.get("charIndex") != o["charIndex"]]
        result = o["contextualReading"]
        corrected_reading = None
        if action == "correct":
            corrected_reading = corrected
            result = corrected
            w["jyutping"] = replace_syllable(w["jyutping"], o["charIndex"], corrected)
        decision = {
            "charIndex": o["charIndex"],
            "char": o["char"],
            "baseReading": o["baseReading"],
            "contextualReading": o["contextualReading"],
            "decision": {"accept": "accepted", "correct": "corrected", "defer": "deferred"}[action],
            "correctedReading": corrected_reading,
            "resultReading": result,
            "groupKey": o["groupKey"],
            "reviewer": reviewer,
            "reviewedAt": stamp,
            "note": note,
        }
        pr["decisions"].append(decision)
        pr["decisions"].sort(key=lambda d: d.get("charIndex", 0))
        pr["reviewedBy"] = reviewer
        pr["reviewedAt"] = stamp
        w["pronunciationReview"] = pr
        touched.add(w["id"])
    # Recompute provenance status for touched entries based on remaining diffs.
    for wid in touched:
        w = by_id[wid]
        pr = w["pronunciationReview"]
        base = [clean_char_jyutping(c) for c in w.get("characters") or []]
        ctx = syllables(w.get("jyutping", ""))
        active = []
        for i, (b, c) in enumerate(zip(base, ctx)):
            if b == c:
                continue
            dec = next((d for d in reversed(pr.get("decisions", []))
                        if d.get("charIndex") == i), None)
            active.append(dec.get("decision") if dec else None)
        decs = pr.get("decisions", [])
        if not active:
            pr["status"] = "corrected" if any(d.get("decision") == "corrected" for d in decs) else "reviewed"
        elif any(s is None for s in active):
            pr["status"] = "partial"
        elif all(s == "deferred" for s in active):
            pr["status"] = "deferred"
        elif all(s == "accepted" for s in active):
            pr["status"] = "accepted"
        elif all(s == "corrected" for s in active):
            pr["status"] = "corrected"
        else:
            pr["status"] = "mixed"
    store = Store(root)
    with open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    store.save(lex, manifest)
    return {"ok": True, "updated": len(targets), "touchedEntries": sorted(touched), "state": build_state(root)}


class Handler(BaseHTTPRequestHandler):
    root = "/var/tmp/glon-fsi-vocab-01-preview"

    def log_message(self, fmt, *args):
        sys.stderr.write("[pron-review] " + fmt % args + "\n")

    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/pronunciation-review/api/state":
            try:
                with LOCK:
                    self.send_json(build_state(self.root))
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
            return
        if path in ("/pronunciation-review/api/health", "/pronunciation-review/api/health/"):
            self.send_json({"ok": True, "reviewId": REVIEW_ID})
            return
        self.send_json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/pronunciation-review/api/decision":
            self.send_json({"ok": False, "error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 65536:
                raise ValueError("invalid body size")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            with LOCK:
                result = apply_decision(self.root, payload)
            self.send_json(result)
        except ValueError as e:
            self.send_json({"ok": False, "error": str(e)}, 400)
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)}, 500)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/var/tmp/glon-fsi-vocab-01-preview")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9482)
    args = ap.parse_args()
    Handler.root = args.root
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print("pronunciation review API listening on http://%s:%d root=%s" % (args.host, args.port, args.root), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
