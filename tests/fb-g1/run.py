#!/usr/bin/env python3
"""GLON-FIREBIRD-CRYPTO-01 acceptance.

Fixed SRP256 KAT against the independent Python reference, RFC 8439 ChaCha20,
ChaCha64 vectors, no-fallback/stale-handle checks and secret-wipe reporting.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import reference as ref  # noqa: E402

GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./glon")
TMP = "/var/tmp" if os.path.isdir("/var/tmp") else tempfile.gettempdir()
BIN = os.path.join(ROOT, "glon-lib", "bin.glon")


def run(script, extra=None, timeout=60):
    fd, path = tempfile.mkstemp(prefix="glon-fb-", suffix=".glon", dir=TMP)
    with os.fdopen(fd, "w") as f:
        f.write(script)
    args = [GLON] + (extra or []) + [BIN, path]
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def value(out, key):
    m = re.search(r"^" + re.escape(key) + r"=(.*)$", out, re.M)
    return m.group(1) if m else None


CHECKS = 0


def check(name, ok, detail=""):
    global CHECKS
    CHECKS += 1
    print(("PASS " if ok else "FAIL ") + name + ((" " + detail) if detail else ""))
    return ok


def main():
    if not os.access(GLON, os.X_OK):
        print("missing binary:", GLON)
        return 2
    if not os.path.exists(BIN):
        print("missing library:", BIN)
        return 2
    v = ref.vectors()
    fails = 0

    kat = f"""
fb/srp-begin "SYSDBA" "masterkey"
  func [r] [
    s/print s/+ "A=" block-at r 1
    fb/srp-proof block-at r 0 "{ref.SALT}" "{v['B_hex']}"
      func [p] [
        s/print s/+ "M1=" block-at p 0
        fb/chacha-open block-at p 1 "ChaCha" "{ref.SESSION_IV}"
          func [c] [
            fb/chacha-crypt c "enc" "{ref.SESSION_PT}"
              func [out] [
                s/print s/+ "CT=" bin/hex out
                fb/chacha-crypt c "dec" bin/unhex "{ref.SESSION_CT}"
                  func [dec] [ s/print s/+ "PT=" dec ]
                  func [e] [ s/print "ERR decrypt" ]
                fb/close c func [z] [none] func [e] [s/print "ERR cclose"]
              ]
              func [e] [ s/print "ERR encrypt" ]
          ]
          func [e] [ s/print "ERR open" ]
        fb/close block-at p 1 func [z] [none] func [e] [s/print "ERR sclose"]
      ]
      func [e] [ s/print "ERR proof" ]
    fb/close block-at r 0 func [z] [none] func [e] [s/print "ERR rclose"]
  ]
  func [e] [ s/print "ERR begin" ]
"""
    rc, out, err = run(kat, ["--fb-test-a", v["a_hex"], "--fb-report"])
    fails += 0 if check("SRP A", (value(out, "A") or "").lower() == v["A_hex"].lower()) else 1
    fails += 0 if check("SRP M1", (value(out, "M1") or "").lower() == v["M1_hex"]) else 1
    fails += 0 if check("session ChaCha ciphertext", value(out, "CT") == ref.SESSION_CT) else 1
    fails += 0 if check("session ChaCha round trip", value(out, "PT") == ref.SESSION_PT) else 1
    fails += 0 if check("SRP/ChaCha exit", rc == 0 and "ERR" not in out and "halt" not in err,
                        f"rc={rc} err={err!r}") else 1
    fails += 0 if check("handles wiped", "wipes=" in err and "closed_handles=0" in err,
                        err.strip()) else 1

    v2 = ref.vectors("USER171")
    edge = f"""
fb/srp-begin "USER171" "masterkey"
  func [r] [
    fb/srp-proof block-at r 0 "{ref.SALT}" "{v2['B_hex']}"
      func [p] [ s/print s/+ "M1=" block-at p 0 ]
      func [e] [ s/print "ERR" ]
    fb/close block-at r 0 func [z] [none] func [e] [s/print "ERR"]
  ]
  func [e] [ s/print "ERR" ]
"""
    rc, out, err = run(edge, ["--fb-test-a", v2["a_hex"]])
    fails += 0 if check("M1 with leading-zero H(user)",
                        (value(out, "M1") or "").lower() == v2["M1_hex"] and rc == 0,
                        f"rc={rc}") else 1

    rfc = f"""
fb/chacha-open "0000000000000000" "ChaCha" "{ref.RFC_IV}"
  func [c] [
    fb/chacha-crypt c "enc" "{ref.RFC_PT}"
      func [out] [ s/print s/+ "CT=" bin/hex out ]
      func [e] [ s/print "ERR" ]
  ]
  func [e] [ s/print "ERR" ]
"""
    rc, out, err = run(rfc, ["--fb-test-k", ref.RFC_KEY, "--fb-test-counter", "1"])
    fails += 0 if check("RFC 8439 ChaCha20", value(out, "CT") == ref.RFC_CT_1 and rc == 0,
                        f"rc={rc}") else 1

    split = f"""
fb/chacha-open "0000000000000000" "ChaCha" "{ref.RFC_IV}"
  func [c] [
    fb/chacha-crypt c "enc" s/span "{ref.RFC_PT}" 0 33
      func [a] [
        fb/chacha-crypt c "enc" s/span "{ref.RFC_PT}" 33 s/length "{ref.RFC_PT}"
          func [b] [ s/print s/+ "CT=" s/+ bin/hex a bin/hex b ]
          func [e] [ s/print "ERR" ]
      ]
      func [e] [ s/print "ERR" ]
  ]
  func [e] [ s/print "ERR" ]
"""
    rc, out, err = run(split, ["--fb-test-k", ref.RFC_KEY,
                               "--fb-test-counter", "1"])
    fails += 0 if check("RFC 8439 split 33+81", value(out, "CT") == ref.RFC_CT_1 and rc == 0,
                        f"rc={rc}") else 1

    split64 = f"""
fb/chacha-open "0000000000000000" "ChaCha64" "{ref.C64_IV}"
  func [c] [
    fb/chacha-crypt c "enc" s/span "{ref.RFC_PT}" 0 13
      func [a] [
        fb/chacha-crypt c "enc" s/span "{ref.RFC_PT}" 13 s/length "{ref.RFC_PT}"
          func [b] [ s/print s/+ "CT=" s/+ bin/hex a bin/hex b ]
          func [e] [ s/print "ERR" ]
      ]
      func [e] [ s/print "ERR" ]
  ]
  func [e] [ s/print "ERR" ]
"""
    rc, out, err = run(split64, ["--fb-test-k", ref.RFC_KEY,
                                 "--fb-test-counter", "0"])
    fails += 0 if check("ChaCha64 split 13+101", value(out, "CT") == ref.C64_CT_0 and rc == 0,
                        f"rc={rc}") else 1

    v3 = ref.vectors("sys.dba")
    dotted = f"""
fb/srp-begin "sys.dba" "masterkey"
  func [r] [
    fb/srp-proof block-at r 0 "{ref.SALT}" "{v3['B_hex']}"
      func [p] [ s/print s/+ "M1=" block-at p 0 ]
      func [e] [ s/print "ERR" ]
    fb/close block-at r 0 func [z] [none] func [e] [s/print "ERR"]
  ]
  func [e] [ s/print "ERR" ]
"""
    rc, out, err = run(dotted, ["--fb-test-a", v3["a_hex"]])
    fails += 0 if check("M1 with non-simple login case",
                        (value(out, "M1") or "").lower() == v3["M1_hex"] and rc == 0,
                        f"rc={rc}") else 1

    for ctr, expected, label in ((0, ref.C64_CT_0, "0"), (1, ref.C64_CT_1, "1")):
        c64 = f"""
fb/chacha-open "0000000000000000" "ChaCha64" "{ref.C64_IV}"
  func [c] [
    fb/chacha-crypt c "enc" "{ref.RFC_PT}"
      func [out] [ s/print s/+ "CT=" bin/hex out ]
      func [e] [ s/print "ERR" ]
  ]
  func [e] [ s/print "ERR" ]
"""
        rc, out, err = run(c64, ["--fb-test-k", ref.RFC_KEY,
                                 "--fb-test-counter", str(ctr)])
        fails += 0 if check("ChaCha64 counter " + label,
                            value(out, "CT") == expected and rc == 0) else 1

    rej = """
fb/chacha-open "0000000000000000" "Arc4" "0000000000000000"
  func [c] [ s/print "ARC4-ACCEPTED" ]
  func [e] [ s/print either = sin-id e 'unsupported [ "ARC4-REJECTED" ] [ "WRONG-STATUS" ] ]
fb/srp-begin "SYSDBA" "masterkey"
  func [r] [
    h: block-at r 0
    fb/close h func [z] [ s/print "CLOSED" ] func [e] [ s/print "ERR close" ]
    fb/close h func [z] [ s/print "STALE-ACCEPTED" ] func [e] [ s/print either = sin-id e 'stale-handle [ "STALE-REJECTED" ] [ "WRONG-STALE" ] ]
    fb/srp-begin "SYSDBA" "masterkey"
      func [r2] [
        h2: block-at r2 0
        fb/close h func [z] [ s/print "OLD-ACCEPTED" ] func [e] [ s/print either = sin-id e 'stale-handle [ "OLD-REJECTED" ] [ "WRONG-OLD" ] ]
        fb/srp-proof h2 "00" "01" func [p] [ s/print "LOWB-ACCEPTED" ] func [e] [ s/print either = sin-id e 'auth [ "LOWB-REJECTED" ] [ "WRONG-LOWB" ] ]
        fb/close h2 func [z] [none] func [e] [s/print "ERR h2close"]
      ]
      func [e] [ s/print "ERR begin2" ]
  ]
  func [e] [ s/print "ERR begin" ]
"""
    rc, out, err = run(rej, ["--fb-test-a", "02"])
    for token in ("ARC4-REJECTED", "CLOSED", "STALE-REJECTED",
                  "OLD-REJECTED", "LOWB-REJECTED"):
        fails += 0 if check(token, token in out, f"rc={rc}") else 1
    fails += 0 if check("rejection exit", rc == 0 and "ERR" not in out and "halt" not in err,
                        f"rc={rc} err={err!r}") else 1

    v4 = ref.vectors("1user")
    lead = f"""
fb/srp-begin "1user" "masterkey"
  func [r] [
    fb/srp-proof block-at r 0 "{ref.SALT}" "{v4['B_hex']}"
      func [p] [ s/print s/+ "M1=" block-at p 0 ]
      func [e] [ s/print "ERR" ]
    fb/close block-at r 0 func [z] [none] func [e] [s/print "ERR"]
  ]
  func [e] [ s/print "ERR" ]
"""
    rc, out, err = run(lead, ["--fb-test-a", v4["a_hex"]])
    fails += 0 if check("M1 with leading-digit login",
                        (value(out, "M1") or "").lower() == v4["M1_hex"] and rc == 0,
                        f"rc={rc}") else 1

    badargs = """
s/print either sin? judge [ fb/close "abc" func [r] [none] func [e] [none] ] [ "BADHANDLE-REJECTED" ] [ "BADHANDLE-ACCEPTED" ]
s/print either sin? judge [ fb/srp-begin mk-string [ 65 0 66 ] "x" func [r] [none] func [e] [none] ] [ "NULUSER-REJECTED" ] [ "NULUSER-ACCEPTED" ]
"""
    rc, out, err = run(badargs)
    fails += 0 if check("short handle -> SIN", "BADHANDLE-REJECTED" in out and rc == 0,
                        f"rc={rc} err={err!r}") else 1
    fails += 0 if check("NUL user -> SIN", "NULUSER-REJECTED" in out and rc == 0,
                        f"rc={rc} err={err!r}") else 1

    big = """
s/print either sin? judge [ fb/srp-begin mk-string [ 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 65 ] "x" func [r] [none] func [e] [none] ] [ "BIG-REJECTED" ] [ "BIG-ACCEPTED" ]
s/print either sin? judge [ fb/chacha-crypt "0000000000000000" "enc" bin/zeros 65537 func [r] [none] func [e] [none] ] [ "BIGBYTES-REJECTED" ] [ "BIGBYTES-ACCEPTED" ]
"""
    rc, out, err = run(big)
    fails += 0 if check("oversized user -> SIN", "BIG-REJECTED" in out and rc == 0,
                        f"rc={rc} err={err!r}") else 1
    fails += 0 if check("oversized payload -> SIN", "BIGBYTES-REJECTED" in out and rc == 0,
                        f"rc={rc} err={err!r}") else 1

    print(f"\n{CHECKS - fails}/{CHECKS} checks passed")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
