#!/usr/bin/env python3
"""Generate Mandarin instructional narration for GL-LANGUAGES-MANDARIN-01A.

Reuses the existing Azure Speech narration pipeline (REST endpoint, regional
key file, 24 kHz 48 kbps mono MP3 output format, sha256 text deduplication and
manifest entry shape) from the shared English/Cantonese narration tooling.
Only `zh:` segments from the lesson's `narrate` directives are synthesized.
Cantonese `yue:` segments are never synthesized here; they reuse existing
shared Cantonese recordings resolved by the preview builder.

Usage:
  python3 tools/make_mandarin_narration.py [--force]
  python3 tools/make_mandarin_narration.py --audit
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.error
import urllib.request
import xml.sax.saxutils as sx
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
COURSE = HERE / "mandarin/course.json"
LESSON = HERE / "mandarin/lessons/mandarin-01-day-01.glon"
AUDIO_DIR = HERE / "mandarin/audio/narration"
MANIFEST = HERE / "mandarin/narration/manifest.json"
REPORT = HERE / "mandarin/narration/generation-report.json"
USAGE_FILE = Path("/home/graham/glon-languages/data/azure-usage.json")
DEFAULT_KEY_FILE = Path.home() / ".config/glon-languages/azure-speech.key"

VOICE = "zh-CN-XiaoxiaoNeural"
LOCALE = "zh-CN"
RATE = "-5%"
REGION = "eastus"
ENDPOINT = f"https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
OUTPUT_FORMAT = "audio-24khz-48kbitrate-mono-mp3"
REVISION = "mandarin-01a-narration-01"
AZ_F0_LIMIT = 500_000
COURSE_ID = "yue-for-mandarin-01"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def resource_id(text: str) -> str:
    return "nar-zh-" + sha256_text(text)[:10]


def parse_narration(lesson_path: Path, lesson_id: str):
    """Return ordered list of (lesson_id, card_index, lang, text) from narrate directives."""
    cards = 0
    out = []
    for raw in lesson_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("narrate"):
            if cards == 0:
                raise SystemExit("narrate directive before any card")
            m = re.match(r'^narrate\s+\[([^\]]*)\]\s*$', line)
            if not m:
                raise SystemExit("malformed narrate line: " + line[:100])
            values = [x.replace('\\"', '"').replace('\\\\', '\\')
                      for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]
            if not values:
                raise SystemExit("empty narrate line for card %d" % cards)
            for value in values:
                if ":" not in value:
                    raise SystemExit("narrate segment missing lang prefix: %r" % value)
                lang, text = value.split(":", 1)
                out.append((lesson_id, cards, lang.strip(), text.strip()))
            continue
        if re.match(r"^(explain|introduce|listen|recall|build|character|review)\b", line):
            cards += 1
    return out


def load_course_lessons(course_path=None):
    course_path = Path(course_path).resolve() if course_path else COURSE.resolve()
    course_dir = course_path.parent
    data = json.loads(course_path.read_text(encoding="utf-8"))
    out = []
    for entry in data.get("lessons", []):
        lesson_path = Path(entry["lesson"])
        if not lesson_path.is_absolute():
            lesson_path = course_dir / lesson_path
        out.append((entry["id"], lesson_path.resolve()))
    if not out:
        raise SystemExit(str(course_path) + " has no lessons")
    return data, out


def load_usage(now_month: str) -> dict:
    try:
        d = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
        if d.get("month") != now_month:
            return {"month": now_month, "characters": 0}
        return {"month": d.get("month", now_month), "characters": int(d.get("characters", 0))}
    except (OSError, ValueError):
        return {"month": now_month, "characters": 0}


def save_usage(usage: dict) -> None:
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = USAGE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(usage, indent=2) + "\n", encoding="utf-8")
    tmp.replace(USAGE_FILE)


def synthesize(text: str, out: Path, key: str, attempts: int = 6) -> float:
    ssml = (
        "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' "
        f"xml:lang='{LOCALE}'><voice name='{VOICE}'><prosody rate='{RATE}'>"
        + sx.escape(text) + "</prosody></voice></speak>"
    ).encode("utf-8")
    delay = 2.0
    t0 = time.perf_counter()
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(ENDPOINT, data=ssml, method="POST", headers={
                "Ocp-Apim-Subscription-Key": key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": OUTPUT_FORMAT,
                "User-Agent": "glon-languages-mandarin-narration",
            })
            with urllib.request.urlopen(req, timeout=90) as r:
                audio = r.read()
            if not audio:
                raise RuntimeError("empty audio response")
            if not (audio.startswith(b"ID3") or (len(audio) > 1 and audio[0] == 0xFF and (audio[1] & 0xE0) == 0xE0)):
                raise RuntimeError("response is not an MP3 stream")
            out.write_bytes(audio)
            return time.perf_counter() - t0
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                sys.stderr.write(f"  azure {e.code}; retry in {delay:.0f}s\n")
                time.sleep(delay)
                delay *= 2
                continue
            raise
        except Exception:
            if attempt < attempts - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise
    raise SystemExit("azure retries exhausted")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lesson", default="", help="optional single lesson path (default: all course lessons)")
    ap.add_argument("--course", default="", help="optional course manifest (default mandarin/course.json)")
    ap.add_argument("--force", action="store_true",
                    help="regenerate unapproved Mandarin narration clips (never teacher/approved)")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--jobs", type=int, default=1, help="parallel Azure synthesis workers")
    args = ap.parse_args()
    course_path = Path(args.course).resolve() if args.course else COURSE.resolve()
    course_dir = course_path.parent
    course_data = json.loads(course_path.read_text(encoding="utf-8")) if course_path.exists() else {}
    global AUDIO_DIR, MANIFEST, REPORT
    AUDIO_DIR = course_dir / "audio/narration"
    MANIFEST = course_dir / "narration/manifest.json"
    REPORT = course_dir / "narration/generation-report.json"
    narration_revision = course_data.get("narrationRevision", REVISION)
    experiment = course_data.get("experiment", "GL-LANGUAGES-MANDARIN-02")
    course_id = course_data.get("courseId", COURSE_ID)
    if args.lesson:
        lesson_files = [(None, Path(args.lesson))]
    else:
        _, lesson_files = load_course_lessons(course_path)
    segments = []
    per_lesson = {}
    for lesson_id, lesson_path in lesson_files:
        lid = lesson_id or "single-lesson"
        parsed = parse_narration(Path(lesson_path), lid)
        segments.extend(parsed)
        per_lesson[lid] = {
            "file": str(lesson_path),
            "segments": len(parsed),
            "mandarinSegments": sum(1 for _, _, l, _ in parsed if l == "zh"),
            "cantoneseSegments": sum(1 for _, _, l, _ in parsed if l == "yue"),
        }
    zh_texts = []
    zh_first_lesson = {}
    seen = set()
    segment_chars = 0
    for lesson_id, _, lang, text in segments:
        if lang != "zh":
            continue
        segment_chars += len(text)
        if text not in seen:
            seen.add(text)
            zh_texts.append(text)
            zh_first_lesson[text] = lesson_id
    if not zh_texts:
        raise SystemExit("no zh narration segments found")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    prev_manifest = {}
    if MANIFEST.exists():
        try:
            prev_manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except ValueError:
            prev_manifest = {}
    prev_by_id = {e.get("resourceId"): e for e in prev_manifest.get("entries", [])}

    missing = []
    for text in zh_texts:
        rid = resource_id(text)
        entry = prev_by_id.get(rid)
        path = AUDIO_DIR / (rid + ".mp3")
        if not entry or not path.exists() or path.stat().st_size <= 0 or entry.get("textHash") != sha256_text(text):
            missing.append(rid)
    if args.audit:
        print(f"audit: {len(lesson_files)} lessons, {len(segments)} narration segments, {len(zh_texts)} unique Mandarin clips, "
              f"{len(missing)} missing or mismatched")
        return 1 if missing else 0

    key_file = Path(os.environ.get("GLON_AZURE_KEY_FILE", str(DEFAULT_KEY_FILE))).expanduser()
    if not key_file.exists():
        raise SystemExit("Azure Speech key is not configured on this workstation")
    key = key_file.read_text(encoding="utf-8").strip()
    month = time.strftime("%Y-%m")
    usage = load_usage(month)
    usage_before = dict(usage)

    entries = []
    generated = []
    skipped = []
    generated_chars = 0
    generated_bytes = 0
    elapsed_total = 0.0
    requests = 0
    t_all = time.perf_counter()
    entry_by_rid = {}
    tasks = []
    planned_chars = 0
    for text in zh_texts:
        rid = resource_id(text)
        path = AUDIO_DIR / (rid + ".mp3")
        old = prev_by_id.get(rid)
        th = sha256_text(text)
        unchanged = (
            old and old.get("source") == "tts" and not old.get("approved")
            and old.get("provider") == "azure" and old.get("voice") == VOICE
            and old.get("lang") == "zh" and old.get("textHash") == th
            and path.exists() and path.stat().st_size > 0
        )
        if unchanged and not args.force:
            skipped.append(rid)
            entry_by_rid[rid] = old
            continue
        if old and (old.get("source") == "teacher" or old.get("approved")):
            skipped.append(rid)
            entry_by_rid[rid] = old
            continue
        tasks.append((text, rid, path))
        planned_chars += len(text)
    if usage["characters"] + planned_chars > AZ_F0_LIMIT:
        raise SystemExit("AZURE F0 QUOTA EXHAUSTED — refusing to generate inferior speech")

    def finish(text, rid, path, th, synth_s):
        data = path.read_bytes()
        entry = {
            "resourceId": rid,
            "file": rid + ".mp3",
            "url": "audio/" + rid + ".mp3",
            "source": "tts",
            "provider": "azure",
            "voice": VOICE,
            "rate": RATE,
            "region": REGION,
            "model": "",
            "revision": narration_revision,
            "lesson": zh_first_lesson[text],
            "phraseId": 0,
            "text": text,
            "textHash": th,
            "phoneme": "",
            "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "durationSec": round(len(data) / 6000, 3),
            "bytes": len(data),
            "lang": "zh",
            "kind": "narration",
            "characters": len(text),
            "synthSec": round(synth_s, 3),
            "approved": False,
            "approvedAt": None,
            "approvedBy": None,
        }
        return entry, len(text), len(data)

    if args.jobs > 1 and len(tasks) > 1:
        workers = max(1, min(int(args.jobs), len(tasks)))
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {}
            for text, rid, path in tasks:
                th = sha256_text(text)
                fut = ex.submit(synthesize, text, path, key)
                futs[fut] = (text, rid, path, th)
            for fut in as_completed(futs):
                text, rid, path, th = futs[fut]
                synth_s = fut.result()
                entry, nchars, nbytes = finish(text, rid, path, th, synth_s)
                entry_by_rid[rid] = entry
                generated.append(rid)
                requests += 1
                elapsed_total += synth_s
                generated_chars += nchars
                generated_bytes += nbytes
                usage["characters"] += nchars
                save_usage(usage)
                print(f"  {rid}: {nbytes} bytes, {nchars} chars, synth {synth_s:.2f}s", flush=True)
    else:
        for text, rid, path in tasks:
            th = sha256_text(text)
            synth_s = synthesize(text, path, key)
            entry, nchars, nbytes = finish(text, rid, path, th, synth_s)
            entry_by_rid[rid] = entry
            generated.append(rid)
            requests += 1
            elapsed_total += synth_s
            generated_chars += nchars
            generated_bytes += nbytes
            usage["characters"] += nchars
            save_usage(usage)
            print(f"  {rid}: {nbytes} bytes, {nchars} chars, synth {synth_s:.2f}s", flush=True)

    entries = [entry_by_rid[resource_id(text)] for text in zh_texts if resource_id(text) in entry_by_rid]

    # Keep entries for current zh_texts only, deterministic order.
    order = [resource_id(t) for t in zh_texts]
    by_id = {e["resourceId"]: e for e in entries if e and e.get("resourceId")}
    ordered = [by_id[r] for r in order if r in by_id]
    manifest = {
        "schema": "glon-audio-manifest",
        "version": 1,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generator": {
            "tool": "tools/make_mandarin_narration.py",
            "provider": "azure",
            "voice": VOICE,
            "lang": LOCALE,
            "rate": RATE,
            "region": REGION,
            "backend": "rest",
            "format": OUTPUT_FORMAT,
            "revision": narration_revision,
            "dedupe": "sha256 text first 10 hex",
        },
        "entries": ordered,
    }
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(MANIFEST)

    total_bytes = sum(int(e.get("bytes", 0)) for e in ordered)
    report = {
        "schema": "glon-mandarin-narration-generation-report",
        "experiment": experiment,
        "courseId": course_id,
        "lessonCount": len(lesson_files),
        "perLesson": per_lesson,
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "provider": "azure",
        "voice": VOICE,
        "locale": LOCALE,
        "rate": RATE,
        "region": REGION,
        "outputFormat": OUTPUT_FORMAT,
        "segmentCount": len(segments),
        "mandarinSegmentCount": sum(1 for _, _, l, _ in segments if l == "zh"),
        "cantoneseSegmentCount": sum(1 for _, _, l, _ in segments if l == "yue"),
        "uniqueMandarinClips": len(zh_texts),
        "segmentCharacters": segment_chars,
        "uniqueClipCharacters": sum(len(t) for t in zh_texts),
        "totalClips": len(ordered),
        "totalBytes": total_bytes,
        "generatedClips": len(generated),
        "generatedCharacters": generated_chars,
        "generatedBytes": generated_bytes,
        "skippedClips": len(skipped),
        "apiRequests": requests,
        "elapsedSec": round(time.perf_counter() - t_all, 3),
        "synthesisSec": round(elapsed_total, 3),
        "estimatedDurationSec": round(sum(float(e.get("durationSec", 0)) for e in ordered), 3),
        "azureUsageBefore": usage_before,
        "azureUsageAfter": usage,
        "f0MonthlyCharacterLimit": AZ_F0_LIMIT,
        "f0CharactersRemaining": max(0, AZ_F0_LIMIT - usage["characters"]),
        "incrementalAzureCostUsd": 0.0,
        "costNote": "Azure Speech F0 free tier (500,000 characters/month); generated characters remain inside the free quota, so incremental monetary cost is 0 USD. Compute/API time and storage bytes are reported.",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {len(ordered)} Mandarin narration entries -> {MANIFEST}")
    print(f"lessons {len(lesson_files)}, generated {len(generated)}, skipped {len(skipped)}, "
          f"new chars {generated_chars}, total bytes {total_bytes}, elapsed {report['elapsedSec']}s, usage {usage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
