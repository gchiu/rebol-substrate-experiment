#!/usr/bin/env python3
"""Prepare the root Caddyfile with the dedicated Seyip login (GL-LANG-SEYIP-03).

Run as root by the operator. It writes a candidate file and never touches the
input. It inserts a marked block of two handles into the
preview.canto.tungjung.nz site block, directly before the existing
GL-LANGUAGES-VOCABULARY-01 experimental block (or before its
`handle /experimental/vocabulary-01/* {` if the marker is absent):

  /experimental/vocabulary-01/seyip-recorder*   teacher, <user>
  /experimental/vocabulary-01/taishanese-01*    canto, teacher, <user>

Both handles proxy to the loopback preview Caddy (127.0.0.1:9481), which checks
the same logins again. That Caddy also injects the recorder's header. The
canto and teacher hashes are copied from the existing
/experimental/vocabulary-01/* handle, and the new user's hash is read from
--hash-file. No hash or password is printed.

  root_caddy_seyip_login.py --input /etc/caddy/Caddyfile --output /etc/caddy/Caddyfile.new \
      --hash-file /home/graham/glon-languages/private/.preview-quin-hash [--user quin]
"""
from __future__ import annotations

import argparse
import os
import re
import stat
import sys
from pathlib import Path

BEGIN = "# BEGIN GL-LANG-SEYIP-03 DEDICATED SEYIP LOGIN"
END = "# END GL-LANG-SEYIP-03 DEDICATED SEYIP LOGIN"
VOCAB_MARK = "BEGIN GL-LANGUAGES-VOCABULARY-01 EXPERIMENTAL PATH"
CATCH = re.compile(r"^(\s*)handle /experimental/vocabulary-01/\* \{\s*$")
HASH = re.compile(r"^\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}$")


def block_lines(lines: list[str], start: int) -> list[str]:
    depth, out = 0, []
    for line in lines[start:]:
        out.append(line)
        depth += line.count("{") - line.count("}")
        if depth == 0:
            return out
    raise SystemExit("unbalanced braces after the /experimental/vocabulary-01/* handle")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--hash-file", required=True)
    ap.add_argument("--user", default="quin")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_-]{1,31}", a.user) or a.user in ("canto", "teacher"):
        raise SystemExit("invalid user name")
    src = Path(a.input)
    text = src.read_text(encoding="utf-8")
    if BEGIN in text:
        raise SystemExit("the dedicated Seyip login block is already present; nothing to do")
    new_hash = Path(a.hash_file).read_text(encoding="utf-8").strip()
    if not HASH.match(new_hash):
        raise SystemExit("--hash-file does not hold one bcrypt hash")
    lines = text.split("\n")
    catch = [i for i, l in enumerate(lines) if CATCH.match(l)]
    if len(catch) != 1:
        raise SystemExit(f"expected one 'handle /experimental/vocabulary-01/* {{' line, found {len(catch)}")
    ind = CATCH.match(lines[catch[0]]).group(1)
    creds = {}
    for l in block_lines(lines, catch[0]):
        parts = l.split()
        if len(parts) == 2 and parts[0] in ("canto", "teacher") and HASH.match(parts[1]):
            creds[parts[0]] = parts[1]
    if set(creds) != {"canto", "teacher"}:
        raise SystemExit("could not find both canto and teacher hashes in the vocabulary-01 handle")
    if a.user in text.split():
        raise SystemExit(f"user {a.user} already appears in the Caddyfile")
    at = next((i for i, l in enumerate(lines) if VOCAB_MARK in l), catch[0])
    i2, i3 = ind + "    ", ind + "        "

    def handle(path, users):
        return ([f"{ind}handle {path} {{", f"{i2}uri strip_prefix /experimental/vocabulary-01", f"{i2}basic_auth {{"]
                + [f"{i3}{u} {h}" for u, h in users]
                + [f"{i2}}}", f"{i2}reverse_proxy https://127.0.0.1:9481 {{", f"{i3}transport http {{",
                   f"{i3}    tls_insecure_skip_verify", f"{i3}}}", f"{i2}}}", f"{ind}}}"])

    block = ([f"{ind}{BEGIN}",
              f"{ind}# Seyip recorder and Seyip lessons; {a.user} is the native speaker's login and opens nothing else."]
             + handle("/experimental/vocabulary-01/seyip-recorder*", [("teacher", creds["teacher"]), (a.user, new_hash)])
             + handle("/experimental/vocabulary-01/taishanese-01*",
                      [("canto", creds["canto"]), ("teacher", creds["teacher"]), (a.user, new_hash)])
             + [f"{ind}{END}"])
    out = Path(a.output)
    out.write_text("\n".join(lines[:at] + block + lines[at:]), encoding="utf-8")
    os.chmod(out, stat.S_IMODE(src.stat().st_mode))
    print(f"wrote {out}: inserted {len(block)} lines before line {at + 1} ({'vocabulary marker' if at != catch[0] else 'vocabulary handle'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
