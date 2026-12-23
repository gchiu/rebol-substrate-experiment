#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 forced command for the off-server backup pull key.

Installed as the only thing one SSH key may run (authorized_keys):

  restrict,command="/usr/bin/python3 /home/graham/glon-ops/bin/glon_backup_serve.py" ssh-ed25519 AAAA... glon-backup-pull

The client sends one of these as its SSH command (SSH_ORIGINAL_COMMAND):
  list              JSON: the encrypted archives in the outbox (name, size,
                    sha256, stamp) and the backup and health status
  get NAME          the bytes of one outbox archive or manifest
  ack NAME SHA256   record that the client stored and verified NAME
  status            JSON: backup status, health summary and the last ack
Anything else is refused. Only files in <dest>/outbox whose names match the
backup naming pattern can be read; nothing can be written except the ack log.
"""
import json, os, re, sys, time

DEST = os.environ.get("GLON_BACKUP_DEST", os.path.expanduser("~/glon-backups"))
HEALTH = os.environ.get("GLON_HEALTH_FILE", os.path.expanduser("~/glon-ops/state/health.json"))
NAME = re.compile(r"^\d{8}T\d{6}Z(-[a-z0-9-]{1,24})?\.(tar\.zst\.cms|manifest\.json)$")
SHA = re.compile(r"^[0-9a-f]{64}$")


def load(path):
    try:
        return json.load(open(path))
    except Exception:  # noqa: BLE001
        return None


def status():
    acks = os.path.join(DEST, "state", "pulls.jsonl")
    last = None
    if os.path.exists(acks):
        lines = open(acks).read().splitlines()
        last = json.loads(lines[-1]) if lines else None
    h = load(HEALTH) or {}
    return {"backup": load(os.path.join(DEST, "state", "status.json")),
            "health": {"ok": h.get("ok"), "checked_at": h.get("checked_at"), "alerts": h.get("alerts")},
            "last_ack": last, "server_time": int(time.time())}


def main():
    cmd = os.environ.get("SSH_ORIGINAL_COMMAND", "").split()
    out = os.path.join(DEST, "outbox")
    if cmd == ["list"]:
        items = []
        for n in sorted(os.listdir(out)):
            if NAME.match(n) and n.endswith(".manifest.json"):
                m = load(os.path.join(out, n)) or {}
                a = m.get("archive") or {}
                if a.get("name") and os.path.exists(os.path.join(out, a["name"])):
                    items.append({"stamp": m.get("stamp"), "archive": a["name"], "bytes": a.get("bytes"),
                                  "sha256": a.get("sha256"), "manifest": n})
        json.dump({"archives": items, **status()}, sys.stdout)
        return 0
    if len(cmd) == 2 and cmd[0] == "get" and NAME.match(cmd[1]):
        p = os.path.join(out, cmd[1])
        if not os.path.isfile(p):
            print("no such backup", file=sys.stderr)
            return 2
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 16), b""):
                sys.stdout.buffer.write(b)
        return 0
    if len(cmd) == 3 and cmd[0] == "ack" and NAME.match(cmd[1]) and SHA.match(cmd[2]):
        m = load(os.path.join(out, cmd[1].replace(".tar.zst.cms", ".manifest.json"))) or {}
        good = (m.get("archive") or {}).get("sha256") == cmd[2]
        with open(os.path.join(DEST, "state", "pulls.jsonl"), "a") as f:
            f.write(json.dumps({"name": cmd[1], "sha256_ok": good, "at": int(time.time()),
                                "client": os.environ.get("SSH_CLIENT", "").split(" ")[0]}) + "\n")
        print("ack recorded" if good else "ack recorded: CHECKSUM MISMATCH")
        return 0 if good else 3
    if cmd == ["status"]:
        json.dump(status(), sys.stdout)
        return 0
    print("refused: allowed commands are list, get NAME, ack NAME SHA256, status", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
