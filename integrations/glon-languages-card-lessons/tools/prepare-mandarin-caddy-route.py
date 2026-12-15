#!/usr/bin/env python3
"""Prepare a candidate operator root Caddyfile with the Mandarin-01 route.

Reads the operator-owned root Caddyfile, locates the existing
`preview.canto.tungjung.nz { ... }` site block (which already has the
vocabulary experimental handles), inserts the marked GL-LANGUAGES-MANDARIN-01
handlers before the first existing handle/route, and writes a candidate file.
It never edits or reloads the live root config; the operator validates,
installs mode 0600 and sends SIGUSR1 per the release policy §10.8.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
from pathlib import Path

HOST = "preview.canto.tungjung.nz"
MARK_BEGIN = "# BEGIN GL-LANGUAGES-MANDARIN-01 EXPERIMENTAL PATH"
MARK_END = "# END GL-LANGUAGES-MANDARIN-01 EXPERIMENTAL PATH"
ROOT = Path(__file__).resolve().parent.parent
SNIPPET = ROOT / "mandarin/evaluation/preview.canto.tungjung.nz.caddy"


def load_existing_helper():
    path = Path(__file__).resolve().parent / "prepare-preview-caddy-route.py"
    spec = importlib.util.spec_from_file_location("prepare_preview_caddy_route", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/etc/caddy/Caddyfile")
    ap.add_argument("--snippet", default=str(SNIPPET))
    ap.add_argument("--output", default="/etc/caddy/Caddyfile.new")
    args = ap.parse_args()
    helper = load_existing_helper()
    in_path = Path(args.input)
    out_path = Path(args.output)
    if in_path.resolve() == out_path.resolve():
        raise SystemExit("input and output must differ")
    if not in_path.exists():
        raise SystemExit("missing input: " + str(in_path))
    snippet_path = Path(args.snippet)
    if not snippet_path.exists():
        raise SystemExit("missing snippet: " + str(snippet_path))
    original = in_path.read_text(encoding="utf-8")
    if MARK_BEGIN in original or "handle /experimental/mandarin-01/" in original or \
            "redir /experimental/mandarin-01 " in original:
        raise SystemExit("experimental mandarin route already present in %s; nothing changed" % in_path)
    lines = original.splitlines(keepends=True)
    start, end = helper.find_preview_block(lines)
    opening = lines[start]
    closing = lines[end]
    if helper.brace_delta(opening) != 1 or closing.strip() != "}":
        raise SystemExit("preview site block layout is not a simple multi-line block; refusing")
    inner = lines[start + 1:end]
    stmts = helper.parse_statements(inner)
    handle_indices = [idx for idx, (kind, stmt_lines) in enumerate(stmts)
                      if kind == "stmt" and helper.keyword(stmt_lines) in ("handle", "handle_path", "route")]
    if not handle_indices:
        raise SystemExit("preview site block has no existing handle/route; follow the vocabulary activation runbook layout first")
    first_handle = handle_indices[0]
    raw_snippet = snippet_path.read_text(encoding="utf-8").splitlines(keepends=True)
    first_route = next((i for i, line in enumerate(raw_snippet)
                        if line.strip() and not line.lstrip().startswith("#")), None)
    if first_route is None:
        raise SystemExit("snippet has no route directives")
    snippet_lines = "".join(raw_snippet[first_route:])
    if not snippet_lines.endswith("\n"):
        snippet_lines += "\n"
    prepared = []
    prepared.extend(lines[:start + 1])
    before, after = [], []
    for idx, (kind, stmt_lines) in enumerate(stmts):
        (before if idx < first_handle else after).extend(stmt_lines)
    prepared.extend(before)
    prepared.append("    %s\n" % MARK_BEGIN)
    prepared.append(snippet_lines)
    prepared.append("    %s\n" % MARK_END)
    prepared.extend(after)
    prepared.append(closing)
    prepared.extend(lines[end + 1:])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(prepared), encoding="utf-8")
    print(f"Wrote candidate root Caddyfile: {out_path} (existing vocabulary route preserved; Mandarin route inserted before first existing handle)")


if __name__ == "__main__":
    main()
