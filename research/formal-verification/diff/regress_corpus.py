#!/usr/bin/env python3
"""GL-FV2-R permanent regression corpus: curated S1 images aimed at the model's
fault paths and at every transformation the comparison adapters make
(Runner.lean rendering, wrap.c status inference). See REGRESSION.md.

Usage: regress_corpus.py IMG_OUT EXPECT_OUT
  IMG_OUT     P/E image blocks (input for the model runner and rand_driver)
  EXPECT_OUT  one line per image: id, expected model status, then checks
              ("cell=A:V" final model cell, "out=HEX" stdout, "err=HEX" stderr),
              and "class=defined|divergent|ub" (whether C is compared directly)

Every image starts from s1_reset's registers (SP 16384, RP 24576, HP 32768).
Opcodes: LIT 0, DUP 1, DROP 2, @ 3, ! 4, 0BRANCH 5, HOST 6, HALT 7.
HOST ids: ADD 0 SUB 1 MUL 2 DIV 3 MOD 4 NEG 5 EQ 6 NE 7 LT 8 GT 9 LE 10 GE 11
          ALLOC 12 PUTCHAR 13 PRINT 14 DUMP 15."""
import sys

MIN, MAX = -(1 << 63), (1 << 63) - 1
REGS = {1: 16384, 2: 24576, 3: 32768}
cases = []

def case(cid, start, code, status, cls, checks=(), extra=None, regs=True):
    """code: list of cell values placed from `start`; extra: {addr: value}."""
    mem = dict(REGS) if regs else {}
    for i, v in enumerate(code):
        mem[start + i] = v
    for a, v in (extra or {}).items():
        mem[a] = v
    cases.append((cid, start, mem, status, cls, list(checks)))

def hexs(s):
    return s.encode().hex()

# --- F1: unknown opcode. C: `op = M[IP++]`, print "at IP-1", return. -------------
case(101, 256, [99], "badop", "defined",
     ["cell=0:257", "err=" + hexs("s1: bad opcode 99 at 256\n")])
case(102, 256, [0, 5, -1], "badop", "defined",
     ["cell=0:259", "cell=16383:5", "err=" + hexs("s1: bad opcode -1 at 258\n")])
case(103, 256, [8], "badop", "defined", ["cell=0:257"])                      # just above HALT
case(104, 256, [MAX], "badop", "defined", ["cell=0:257"])
case(105, 256, [MIN], "badop", "defined", ["cell=0:257"])
case(106, 256, [0, 65, 6, 13, 1000], "badop", "defined",                      # output first
     ["cell=0:261", "out=41", "err=" + hexs("s1: bad opcode 1000 at 260\n")])
case(107, 65000, [42], "badop", "defined", ["cell=0:65001"])
case(108, 256, [0, 0, 5, 300], "badop", "defined", ["cell=0:301"], extra={300: 42})  # via branch
case(109, 65535, [99], "badop", "defined", ["cell=0:65536"])                  # last cell
case(110, 1, [], "badop", "defined",                                          # IP=1: op = SP value
     ["cell=0:2", "err=" + hexs("s1: bad opcode 16384 at 1\n")])
case(111, 2, [], "badop", "defined", ["cell=0:3"])                            # IP=2: op = RP value

# --- Runner rendering of PUTCHAR / PRINT / DUMP (event abstraction, F6) -------------
case(201, 256, [0, -1, 6, 13, 7], "halt", "defined", ["out=ff"])
case(202, 256, [0, 256 + 65, 6, 13, 7], "halt", "defined", ["out=41"])
case(203, 256, [0, MAX, 6, 13, 7], "halt", "defined", ["out=ff"])
case(204, 256, [0, MIN, 6, 13, 7], "halt", "defined", ["out=00"])
case(205, 256, [0, MIN, 6, 14, 0, MAX, 6, 14, 0, 0, 6, 14, 0, -1, 6, 14, 7], "halt", "defined",
     ["out=" + hexs(f"{MIN}\n{MAX}\n0\n-1\n")])
case(206, 256, [0, MIN, 6, 15, 7], "halt", "defined",
     ["err=" + hexs(f"[dump] IP=260 SP=16383 RP=24576 HP=32768 top={MIN}\n")])

# --- wrap.c status inference: HALT at the last cell; HALT reached by a branch -------
case(301, 65535, [7], "halt", "defined", ["cell=0:65536"])
case(302, 256, [0, 0, 5, 400], "halt", "defined", ["cell=0:401"], extra={400: 7})

# --- badHost: a documented divergence (model stops, C prints and continues) --------
case(401, 256, [6, 16, 7], "fault:badhost", "divergent")
case(402, 256, [6, -1, 7], "fault:badhost", "divergent")

# --- UB in C, faults in the model (run on the sanitizer build, not compared) -------
case(501, 0, [], "fault:unsequenced", "ub", regs=True)                       # IP = 0
case(502, 256, [0, MAX, 0, 1, 6, 0, 7], "fault:overflow", "ub")              # ADD overflow
case(503, 256, [0, MIN, 6, 5, 7], "fault:overflow", "ub")                    # NEG of MIN
case(504, 256, [0, MIN, 0, -1, 6, 3, 7], "fault:overflow", "ub")             # DIV MIN/-1
case(505, 256, [0, MIN, 0, -1, 6, 4, 7], "fault:overflow", "ub")             # MOD MIN%-1
case(506, 256, [0, 1, 0, 0, 6, 3, 7], "fault:divzero", "ub")                 # DIV by 0
case(507, 256, [0, 70000, 3, 7], "fault:oob", "ub")                          # @ out of range
case(508, 256, [0, MAX, 6, 12, 7], "fault:overflow", "ub", extra={3: MAX})   # ALLOC overflow

# --- Layout boundaries the random generator does not produce (review Q13) -----------
# self-modifying code: `!` writes HALT over the next instruction (99 = a bad opcode)
case(601, 256, [0, 7, 0, 261, 4, 99], "halt", "defined", ["cell=261:7", "cell=0:262"])
# stack overlapping code: the push lands on the next instruction (SP = 259)
case(602, 256, [0, 7, 99], "halt", "defined", ["cell=258:7", "cell=1:258"], extra={1: 259})
# the stack pointer inside the register block: pushes write HP (3), then RP (2)
case(603, 256, [0, 5, 7], "halt", "defined", ["cell=3:5", "cell=1:3"], extra={1: 4})
case(604, 256, [0, 5, 7], "halt", "defined", ["cell=2:5", "cell=1:2"], extra={1: 3})
# @ and ! on RP and HP (allowed by fetch_spec/store_spec: 2 <= a, F7)
case(605, 256, [0, 2, 3, 7], "halt", "defined", ["cell=16383:24576"])
case(606, 256, [0, 40000, 0, 3, 4, 7], "halt", "defined", ["cell=3:40000", "cell=1:16384"])
# --- Arithmetic at the representable boundary: defined, so compared with C ----------
case(611, 256, [0, MAX - 1, 0, 1, 6, 0, 7], "halt", "defined", [f"cell=16383:{MAX}"])
case(612, 256, [0, MIN + 1, 0, 1, 6, 1, 7], "halt", "defined", [f"cell=16383:{MIN}"])
case(613, 256, [0, 3037000499, 0, 3037000499, 6, 2, 7], "halt", "defined",
     [f"cell=16383:{3037000499 * 3037000499}"])
case(614, 256, [0, MIN, 0, 1, 6, 3, 7], "halt", "defined", [f"cell=16383:{MIN}"])
case(615, 256, [0, MIN, 0, 2, 6, 3, 7], "halt", "defined", [f"cell=16383:{MIN // 2}"])
case(616, 256, [0, MIN, 0, 1, 6, 4, 7], "halt", "defined", ["cell=16383:0"])
case(617, 256, [0, -7, 0, 2, 6, 3, 0, -7, 0, 2, 6, 4, 7], "halt", "defined",    # C truncation
     ["cell=16383:-3", "cell=16382:-1"])
case(618, 256, [0, MAX, 6, 5, 7], "halt", "defined", [f"cell=16383:{-MAX}"])
case(619, 256, [0, MAX - 32768, 6, 12, 7], "halt", "defined", [f"cell=3:{MAX}"])
# --- The other unsequenced forms (UB; the model faults; UBSan cannot see them) -------
case(511, 256, [0, 5, 7], "fault:unsequenced", "ub", extra={1: 2})   # push target is SP itself
case(512, 256, [3, 7], "fault:unsequenced", "ub", extra={1: 1})      # @ pops with SP = 1
case(513, 256, [0, 5, 7], "fault:unsequenced", "ub", extra={1: 1})   # LIT with SP = 1: push target is IP (cell 0)

with open(sys.argv[1], "w") as img, open(sys.argv[2], "w") as exp:
    for cid, start, mem, status, cls, checks in cases:
        img.write(f"P {cid} {start}\n")
        for a in sorted(mem):
            if mem[a] != 0:
                img.write(f"{a} {mem[a]}\n")
        img.write("E\n")
        exp.write(" ".join([str(cid), status, "class=" + cls] + checks) + "\n")
