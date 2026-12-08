#!/usr/bin/env python3
"""modules/web.glon form decoding: semantics and bounded stack depth.

GL-RUNTIME-REQUEST-ISOLATION.  wp/url-decode-loop, wp/form-check-loop,
wp/form-scan and wp/find-byte used to recurse once per byte or field, so a
form of about 70 bytes halted the machine.  This test checks them against an
independent reference of their documented behaviour on generated and edge-case
inputs, then on inputs far beyond the old limit.

    python3 tests/web/forms_test.py --glon ./glon
"""
import argparse
import os
import random
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB = os.path.join(ROOT, "modules", "web.glon")
HEX = "0123456789abcdefABCDEF"


class Malformed(Exception):
    pass


def decode(s, i=0, out=""):
    """wp/url-decode-loop: '+' is a space, %HH a byte; bad escapes raise."""
    b = bytearray(out.encode("latin-1"))
    while i < len(s):
        c = s[i]
        if c == "%":
            h, l = s[i + 1:i + 2], s[i + 2:i + 3]
            if not h or not l or h not in HEX or l not in HEX:
                raise Malformed
            b.append(int(h + l, 16))
            i += 3
        else:
            b.append(32 if c == "+" else ord(c))
            i += 1
    return bytes(b)


def check(s, i=0):
    """wp/form-check-loop: 1, or raise on any malformed escape from i."""
    while i < len(s):
        if s[i] == "%":
            h, l = s[i + 1:i + 2], s[i + 2:i + 3]
            if not h or not l or h not in HEX or l not in HEX:
                raise Malformed
            i += 3
        else:
            i += 1
    return 1


def find_byte(s, frm, ch):
    j = s.find(ch, max(frm, 0))
    return j


def form_scan(s, key, pos):
    """wp/form-scan: key at pos, then after each '&'; the decoded value or None."""
    while pos < len(s):
        if s.startswith(key, pos) and s[pos + len(key):pos + len(key) + 1] == "=":
            start = pos + len(key) + 1
            end = s.find("&", start)
            if end < 0:
                end = len(s)
            return decode(s[start:end])
        amp = s.find("&", pos)
        if amp < 0:
            return None
        pos = amp + 1
    return None


def ref(fn, *a):
    try:
        v = fn(*a)
    except Malformed:
        return ("SIN",)
    if v is None:
        return ("NONE",)
    if isinstance(v, int):
        return ("INT", v)
    return ("STR", v)


EMIT = r'''[
emit: func [x] [
    either sin? x [ s/print "SIN" ] [
        either = x none [ s/print "NONE" ] [
            either s/raw-string? x [
                s/print s/+ "STR " s/from-int s/length x
                s/print x
            ] [ s/print s/+ "INT " s/from-int x ]
        ]
    ]
]
none
]
'''


def glon_str(s):
    assert '"' not in s and "\\" not in s and "^" not in s
    return '"' + s + '"'


def rep(name, piece, n):
    """Glon statements that set `name` to piece repeated n times, by doubling
    (no helper from the module under test, and no long literal: the parser
    limits the size of one literal)."""
    code = ["%s: \"\"" % name, "%s-acc: %s" % (name, glon_str(piece))]
    while n:
        if n & 1:
            code.append("%s: s/+ %s %s-acc" % (name, name, name))
        n >>= 1
        if n:
            code.append("%s-acc: s/+ %s-acc %s-acc" % (name, name, name))
    return " ".join(code) + " "


def run_glon(glon, exprs, td, tag):
    files = [os.path.join(td, "emit.glon")]
    with open(files[0], "w") as f:
        f.write(EMIT)
    for k in range(0, len(exprs), 120):
        p = os.path.join(td, "%s%04d.glon" % (tag, k))
        with open(p, "w") as f:
            f.write("[\n" + "\n".join("emit judge [ %s ]" % e for e in exprs[k:k + 120]) + "\nnone\n]\n")
        files.append(p)
    r = subprocess.run([glon, WEB] + files, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
    out = r.stdout.split(b"\n")
    res, i = [], 0
    while i < len(out):
        line = out[i]
        if line.startswith(b"STR "):
            n = int(line[4:])
            # the value may contain newlines: take exactly n bytes
            rest = b"\n".join(out[i + 1:])
            res.append(("STR", rest[:n]))
            consumed = rest[:n].count(b"\n") + 1
            i += 1 + consumed
            continue
        if line == b"SIN":
            res.append(("SIN",))
        elif line == b"NONE":
            res.append(("NONE",))
        elif line.startswith(b"INT "):
            res.append(("INT", int(line[4:])))
        elif b"halted" in line or b"error" in line:
            res.append(("HALT", line))
        i += 1
    return res, r.returncode, r.stdout[-400:]


def main():
    global WEB
    ap = argparse.ArgumentParser()
    ap.add_argument("--glon", default=os.path.join(ROOT, "glon"))
    ap.add_argument("--random", type=int, default=600)
    ap.add_argument("--web", default=WEB)
    args = ap.parse_args()
    WEB = args.web
    fails = 0

    rng = random.Random(20261208)
    alpha = "ab%+&=0129AFfgZ"
    edge = ["", "%", "%4", "%41", "%4g", "%G1", "+", "++", "a+b", "%2B", "%25", "%2",
            "%%41", "a&b", "&", "&&", "a=", "=a", "a=b&a=c", "b=1&a=2", "a=%41%42",
            "a=%4", "%ff%00", "x%", "a=1&ab=2", "ab=1&a=2", "a=+%20+", "a=%e4%bd%a0"]
    strs = edge + ["".join(rng.choice(alpha) for _ in range(rng.randint(0, 40)))
                   for _ in range(args.random)]
    exprs, want = [], []
    for s in strs:
        q = glon_str(s)
        i = rng.randint(0, 3)
        exprs.append("wp/url-decode-loop %s 0 \"\"" % q); want.append(ref(decode, s))
        exprs.append("wp/url-decode-loop %s %d \"pre\"" % (q, i)); want.append(ref(decode, s, i, "pre"))
        j = rng.randint(0, 3)
        exprs.append("wp/form-check-loop %s %d" % (q, j)); want.append(ref(check, s, j))
        for key in ("a", "ab", "b"):
            pos = rng.choice([0, 0, 1, 2])
            exprs.append("wp/form-scan %s \"%s\" %d" % (q, key, pos)); want.append(ref(form_scan, s, key, pos))
        f = rng.randint(0, 5)
        exprs.append("wp/find-byte %s %d 38" % (q, f)); want.append(("INT", find_byte(s, f, "&")))

    with tempfile.TemporaryDirectory() as td:
        got, rc, tail = run_glon(args.glon, exprs, td, "r")
        if len(got) != len(exprs):
            print("FAIL generated: %d results for %d checks (rc %d): %r" % (len(got), len(exprs), rc, tail))
            fails += 1
        else:
            bad = [(exprs[k], want[k], got[k]) for k in range(len(exprs)) if want[k] != got[k]]
            if bad:
                fails += 1
                for b in bad[:10]:
                    print("FAIL", b)
            else:
                print("ok - %d generated and edge-case checks match the reference" % len(exprs))

        # Far beyond the old limit (about 70 bytes of recursion).
        long_cases = [
            ("6,000-byte plain value decodes",
             rep("x", "u", 6000) + "s/length wp/url-decode-loop x 0 \"\"", ("INT", 6000)),
            ("3,000 '+' decode to spaces",
             rep("x", "+", 3000) + rep("y", " ", 3000) + "str-eq wp/url-decode-loop x 0 \"\" y", ("INT", 1)),
            ("1,000 escapes decode",
             rep("x", "%41%62+", 1000) + rep("y", "Ab ", 1000) + "str-eq wp/url-decode-loop x 0 \"\" y", ("INT", 1)),
            ("form-check over a 6 KB body",
             rep("x", "u", 6000) + "wp/form-check-loop s/+ x \"&p=%41\" 0", ("INT", 1)),
            ("malformed escape at the end of 6 KB raises",
             rep("x", "u", 6000) + "wp/form-check-loop s/+ x \"%4\" 0", ("SIN",)),
            ("decode of a malformed escape at the end of 6 KB raises",
             rep("x", "u", 6000) + "wp/url-decode-loop s/+ x \"%4\" 0 \"\"", ("SIN",)),
            ("form-scan finds a key after a 6 KB field",
             rep("x", "u", 6000) + "wp/form-scan s/+ x \"&key=found%21\" \"key\" 0", ("STR", b"found!")),
            ("form-scan finds a key after 2,000 fields",
             rep("x", "a=1&", 2000) + "wp/form-scan s/+ x \"key=found\" \"key\" 0", ("STR", b"found")),
            ("form-scan: missing key in 2,000 fields",
             rep("x", "a=1&", 2000) + "wp/form-scan x \"key\" 0", ("NONE",)),
            ("find-byte: absent in 6 KB",
             rep("x", "x", 6000) + "wp/find-byte x 0 38", ("INT", -1)),
        ]
        # One process per case, so that a halt is reported against its case.
        for n, (label, expr, w) in enumerate(long_cases):
            got, rc, tail = run_glon(args.glon, [expr], td, "l%02d" % n)
            if got == [w]:
                print("ok - " + label)
            else:
                print("FAIL %s: want %r got %r (rc %d) %r" % (label, w, [g[:2] for g in got], rc, tail[-160:]))
                fails += 1

    if fails:
        print("WEB_FORMS FAIL (%d)" % fails)
        return 1
    print("WEB_FORMS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
