#!/usr/bin/env python3
"""Teacher pronunciation-review persistence service (isolated preview only).

Bound to loopback by default and reverse-proxied by the preview Caddy under
/pronunciation-review/api/. Reads/writes the isolated preview lexicon.json and
pronunciation-decisions.json atomically. Does not touch the live classroom.
"""
from __future__ import annotations

import argparse
import array
import base64
import copy
import datetime
import hashlib
import io
import json
import math
import os
import re
import sys
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REVIEW_ID = "GL-LANGUAGES-PRONUNCIATION-REVIEW-01"
RECORDING_ID = "GL-LANGUAGES-TEACHER-AUDIO-01"
TARGET_RATE = 24000
TARGET_RMS_DBFS = -16.0
TARGET_PEAK_DBFS = -1.0
FADE_IN_MS = 5.0
FADE_OUT_MS = 10.0
MAX_RECORDING_BODY = 8 * 1024 * 1024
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
    rel = entry.get("url", "")
    if re.match(r"^https?://", rel):
        url = rel
    else:
        url = "../" + rel.lstrip("/")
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


def normalise_recording_wav(data):
    """Validate PCM16 WAV, downmix/resample to 24 kHz mono, loudness-normalise."""
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            nch = w.getnchannels()
            sw = w.getsampwidth()
            sr = w.getframerate()
            nframes = w.getnframes()
            raw = w.readframes(nframes)
    except Exception as e:
        raise ValueError("not a readable PCM WAV recording: %s" % e)
    if sw != 2:
        raise ValueError("recording must be 16-bit PCM WAV")
    if nch < 1 or nch > 2 or nframes <= 0:
        raise ValueError("recording must be mono or stereo PCM with audio")
    samples = array.array("h")
    samples.frombytes(raw)
    if samples.itemsize != 2:
        raise ValueError("unsupported sample size")
    if nch == 2:
        mono = [(samples[i] + samples[i + 1]) / 2.0 for i in range(0, len(samples) - 1, 2)]
    else:
        mono = [float(x) for x in samples]
    # Resample linearly to 24 kHz if needed.
    if sr != TARGET_RATE:
        if sr <= 0:
            raise ValueError("invalid sample rate")
        out_len = max(1, int(round(len(mono) * TARGET_RATE / float(sr))))
        ratio = sr / float(TARGET_RATE)
        res = [0.0] * out_len
        for i in range(out_len):
            pos = i * ratio
            left = int(math.floor(pos))
            right = min(left + 1, len(mono) - 1)
            frac = pos - left
            res[i] = mono[left] * (1.0 - frac) + mono[right] * frac
        mono = res
        sr = TARGET_RATE
    dur = len(mono) / float(sr)
    if dur < 0.12:
        raise ValueError("recording is too short (minimum 0.12 s)")
    if dur > 30.0:
        raise ValueError("recording is too long (maximum 30 s)")
    peak = max((abs(x) for x in mono), default=0.0) / 32768.0
    rms = math.sqrt(sum((x / 32768.0) ** 2 for x in mono) / len(mono)) if mono else 0.0
    if peak < 1e-5 or rms < 1e-5:
        raise ValueError("recording appears silent")
    vals = [x / 32768.0 for x in mono]
    gain = 10 ** ((TARGET_RMS_DBFS - 20 * math.log10(rms)) / 20.0)
    vals = [v * gain for v in vals]
    ceiling = 10 ** (TARGET_PEAK_DBFS / 20.0)
    peak2 = max((abs(v) for v in vals), default=0.0) or 1e-9
    limited = peak2 > ceiling
    if limited:
        vals = [ceiling * math.tanh(v / ceiling) if abs(v) > ceiling else v for v in vals]
    fi = max(1, int(sr * FADE_IN_MS / 1000.0))
    fo = max(1, int(sr * FADE_OUT_MS / 1000.0))
    fi, fo = min(fi, len(vals)), min(fo, len(vals))
    for i in range(fi):
        vals[i] *= i / float(fi)
    for i in range(fo):
        vals[len(vals) - 1 - i] *= i / float(fo)
    out = array.array("h", [int(max(-1.0, min(1.0, v)) * 32767) for v in vals])
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(out.tobytes())
    wav_bytes = buf.getvalue()
    peak_after = max((abs(v) for v in vals), default=0.0) or 1e-9
    rms_after = math.sqrt(sum(v * v for v in vals) / len(vals)) if vals else 0.0
    return wav_bytes, {
        "durationSec": round(len(vals) / float(sr), 3),
        "sampleRate": sr,
        "channels": 1,
        "bitDepth": 16,
        "bytes": len(wav_bytes),
        "peakDbfs": round(20 * math.log10(peak_after), 2),
        "rmsDbfs": round(20 * math.log10(rms_after), 2) if rms_after > 0 else -120.0,
        "normalisedFromPeakDbfs": round(20 * math.log10(peak), 2),
        "normalisedFromRmsDbfs": round(20 * math.log10(rms), 2),
        "limited": bool(limited),
    }


def recording_paths(root):
    rdir = os.path.join(root, "pronunciation-review")
    drafts = os.path.join(rdir, "drafts")
    os.makedirs(drafts, exist_ok=True)
    return {
        "dir": rdir,
        "drafts": drafts,
        "registry": os.path.join(rdir, "recordings.json"),
        "selection": os.path.join(rdir, "selection.json"),
    }


def load_recordings(root):
    p = recording_paths(root)["registry"]
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            data.setdefault("entries", {})
            return data
        except Exception:
            pass
    return {"schema": "glon-teacher-recordings", "version": 1,
            "recordingId": RECORDING_ID, "entries": {}}


def save_recordings(root, reg):
    p = recording_paths(root)["registry"]
    reg["updatedAt"] = now_utc()
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)


def write_bytes_atomic(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def write_json_atomic(path, value):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def load_scope(root, lex, words):
    paths = recording_paths(root)
    words_by_trad = {}
    for w in words:
        if w.get("traditional") and w["traditional"] not in words_by_trad:
            words_by_trad[w["traditional"]] = w
    scope = {"id": "fsi-original-25-day-01", "title": "FSI 25 Session 1 vocabulary audio",
             "lexIds": []}
    if os.path.exists(paths["selection"]):
        try:
            sel = json.load(open(paths["selection"], encoding="utf-8"))
            scope["id"] = sel.get("lessonId") or scope["id"]
            scope["title"] = (sel.get("title") or scope["id"]) + " — missing vocabulary audio"
            ids = []
            for group in ("core", "familiar", "glossOnly"):
                for item in sel.get(group, []) or []:
                    wid = item.get("lexId")
                    if not wid:
                        w = words_by_trad.get(item.get("word"))
                        wid = w.get("id") if w else ""
                    if wid and wid not in ids:
                        ids.append(wid)
            scope["lexIds"] = ids
            scope["source"] = "pronunciation-review/selection.json"
            return scope
        except Exception:
            pass
    # Fallback: all non-sentence lexicon words missing audio.
    scope["id"] = "all"
    scope["title"] = "All vocabulary entries missing audio"
    scope["lexIds"] = [w["id"] for w in words if w.get("pos") != "sentence"]
    scope["source"] = "lexicon"
    return scope


def has_published_audio(word, manifest):
    audio = word.get("audio") or ""
    if audio and audio in manifest:
        return True
    # Some manifest entries use the Chinese text as resourceId (legacy FSI 04/30).
    trad = word.get("traditional") or ""
    if trad:
        for e in manifest.values():
            if e.get("resourceId") == trad and e.get("file") and word.get("audio") in (e.get("file"), e.get("resourceId")):
                return True
    return False


def draft_payload(entry):
    if not entry:
        return None
    return {
        "lexId": entry.get("lexId"),
        "resourceId": entry.get("resourceId"),
        "traditional": entry.get("traditional"),
        "jyutping": entry.get("jyutping"),
        "originalJyutping": entry.get("originalJyutping"),
        "jyutpingCorrected": bool(entry.get("jyutpingCorrected")),
        "gloss": entry.get("gloss"),
        "pos": entry.get("pos"),
        "status": entry.get("status"),
        "draft": entry.get("draft"),
        "approved": entry.get("approved"),
        "revision": entry.get("revision"),
        "durationSec": entry.get("durationSec"),
        "bytes": entry.get("bytes"),
        "sampleRate": entry.get("sampleRate"),
        "channels": entry.get("channels"),
        "bitDepth": entry.get("bitDepth"),
        "peakDbfs": entry.get("peakDbfs"),
        "rmsDbfs": entry.get("rmsDbfs"),
        "sha256": entry.get("sha256"),
        "recordedBy": entry.get("recordedBy"),
        "recordedAt": entry.get("recordedAt"),
        "reviewer": entry.get("reviewer"),
        "approvedBy": entry.get("approvedBy"),
        "approvedAt": entry.get("approvedAt"),
        "draftUrl": "api/recording/draft?lexId=" + __import__("urllib.parse", fromlist=["quote"]).quote(entry.get("lexId", "")) + "&v=" + str(entry.get("revision", 1)),
        "publishedUrl": ("../" + entry.get("publishedFile", "") + "?v=" + str(entry.get("approvedAt", ""))) if entry.get("publishedFile") else "",
    }


def build_recording_state(root):
    with open(os.path.join(root, "lexicon.json"), encoding="utf-8") as f:
        lex = json.load(f)
    with open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    manifest_by_id = {e["resourceId"]: e for e in manifest.get("entries", [])}
    words = lex.get("words", [])
    words_by_id = {w["id"]: w for w in words}
    reg = load_recordings(root)
    rec_entries = reg.get("entries", {})
    scope = load_scope(root, lex, words)
    missing = []
    drafted = []
    approved = []
    scope_seen = set()
    for wid in scope.get("lexIds", []):
        w = words_by_id.get(wid)
        if not w or w.get("pos") == "sentence":
            continue
        scope_seen.add(wid)
        rec = rec_entries.get(wid)
        if rec and rec.get("status") == "draft" and rec.get("draft"):
            drafted.append(draft_payload(rec))
            continue
        if rec and rec.get("status") == "approved" and has_published_audio(w, manifest_by_id):
            approved.append(draft_payload(rec))
            continue
        if not has_published_audio(w, manifest_by_id):
            missing.append({
                "lexId": w["id"], "traditional": w.get("traditional", ""),
                "jyutping": w.get("jyutping", ""), "gloss": w.get("gloss", ""),
                "pos": w.get("pos", ""), "characters": w.get("characters", []),
                "scopeId": scope.get("id", ""), "scopeTitle": scope.get("title", ""),
                "existingAudio": w.get("audio", ""),
            })
    # Also include active drafts that are outside current scope (none expected, but safe).
    for wid, rec in rec_entries.items():
        if wid in scope_seen:
            continue
        if rec.get("status") == "draft" and rec.get("draft"):
            drafted.append(draft_payload(rec))
        elif rec.get("status") == "approved" and rec.get("approved"):
            approved.append(draft_payload(rec))
    all_missing = 0
    for w in words:
        if w.get("pos") == "sentence":
            continue
        rec = rec_entries.get(w["id"])
        if rec and rec.get("status") == "draft" and rec.get("draft"):
            continue
        if not has_published_audio(w, manifest_by_id):
            all_missing += 1
    return {
        "schema": "glon-teacher-recording-state",
        "version": 1,
        "recordingId": RECORDING_ID,
        "generatedAt": now_utc(),
        "scope": {"id": scope.get("id"), "title": scope.get("title"),
                  "source": scope.get("source"), "total": len(scope_seen)},
        "missing": missing,
        "drafts": drafted,
        "approved": approved,
        "stats": {
            "scopeTotal": len(scope_seen),
            "missing": len(missing),
            "drafts": len(drafted),
            "approved": len(approved),
            "allMissingOutsideDraft": all_missing,
        },
        "format": {"container": "WAV", "codec": "PCM 16-bit", "sampleRate": TARGET_RATE,
                   "channels": 1, "targetRmsDbfs": TARGET_RMS_DBFS, "targetPeakDbfs": TARGET_PEAK_DBFS},
    }


def _validate_recording_jyutping(word, jyutping):
    jy = " ".join(str(jyutping or "").strip().split())
    syls = jy.split() if jy else []
    chars = HAN.findall(word.get("traditional", ""))
    if not syls:
        raise ValueError("Jyutping pronunciation is required")
    if len(syls) != len(chars):
        raise ValueError("Jyutping has %d syllable(s) but %s has %d character(s)" %
                         (len(syls), word.get("traditional", "?"), len(chars)))
    for s in syls:
        if not re.match(r"^[a-z]+[1-6]$", s):
            raise ValueError("invalid Jyutping syllable with tone 1-6: %s" % s)
    return syls


def save_recording_draft(root, payload):
    lex_id = str(payload.get("lexId") or "").strip()
    reviewer = str(payload.get("reviewer") or "Teacher").strip()[:80] or "Teacher"
    raw_b64 = payload.get("audioBase64") or ""
    if not lex_id or not raw_b64:
        raise ValueError("lexId and audioBase64 are required")
    try:
        raw = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise ValueError("audioBase64 is not valid base64")
    if len(raw) > MAX_RECORDING_BODY:
        raise ValueError("recording is too large")
    with open(os.path.join(root, "lexicon.json"), encoding="utf-8") as f:
        lex = json.load(f)
    word = next((w for w in lex.get("words", []) if w.get("id") == lex_id), None)
    if not word or word.get("pos") == "sentence":
        raise ValueError("unknown vocabulary lexical identifier: %s" % lex_id)
    syls = _validate_recording_jyutping(word, payload.get("jyutping") or word.get("jyutping"))
    jyutping = " ".join(syls)
    wav_bytes, loud = normalise_recording_wav(raw)
    paths = recording_paths(root)
    reg = load_recordings(root)
    entries = reg.setdefault("entries", {})
    existing = entries.get(lex_id) or {}
    resource_id = existing.get("resourceId") or ("word-teacher-" + hashlib.sha1(lex_id.encode("utf-8")).hexdigest()[:12])
    revision = int(existing.get("revision", 0) or 0) + 1
    history = list(existing.get("history") or [])
    if existing:
        hist_item = {k: existing.get(k) for k in (
            "status", "revision", "recordedBy", "recordedAt", "approvedBy", "approvedAt",
            "jyutping", "originalJyutping", "sha256", "durationSec", "bytes", "resourceId") if k in existing}
        history.append(hist_item)
    draft_rel = os.path.join("pronunciation-review", "drafts", resource_id + ".wav").replace(os.sep, "/")
    write_bytes_atomic(os.path.join(root, draft_rel), wav_bytes)
    stamp = now_utc()
    entry = {
        "lexId": lex_id,
        "resourceId": resource_id,
        "traditional": word.get("traditional", ""),
        "gloss": word.get("gloss", ""),
        "pos": word.get("pos", ""),
        "originalJyutping": word.get("jyutping", ""),
        "jyutping": jyutping,
        "jyutpingCorrected": jyutping != (word.get("jyutping") or ""),
        "status": "draft",
        "draft": True,
        "approved": False,
        "approvedAt": None,
        "approvedBy": None,
        "revision": revision,
        "draftFile": draft_rel,
        "publishedFile": "",
        "sha256": hashlib.sha256(wav_bytes).hexdigest(),
        "textHash": hashlib.sha256((word.get("traditional") or "").encode("utf-8")).hexdigest(),
        "recordedBy": reviewer,
        "reviewer": reviewer,
        "recordedAt": stamp,
        "method": "browser-recording-wav",
        "userAgent": str(payload.get("userAgent") or "")[:300],
        "scopeId": str(payload.get("scopeId") or ""),
        "history": history,
        **loud,
    }
    entries[lex_id] = entry
    save_recordings(root, reg)
    return {"ok": True, "entry": draft_payload(entry), "state": build_recording_state(root)}


def approve_recording(root, payload):
    lex_id = str(payload.get("lexId") or "").strip()
    reviewer = str(payload.get("reviewer") or "Teacher").strip()[:80] or "Teacher"
    if not lex_id:
        raise ValueError("lexId is required")
    paths = recording_paths(root)
    reg = load_recordings(root)
    entry = (reg.get("entries") or {}).get(lex_id)
    if not entry or entry.get("status") != "draft" or not entry.get("draft"):
        raise ValueError("no draft recording for %s" % lex_id)
    draft_path = os.path.join(root, entry.get("draftFile", ""))
    if not os.path.exists(draft_path):
        raise ValueError("draft recording file is missing")
    wav_bytes = open(draft_path, "rb").read()
    resource_id = entry["resourceId"]
    pub_rel = "audio/" + resource_id + ".wav"
    write_bytes_atomic(os.path.join(root, pub_rel), wav_bytes)
    stamp = now_utc()
    with open(os.path.join(root, "lexicon.json"), encoding="utf-8") as f:
        lex = json.load(f)
    word = next((w for w in lex.get("words", []) if w.get("id") == lex_id), None)
    if not word:
        raise ValueError("lexicon word disappeared: %s" % lex_id)
    syls = entry["jyutping"].split()
    word["jyutping"] = entry["jyutping"]
    chars = word.get("characters") or []
    han = HAN.findall(word.get("traditional", ""))
    if len(chars) == len(han) == len(syls):
        for c, s in zip(chars, syls):
            c["jyutping"] = s
    else:
        word["characters"] = [
            {"char": ch, "simplified": ch, "jyutping": syls[i] if i < len(syls) else "", "gloss": ""}
            for i, ch in enumerate(han)
        ]
    provenance = {
        "source": "teacher",
        "method": entry.get("method", "browser-recording-wav"),
        "provider": "teacher",
        "reviewId": RECORDING_ID,
        "resourceId": resource_id,
        "lexId": lex_id,
        "recordedBy": entry.get("recordedBy", reviewer),
        "recordedAt": entry.get("recordedAt", ""),
        "approvedBy": reviewer,
        "approvedAt": stamp,
        "originalJyutping": entry.get("originalJyutping", ""),
        "recordedJyutping": entry.get("jyutping", ""),
        "jyutpingCorrected": bool(entry.get("jyutpingCorrected")),
        "file": pub_rel,
        "sha256": entry.get("sha256", hashlib.sha256(wav_bytes).hexdigest()),
        "durationSec": entry.get("durationSec"),
        "bytes": len(wav_bytes),
        "sampleRate": TARGET_RATE,
        "channels": 1,
        "draft": False,
        "revision": entry.get("revision", 1),
    }
    word["audio"] = resource_id
    word["audioMissing"] = False
    word["audioSource"] = "teacher"
    word["audioApproved"] = True
    word["audioApprovedAt"] = stamp
    word["audioApprovedBy"] = reviewer
    word["audioStatus"] = "approved"
    word["audioProvenance"] = provenance
    manifest_path = os.path.join(root, "audio", "manifest.json")
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)
    entry_manifest = {
        "resourceId": resource_id,
        "file": resource_id + ".wav",
        "url": pub_rel,
        "source": "teacher",
        "provider": "teacher",
        "voice": "teacher",
        "rate": "",
        "region": "",
        "model": "",
        "revision": "teacher-recording-r%d" % entry.get("revision", 1),
        "lesson": entry.get("scopeId") or "fsi-original-25-day-01",
        "phraseId": 0,
        "text": word.get("traditional", ""),
        "textHash": hashlib.sha256((word.get("traditional") or "").encode("utf-8")).hexdigest(),
        "phoneme": "",
        "generatedAt": entry.get("recordedAt", ""),
        "durationSec": entry.get("durationSec"),
        "bytes": len(wav_bytes),
        "sampleRate": TARGET_RATE,
        "channels": 1,
        "peakDbfs": entry.get("peakDbfs"),
        "rmsDbfs": entry.get("rmsDbfs"),
        "normalisedFromPeakDbfs": entry.get("normalisedFromPeakDbfs"),
        "normalisedFromRmsDbfs": entry.get("normalisedFromRmsDbfs"),
        "limited": entry.get("limited"),
        "approved": True,
        "approvedAt": stamp,
        "approvedBy": reviewer,
        "kind": "word",
        "lexId": lex_id,
        "jyutping": entry.get("jyutping", ""),
        "gloss": word.get("gloss", ""),
        "pos": word.get("pos", ""),
        "characters": word.get("characters", []),
        "draft": False,
        "recordingProvenance": provenance,
        "sha256": entry.get("sha256", hashlib.sha256(wav_bytes).hexdigest()),
    }
    entries = [e for e in manifest.get("entries", []) if e.get("resourceId") != resource_id]
    entries.append(entry_manifest)
    entries.sort(key=lambda e: (e.get("lesson", ""), e.get("phraseId", 0), e.get("resourceId", "")))
    manifest["entries"] = entries
    manifest["generatedAt"] = stamp
    write_json_atomic(manifest_path, manifest)
    write_json_atomic(os.path.join(root, "lexicon.json"), lex)
    entry["status"] = "approved"
    entry["draft"] = False
    entry["approved"] = True
    entry["approvedAt"] = stamp
    entry["approvedBy"] = reviewer
    entry["publishedFile"] = pub_rel
    entry["manifestResourceId"] = resource_id
    entry["provenance"] = provenance
    save_recordings(root, reg)
    return {"ok": True, "entry": draft_payload(entry), "publishedUrl": "../" + pub_rel + "?v=" + stamp,
            "state": build_recording_state(root)}


def discard_recording_draft(root, payload):
    lex_id = str(payload.get("lexId") or "").strip()
    reviewer = str(payload.get("reviewer") or "Teacher").strip()[:80] or "Teacher"
    reg = load_recordings(root)
    entry = (reg.get("entries") or {}).get(lex_id)
    if not entry or entry.get("status") != "draft":
        raise ValueError("no draft recording for %s" % lex_id)
    entry.setdefault("history", []).append({
        "status": "discarded", "revision": entry.get("revision"),
        "recordedAt": entry.get("recordedAt"), "recordedBy": entry.get("recordedBy"),
        "discardedAt": now_utc(), "discardedBy": reviewer,
        "sha256": entry.get("sha256"), "jyutping": entry.get("jyutping"),
    })
    draft_file = entry.get("draftFile")
    if draft_file:
        try:
            os.remove(os.path.join(root, draft_file))
        except OSError:
            pass
    entry["status"] = "discarded"
    entry["draft"] = False
    entry["discardedAt"] = now_utc()
    entry["discardedBy"] = reviewer
    save_recordings(root, reg)
    return {"ok": True, "state": build_recording_state(root)}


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

    def require_recording_auth(self):
        if self.headers.get("X-Glon-Recording-Auth") != "teacher":
            self.send_json({"ok": False, "error": "teacher authentication required"}, 403)
            return False
        return True

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path.startswith("/pronunciation-review/api/recording/"):
            if not self.require_recording_auth():
                return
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
        if path == "/pronunciation-review/api/recording/state":
            try:
                with LOCK:
                    self.send_json(build_recording_state(self.root))
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
            return
        if path == "/pronunciation-review/api/recording/draft":
            try:
                qs = __import__("urllib.parse", fromlist=["parse_qs"]).parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
                lex_id = (qs.get("lexId") or [""])[0]
                with LOCK:
                    reg = load_recordings(self.root)
                    entry = (reg.get("entries") or {}).get(lex_id)
                    if not entry:
                        self.send_json({"ok": False, "error": "no recording for " + lex_id}, 404)
                        return
                    rel = entry.get("draftFile") if entry.get("status") == "draft" else entry.get("publishedFile")
                    if not rel:
                        self.send_json({"ok": False, "error": "recording file unavailable"}, 404)
                        return
                    p = os.path.abspath(os.path.join(self.root, rel))
                    if not p.startswith(os.path.abspath(self.root) + os.sep) or not os.path.exists(p):
                        self.send_json({"ok": False, "error": "recording file missing"}, 404)
                        return
                    data = open(p, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 400)
            return
        self.send_json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path.startswith("/pronunciation-review/api/recording/"):
            if not self.require_recording_auth():
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0 or length > MAX_RECORDING_BODY:
                self.send_json({"ok": False, "error": "invalid body size"}, 413)
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                with LOCK:
                    if path == "/pronunciation-review/api/recording/save":
                        result = save_recording_draft(self.root, payload)
                    elif path == "/pronunciation-review/api/recording/approve":
                        result = approve_recording(self.root, payload)
                    elif path == "/pronunciation-review/api/recording/discard":
                        result = discard_recording_draft(self.root, payload)
                    else:
                        self.send_json({"ok": False, "error": "not found"}, 404)
                        return
                self.send_json(result)
            except ValueError as e:
                self.send_json({"ok": False, "error": str(e)}, 400)
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
            return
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
