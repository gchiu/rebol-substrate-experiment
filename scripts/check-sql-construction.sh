#!/bin/sh
# scripts/check-sql-construction.sh -- GLON-WEB-FOUNDATION-01 WF-3.
#
# Flags Glon code that builds SQL text by joining it (s/+) to anything that is
# not a string literal: a variable, a function result, an integer rendered with
# s/from-int.  Values belong in parameters (sqlite/run, sqlite/one, sqlite/do
# or sqlite/bind-*), never in the SQL text.
#
# A join that is genuinely safe (for example a constant column list, or text
# built only from database integer ids) may stay if its line ends with
#     ;; sql-ok: <reason>
# with a non-empty reason AND the line is recorded in the reviewed allowlist
# (scripts/sql-ok-allowlist.txt: "path<TAB>sha256 of the trimmed line<TAB>
# reviewer note").  A new or edited exception therefore fails until someone
# reviews it and records it; an allowlist entry whose line is gone fails too.
# Every exception is listed with its reason on each run.
#
# This check is a heuristic aid.  It supplements code review and the
# injection regression tests (tests/web-foundation); it does not replace them,
# and passing it does not prove code is free of injection.
#
# usage: scripts/check-sql-construction.sh [--allowlist FILE] [PATH...]
#        default PATHs: apps examples modules demo (every *.glon below them)
# exit:  0 clean, 1 findings, 2 usage error
set -u
cd "$(dirname "$0")/.." || exit 2
exec python3 - "$@" <<'PY'
import hashlib, os, re, sys

args = sys.argv[1:]
allow_path = "scripts/sql-ok-allowlist.txt"
if args[:1] == ["--allowlist"]:
    if len(args) < 2: sys.exit(2)
    allow_path, args = args[1], args[2:]
roots = args or ["apps", "examples", "modules", "demo"]

SQL = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|REPLACE|WHERE|VALUES|FROM|JOIN|SET|"
                 r"ORDER BY|GROUP BY|LIMIT|OFFSET|RETURNING|PRAGMA|CREATE|DROP|ALTER)\b"
                 r"|^\s*(select|insert|update|delete|with)\b")
TOKEN = re.compile(r'"[^"]*"|;;.*|\S+')
STOP = {"func", "[", "]", "either", "judge", "reduce"}

def files():
    for r in roots:
        if os.path.isfile(r): yield r; continue
        for d, _, fs in os.walk(r):
            for f in sorted(fs):
                if f.endswith(".glon"): yield os.path.join(d, f)

def line_hash(line): return hashlib.sha256(line.strip().encode()).hexdigest()

allow = {}
if os.path.exists(allow_path):
    for n, l in enumerate(open(allow_path, encoding="utf-8"), 1):
        if not l.strip() or l.startswith("#"): continue
        p = l.rstrip("\n").split("\t")
        if len(p) < 3 or not p[2].strip():
            print(f"FAIL {allow_path}:{n}: entry needs path, hash and a reviewer note"); allow[("?", str(n))] = None
            continue
        allow[(p[0], p[1])] = p[2]

findings, exceptions, seen = [], [], set()
for path in files():
    tainted = set()
    for n, raw in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        toks = TOKEN.findall(raw)
        comment = next((t for t in toks if t.startswith(";;")), "")
        toks = [t for t in toks if not t.startswith(";;")]
        if "s/+" not in toks: continue
        lits = [t for t in toks if t.startswith('"')]
        sql_here = any(SQL.search(t[1:-1]) for t in lits)
        refs = [t for t in toks if t in tainted]
        setw = toks[0][:-1] if len(toks) > 1 and toks[0].endswith(":") and toks[1] == "s/+" else None
        if not sql_here and not refs: continue
        if setw: tainted.add(setw)
        bad = []
        for t in toks[toks.index("s/+") + 1:]:
            if t in STOP: break
            if t == "s/+" or t.startswith('"') or t in tainted: continue
            bad.append(t)
        if not bad: continue
        m = re.match(r";;\s*sql-ok:\s*(.*)$", comment)
        where = f"{path}:{n}"
        if not m:
            findings.append(f"FAIL {where}: SQL joined to non-literal {', '.join(bad)}: {raw.strip()[:140]}")
            continue
        reason = m.group(1).strip()
        key = (path, line_hash(raw))
        seen.add(key)
        if not reason:
            findings.append(f"FAIL {where}: sql-ok without a reason")
        elif key not in allow:
            findings.append(f"FAIL {where}: sql-ok exception not reviewed (add to {allow_path}: {path}\t{key[1]}\t<reviewer note>)")
        else:
            exceptions.append(f"  exception {where}: {reason} [reviewed: {allow[key]}]")

def scanned(path):
    return any(path == r or path.startswith(r.rstrip("/") + "/") for r in roots)
for key in allow:
    if key[0] != "?" and key not in seen and scanned(key[0]):
        findings.append(f"FAIL {allow_path}: stale entry {key[0]} {key[1][:12]}… (line changed or removed; review again)")

print(f"sql-ok exceptions: {len(exceptions)}")
for e in exceptions: print(e)
for f in findings: print(f)
print(f"SQL_CONSTRUCTION {'PASS' if not findings else 'FAIL'}: {len(findings)} finding(s)")
sys.exit(1 if findings else 0)
PY
