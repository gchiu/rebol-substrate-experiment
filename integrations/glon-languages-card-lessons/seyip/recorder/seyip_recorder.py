#!/usr/bin/env python3
"""Seyip native-speaker recorder service (GL-LANG-SEYIP-03; private preview only).

A separate service from the Cantonese teacher recorder
(vocabulary/pronunciation-review/server.py), with its own queue and storage. It
reuses that recorder's WAV validation and loudness normalisation unchanged, by
loading its module from --canto-module. Nothing here touches the Cantonese
recorder's lexicon, manifest or recordings.

Bound to loopback and reverse-proxied by the preview Caddy under
/seyip-recorder/api/. Caddy authenticates the user, strips any client-supplied
X-Glon-Recording-Auth header and injects its own; requests without it get 403.

Storage (--data, outside any web root):
  recordings.json            one entry per queue item: status, current take,
                             approved take, and the history of every take
  corrections.json           the speaker's suggested corrections and answers
  originals/<item>-rN.wav    each take exactly as the browser uploaded it
  takes/<item>-rN.wav        each take normalised (24 kHz mono PCM16, -16 dBFS)
Takes are never overwritten or removed by the service. Approving a take only
marks it approved: publishing it to the lessons is a separate, manual step
(tools/import_seyip_recordings.py), and suggested corrections are never applied
automatically.

  seyip_recorder.py serve --data DIR --queue queue.json --canto-module server.py [--port 9485]
  seyip_recorder.py purge-test --data DIR --tag TEST-DISPOSABLE
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import importlib.util
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SERVICE_ID = "GL-LANG-SEYIP-03"
AUTH_HEADER = "X-Glon-Recording-Auth"
AUTH_VALUE = "seyip-recorder"
PREFIX = "/seyip-recorder/api/"
MAX_BODY = 8 * 1024 * 1024
MAX_TEXT = 500
LOCK = threading.Lock()
NORMALISE = None  # normalise_recording_wav from the Cantonese recorder module


def now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_normaliser(path: str):
    spec = importlib.util.spec_from_file_location("glon_canto_pronunciation_review", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.normalise_recording_wav


def write_atomic(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_json(path: str, value) -> None:
    write_atomic(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def read_json(path: str, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def clean_text(v, limit=MAX_TEXT) -> str:
    s = str(v or "").replace("\x00", "").strip()
    return s[:limit]


class Store:
    def __init__(self, data: str, queue_path: str):
        self.data = data
        self.queue = read_json(queue_path, None)
        if not self.queue or self.queue.get("schema") != "glon-seyip-recording-queue":
            raise SystemExit(f"{queue_path}: not a Seyip recording queue")
        self.items = {i["id"]: i for i in self.queue["items"]}
        for d in ("originals", "takes"):
            os.makedirs(os.path.join(data, d), exist_ok=True)

    @property
    def reg_path(self):
        return os.path.join(self.data, "recordings.json")

    @property
    def corr_path(self):
        return os.path.join(self.data, "corrections.json")

    def registry(self):
        return read_json(self.reg_path, {"schema": "glon-seyip-recordings", "version": 1,
                                         "service": SERVICE_ID, "queueId": self.queue["id"], "entries": {}})

    def corrections(self):
        return read_json(self.corr_path, {"schema": "glon-seyip-corrections", "version": 1,
                                          "service": SERVICE_ID, "entries": []})

    def item(self, item_id: str) -> dict:
        it = self.items.get(clean_text(item_id, 80))
        if not it:
            raise ValueError("unknown recording item")
        return it

    # -- state ---------------------------------------------------------------
    def state(self) -> dict:
        reg = self.registry()["entries"]
        corr = self.corrections()["entries"]
        items, counts = [], {"todo": 0, "saved": 0, "approved": 0}
        for it in self.queue["items"]:
            e = reg.get(it["id"]) or {}
            status = e.get("status") or "todo"
            counts[status] = counts.get(status, 0) + 1
            cur = e.get("current") or {}
            appr = e.get("approved") or {}
            items.append({
                **{k: it[k] for k in ("id", "kind", "characters", "romanisation", "english",
                                      "lessons", "listNumbers", "flags", "replacesOldRecording")},
                "contexts": [{k: c[k] for k in ("no", "lesson", "kind", "characters", "english")}
                             for c in it["contexts"]],
                "status": status,
                "takes": len(e.get("history") or []),
                "current": {k: cur.get(k) for k in ("revision", "recordedAt", "recordedBy", "durationSec")} if cur else None,
                "approvedTake": {k: appr.get(k) for k in ("revision", "approvedAt", "approvedBy", "durationSec")} if appr else None,
                "corrections": [c for c in corr if c.get("itemId") == it["id"]],
            })
        return {
            "schema": "glon-seyip-recorder-state", "version": 1, "service": SERVICE_ID,
            "queue": {k: self.queue[k] for k in ("id", "title", "romanisationLabel", "romanisationNote", "questions")},
            "counts": {**counts, "total": len(items),
                       "corrections": len(corr)},
            "answers": [c for c in corr if str(c.get("itemId", "")).startswith("question:")],
            "items": items,
            "generatedAt": now_utc(),
        }

    # -- actions -------------------------------------------------------------
    def save_take(self, p: dict) -> dict:
        it = self.item(p.get("itemId"))
        speaker = clean_text(p.get("speaker"), 80) or "Speaker"
        try:
            raw = base64.b64decode(p.get("audioBase64") or "", validate=True)
        except Exception:
            raise ValueError("the recording could not be read")
        if not raw:
            raise ValueError("the recording is empty")
        wav, loud = NORMALISE(raw)
        reg = self.registry()
        e = reg["entries"].setdefault(it["id"], {"itemId": it["id"], "history": []})
        rev = len(e["history"]) + 1
        base = f"{it['id']}-r{rev}.wav"
        write_atomic(os.path.join(self.data, "originals", base), raw)
        write_atomic(os.path.join(self.data, "takes", base), wav)
        take = {"revision": rev, "file": "takes/" + base, "original": "originals/" + base,
                "sha256": hashlib.sha256(wav).hexdigest(),
                "originalSha256": hashlib.sha256(raw).hexdigest(),
                "recordedAt": now_utc(), "recordedBy": speaker,
                "characters": it["characters"], "romanisation": it["romanisation"], "english": it["english"],
                "userAgent": clean_text(p.get("userAgent"), 300), **loud}
        e["history"].append(take)
        e["current"] = take
        e["status"] = "saved"
        write_json(self.reg_path, reg)
        return {"ok": True, "itemId": it["id"], "revision": rev, "state": self.state()}

    def approve(self, p: dict) -> dict:
        it = self.item(p.get("itemId"))
        speaker = clean_text(p.get("speaker"), 80) or "Speaker"
        reg = self.registry()
        e = reg["entries"].get(it["id"])
        if not e or e.get("status") != "saved" or not e.get("current"):
            raise ValueError("there is no saved recording to approve")
        want = p.get("revision")
        if want is not None and int(want) != e["current"]["revision"]:
            raise ValueError("a newer recording was saved: listen to it before approving")
        take = dict(e["current"], approvedAt=now_utc(), approvedBy=speaker)
        e["approved"] = take
        e["history"][take["revision"] - 1].update(approvedAt=take["approvedAt"], approvedBy=speaker)
        e["status"] = "approved"
        write_json(self.reg_path, reg)
        return {"ok": True, "itemId": it["id"], "revision": take["revision"], "state": self.state()}

    def correction(self, p: dict) -> dict:
        item_id = clean_text(p.get("itemId"), 80)
        speaker = clean_text(p.get("speaker"), 80) or "Speaker"
        if item_id.startswith("question:"):
            n = item_id.split(":", 1)[1]
            if not n.isdigit() or not 1 <= int(n) <= len(self.queue["questions"]):
                raise ValueError("unknown question")
            entry = {"itemId": item_id, "question": self.queue["questions"][int(n) - 1],
                     "answer": clean_text(p.get("comment"), 2000)}
            if not entry["answer"]:
                raise ValueError("please write an answer")
        else:
            it = self.item(item_id)
            entry = {"itemId": it["id"], "current": {k: it[k] for k in ("characters", "romanisation", "english")},
                     "suggested": {}, "comment": clean_text(p.get("comment"), 2000)}
            for k in ("characters", "romanisation", "english"):
                v = clean_text(p.get(k), 300)
                if v and v != it[k]:
                    entry["suggested"][k] = v
            if not entry["suggested"] and not entry["comment"]:
                raise ValueError("nothing was changed: edit a field or write a comment")
        corr = self.corrections()
        entry.update(id=f"c{len(corr['entries']) + 1:04d}", by=speaker, at=now_utc(), status="open")
        corr["entries"].append(entry)
        write_json(self.corr_path, corr)
        return {"ok": True, "correction": entry, "state": self.state()}

    def take_bytes(self, item_id: str, which: str, revision: str | None) -> bytes:
        it = self.item(item_id)
        e = self.registry()["entries"].get(it["id"]) or {}
        if revision:
            take = next((t for t in e.get("history", []) if str(t["revision"]) == revision), None)
        else:
            take = e.get("approved" if which == "approved" else "current")
        if not take:
            raise ValueError("no recording")
        with open(os.path.join(self.data, take["file"]), "rb") as f:
            return f.read()


class Handler(BaseHTTPRequestHandler):
    store: Store = None
    server_version = "GlonSeyipRecorder/1"

    def log_message(self, fmt, *args):
        sys.stderr.write("[seyip-recorder] " + fmt % args + "\n")

    def send_body(self, data: bytes, ctype: str, status=200):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, status=200):
        self.send_body(json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def authorised(self) -> bool:
        if self.headers.get(AUTH_HEADER) != AUTH_VALUE:
            self.send_json({"ok": False, "error": "recorder authentication required"}, 403)
            return False
        return True

    def do_GET(self):
        u = urlsplit(self.path)
        if not u.path.startswith(PREFIX):
            return self.send_json({"ok": False, "error": "not found"}, 404)
        if not self.authorised():
            return
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == PREFIX + "state":
                with LOCK:
                    return self.send_json(self.store.state())
            if u.path == PREFIX + "audio":
                with LOCK:
                    data = self.store.take_bytes(q.get("item", ""), q.get("which", "current"), q.get("revision"))
                return self.send_body(data, "audio/wav")
        except ValueError as e:
            return self.send_json({"ok": False, "error": str(e)}, 404)
        self.send_json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        path = urlsplit(self.path).path
        actions = {"save": Store.save_take, "approve": Store.approve, "correction": Store.correction}
        name = path[len(PREFIX):] if path.startswith(PREFIX) else ""
        if name not in actions:
            return self.send_json({"ok": False, "error": "not found"}, 404)
        if not self.authorised():
            return
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > MAX_BODY:
            return self.send_json({"ok": False, "error": "invalid body size"}, 413)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("invalid request")
            with LOCK:
                result = actions[name](self.store, payload)
            self.send_json(result)
        except ValueError as e:
            self.send_json({"ok": False, "error": str(e)}, 400)
        except Exception as e:  # pragma: no cover - reported, not hidden
            self.send_json({"ok": False, "error": "server error: %s" % e}, 500)


def purge_test(data: str, tag: str) -> int:
    """Remove every take and correction made under a disposable test speaker name."""
    if not tag.startswith("TEST-"):
        raise SystemExit("the tag must start with TEST-")
    reg = read_json(os.path.join(data, "recordings.json"), None)
    removed_files = 0
    if reg:
        for item_id in list(reg["entries"]):
            e = reg["entries"][item_id]
            keep = [t for t in e["history"] if t.get("recordedBy") != tag]
            for t in e["history"]:
                if t.get("recordedBy") == tag:
                    for rel in (t["file"], t["original"]):
                        p = os.path.join(data, rel)
                        if os.path.exists(p):
                            os.remove(p)
                            removed_files += 1
            if len(keep) == len(e["history"]):
                continue
            if keep:
                raise SystemExit(f"{item_id}: has non-test takes as well; not purging automatically")
            del reg["entries"][item_id]
        write_json(os.path.join(data, "recordings.json"), reg)
    corr = read_json(os.path.join(data, "corrections.json"), None)
    removed_corr = 0
    if corr:
        before = len(corr["entries"])
        corr["entries"] = [c for c in corr["entries"] if c.get("by") != tag]
        removed_corr = before - len(corr["entries"])
        write_json(os.path.join(data, "corrections.json"), corr)
    print(f"purged {removed_files} files and {removed_corr} corrections made by {tag}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--data", required=True)
    s.add_argument("--queue", required=True)
    s.add_argument("--canto-module", required=True,
                   help="the Cantonese recorder's server.py, for its WAV normaliser")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=9485)
    t = sub.add_parser("purge-test")
    t.add_argument("--data", required=True)
    t.add_argument("--tag", required=True)
    a = ap.parse_args()
    if a.cmd == "purge-test":
        return purge_test(a.data, a.tag)
    global NORMALISE
    NORMALISE = load_normaliser(a.canto_module)
    Handler.store = Store(a.data, a.queue)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"Seyip recorder listening on http://{a.host}:{a.port} data={a.data}", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
