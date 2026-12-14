#!/usr/bin/env python3
"""Prepare a candidate root Caddyfile with the experimental preview path route.

Reads the operator-owned root Caddyfile (usually /etc/caddy/Caddyfile), finds
the existing `preview.canto.tungjung.nz { ... }` site block, inserts the
committed experimental `/experimental/vocabulary-01/` routes, and writes a
candidate Caddyfile for validation. It never edits the input file.

If the preview site block has the historical simple layout with site-wide
`basic_auth` / `root` / `file_server` (and possibly shared `redir`, `header`,
etc.), those shared-preview directives are moved into a final catch-all
`handle { ... }` so the more-specific experimental routes run first and the
existing shared preview auth/root/behaviour is preserved. If the site block is
already structured with `handle`/`route` blocks, the script refuses to
auto-move anything and only inserts the experimental routes before the first
existing handle; any remaining site-wide basic_auth/root/file_server causes a
safe refusal for manual operator review.
"""
from __future__ import annotations

import argparse
import difflib
import os
import re
import stat
import sys
from pathlib import Path

HOST = "preview.canto.tungjung.nz"
MARK_BEGIN = "# BEGIN GL-LANGUAGES-VOCABULARY-01 EXPERIMENTAL PATH"
MARK_END = "# END GL-LANGUAGES-VOCABULARY-01 EXPERIMENTAL PATH"

# Directives that belong to the shared preview catch-all when the existing
# preview site block uses the historical simple (non-handle) layout.
SHARED_ROUTING = {
    "basic_auth", "root", "file_server", "redir", "rewrite", "try_files",
    "respond", "header", "request_body", "reverse_proxy", "php_fastcgi",
    "templates", "uri",
}
SITE_LEVEL = {"encode", "tls", "log", "bind"}


def default_snippet() -> Path:
    repo = Path(__file__).resolve().parents[3]
    return repo / "integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy"


def strip_comment(line: str) -> str:
    out = []
    quote = None
    escape = False
    for ch in line:
        if quote:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\" and quote == '"':
                escape = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', '`'):
            quote = ch
            out.append(ch)
        elif ch == '#':
            break
        else:
            out.append(ch)
    return "".join(out)


def brace_delta(line: str) -> int:
    code = strip_comment(line)
    # Ignore braces inside quoted strings/backticks.
    depth = 0
    i = 0
    while i < len(code):
        ch = code[i]
        if ch in ('"', '`'):
            q = ch
            i += 1
            while i < len(code):
                if code[i] == '\\' and q == '"':
                    i += 2
                    continue
                if code[i] == q:
                    break
                i += 1
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        i += 1
    return depth


def find_preview_block(lines):
    matches = []
    for i, line in enumerate(lines):
        code = strip_comment(line)
        if not re.search(r"\b" + re.escape(HOST) + r"\b", code):
            continue
        stripped = code.strip()
        if not stripped.startswith(("preview.", "https://preview.", "http://preview.")):
            continue
        if "{" not in code:
            continue
        depth = 0
        end = None
        for j in range(i, len(lines)):
            depth += brace_delta(lines[j])
            if j == i and depth <= 0:
                # Opening `{` and closing `}` on one line or malformed.
                if depth == 0:
                    end = j
                    break
                raise SystemExit("unsupported single-line preview site block at line %d" % (i + 1))
            if depth == 0:
                end = j
                break
        if end is None:
            raise SystemExit("unbalanced preview site block starting at line %d" % (i + 1))
        matches.append((i, end))
    if not matches:
        raise SystemExit("could not find a preview.canto.tungjung.nz { ... } site block")
    if len(matches) != 1:
        raise SystemExit("found multiple preview.canto.tungjung.nz site blocks; refusing to guess")
    return matches[0]


def parse_statements(inner_lines):
    """Split inner site-block lines into comments/blank lines and statements."""
    stmts = []
    i = 0
    while i < len(inner_lines):
        line = inner_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            stmts.append(("trivia", [line]))
            i += 1
            continue
        start = i
        depth = brace_delta(line)
        while depth > 0 and i + 1 < len(inner_lines):
            i += 1
            depth += brace_delta(inner_lines[i])
        if depth != 0:
            raise SystemExit("unbalanced brace in site-block statement near: %r" % line.strip())
        stmts.append(("stmt", inner_lines[start:i + 1]))
        i += 1
    return stmts


def keyword(stmt_lines):
    first = ""
    for line in stmt_lines:
        code = strip_comment(line).strip()
        if code:
            first = code.split(None, 1)[0]
            break
    return first


def indent_lines(lines, prefix="    "):
    return [prefix + line if line.strip() else line for line in lines]


def format_block(lines):
    return "".join(line if line.endswith("\n") else line + "\n" for line in lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/etc/caddy/Caddyfile")
    ap.add_argument("--snippet", default=str(default_snippet()))
    ap.add_argument("--output", default="/etc/caddy/Caddyfile.new")
    args = ap.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)
    if in_path.resolve() == out_path.resolve():
        raise SystemExit("input and output must differ")
    if not in_path.exists():
        raise SystemExit("missing input: %s" % in_path)
    snippet_path = Path(args.snippet)
    if not snippet_path.exists():
        raise SystemExit("missing snippet: %s" % snippet_path)

    original = in_path.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    snippet_raw = snippet_path.read_text(encoding="utf-8")
    if MARK_BEGIN in original or "handle /experimental/vocabulary-01/" in original or \
            "redir /experimental/vocabulary-01 " in original:
        raise SystemExit("experimental vocabulary route already present in %s; nothing changed" % in_path)
    # Insert only the route body (skip the snippet file's explanatory preamble).
    snippet_lines_all = snippet_raw.splitlines(keepends=True)
    first_route = next((i for i, line in enumerate(snippet_lines_all)
                        if line.strip() and not line.lstrip().startswith("#")), None)
    if first_route is None:
        raise SystemExit("snippet has no route directives: %s" % snippet_path)
    snippet = "".join(snippet_lines_all[first_route:])

    start, end = find_preview_block(lines)
    opening = lines[start]
    closing = lines[end]
    if brace_delta(opening) != 1 or closing.strip() != "}":
        raise SystemExit("preview site block layout is not a simple multi-line block; refusing")
    inner = lines[start + 1:end]
    stmts = parse_statements(inner)
    stmt_keywords = [keyword(s[1]) for s in stmts if s[0] == "stmt"]
    existing_handles = [k for k in stmt_keywords if k in ("handle", "handle_path", "route")]
    global_auth_root = [k for k in stmt_keywords if k in ("basic_auth", "root", "file_server", "reverse_proxy")]

    snippet_lines = snippet if snippet.endswith("\n") else snippet + "\n"
    prepared = []
    prepared.extend(lines[:start + 1])

    if existing_handles:
        if global_auth_root:
            raise SystemExit(
                "preview site block has both existing handle/route and site-wide %s; "
                "refusing to auto-edit, please restructure manually" % ", ".join(sorted(set(global_auth_root))))
        # Insert our routes immediately before the first existing handle/route.
        first_handle_stmt = next(idx for idx, s in enumerate(stmts)
                                 if s[0] == "stmt" and keyword(s[1]) in ("handle", "handle_path", "route"))
        before = []
        after = []
        for idx, (kind, stmt_lines) in enumerate(stmts):
            target = before if idx < first_handle_stmt else after
            target.extend(stmt_lines)
        prepared.extend(before)
        prepared.append("    %s\n" % MARK_BEGIN)
        prepared.append(snippet_lines)
        prepared.append("    %s\n" % MARK_END)
        prepared.extend(after)
    else:
        kept = []
        moved = []
        unsupported = sorted(set(k for k in stmt_keywords if k not in SHARED_ROUTING and k not in SITE_LEVEL))
        if unsupported:
            raise SystemExit(
                "unsupported top-level preview directives: %s; refusing to auto-edit, please restructure manually" %
                ", ".join(unsupported))
        if not any(k in SHARED_ROUTING for k in stmt_keywords):
            raise SystemExit("preview site block has no recognized shared-preview routing directives; refusing to auto-edit")
        for kind, stmt_lines in stmts:
            if kind == "trivia":
                kept.extend(stmt_lines)
                continue
            kw = keyword(stmt_lines)
            if kw in SHARED_ROUTING:
                moved.extend(stmt_lines)
            elif kw in SITE_LEVEL:
                kept.extend(stmt_lines)
            else:
                raise SystemExit("unexpected preview directive %r; refusing to auto-edit" % kw)
        # Trim trailing blank lines from kept, then add experimental block and catch-all.
        while kept and not kept[-1].strip():
            kept.pop()
        prepared.extend(kept)
        if prepared and prepared[-1].strip() and not prepared[-1].endswith("\n"):
            prepared[-1] += "\n"
        prepared.append("\n    %s\n" % MARK_BEGIN)
        prepared.append(snippet_lines)
        prepared.append("    %s\n\n" % MARK_END)
        prepared.append("    # Existing shared curriculum preview (preserved; auth/root kept here)\n")
        prepared.append("    handle {\n")
        prepared.extend(indent_lines(moved, "        "))
        prepared.append("    }\n")

    prepared.append(closing)
    if end + 1 < len(lines):
        prepared.extend(lines[end + 1:])
    candidate = format_block(prepared)

    # Show the diff for operator review.
    diff = difflib.unified_diff(original.splitlines(keepends=True), candidate.splitlines(keepends=True),
                                fromfile=str(in_path), tofile=str(out_path), n=3)
    sys.stdout.writelines(diff)
    mode = stat.S_IMODE(in_path.stat().st_mode)
    out_path.write_text(candidate, encoding="utf-8")
    os.chmod(out_path, mode)
    print("\nWrote candidate %s (mode %04o); input unchanged." % (out_path, mode))
    return 0


if __name__ == "__main__":
    sys.exit(main())
