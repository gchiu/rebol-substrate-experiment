#!/usr/bin/env python3
"""M6: static VOCAB-1 binding audit.

Reports set-words inside application function bodies that name a global defined
at the top level of a *different* source file (a cross-source write).  Those are
the assignments where lexical binding can differ from a dynamic lookup.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "examples/glon-worlds-g3b/server.glon"
MODULES = [ROOT / "modules/web.glon", ROOT / "modules/json.glon",
           ROOT / "glon-lib/http.glon", ROOT / "glon-lib/sqlite.glon",
           ROOT / "glon-lib/sec.glon", ROOT / "glon-lib/task.glon",
           ROOT / "glon-lib/loop.glon", ROOT / "glon-lib/file.glon",
           ROOT / "glon-lib/file-stream.glon", ROOT / "glon-lib/prelude.glon",
           ROOT / "glon-lib/strings.glon", ROOT / "glon-lib/strings-ext.glon"]

TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_/?!+*<>=.-]*")
SETWORD = re.compile(r"([A-Za-z_][A-Za-z0-9_/?!+*<>=.-]*)\s*:")
TOP_GLOBAL = re.compile(r"^([A-Za-z_][A-Za-z0-9_/?!+*<>=.-]*)\s*:", re.M)


def strip_comments(src):
    out = []
    for line in src.splitlines():
        in_str = False
        buf = []
        for ch in line:
            if ch == '"':
                in_str = not in_str
            if ch == ';' and not in_str:
                break
            buf.append(ch)
        out.append(''.join(buf))
    return '\n'.join(out)


def block_end(s, i):
    depth = 0
    in_str = False
    while i < len(s):
        c = s[i]
        if c == '"':
            in_str = not in_str
        elif not in_str:
            if c == '[':
                depth += 1
            elif c == ']':
                depth -= 1
                if depth == 0:
                    return i + 1
        i += 1
    return len(s)


def functions(src):
    pat = re.compile(r"([A-Za-z_][A-Za-z0-9_/?!+*<>=.-]*)\s*:\s*func\b")
    for m in pat.finditer(src):
        name = m.group(1)
        j = m.end()
        while j < len(src) and src[j] in ' \t\r\n':
            j += 1
        if j < len(src) and src[j] == '[':
            aend = block_end(src, j)
            k = aend
            while k < len(src) and src[k] in ' \t\r\n':
                k += 1
            if k < len(src) and src[k] == '[':
                yield name, src[k:block_end(src, k)]


def main():
    module_globals = {}
    for path in MODULES:
        if not path.exists():
            continue
        for name in TOP_GLOBAL.findall(strip_comments(path.read_text())):
            module_globals.setdefault(name, path.name)
    app_src = strip_comments(APP.read_text())
    app_globals = set(TOP_GLOBAL.findall(app_src))

    hits = []
    for fname, body in functions(app_src):
        for name in SETWORD.findall(body):
            if name in fname:
                continue
            if name in module_globals:
                hits.append((fname, name, module_globals[name]))
    if not hits:
        print("VOCAB_AUDIT: no cross-source set-word writes")
    else:
        for fname, name, src in hits:
            print("VOCAB_AUDIT: %s writes %s (defined in %s)" % (fname, name, src))
    print("app globals:", len(app_globals))
    return 0


if __name__ == "__main__":
    sys.exit(main())
