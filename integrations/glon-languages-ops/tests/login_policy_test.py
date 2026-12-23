#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 classroom login protection tests.

Runs against a replica built with --edge-trust-xff, so each request can carry
the client address the real edge would see. Synthetic accounts only.

  login_policy_test.py REPLICA_DIR [--expect baseline|candidate]

Scenarios (addresses from the benchmarking range 198.18.0.0/15, fresh per run):
  S1 classroom burst   30 students on one address, 45 typos in total, then the
                       right password, all within a minute
  S2 one student       8 wrong passwords: that account locks at 6; classmates
                       still sign in; a teacher reset clears the lock and sets
                       a temporary password that must be changed
  S3 brute force       one account from an attacker address: locked after 5
  S4 spraying          one wrong password against 40 accounts from one
                       attacker address: the address is blocked; the classroom
                       address is not affected
  S5 distributed       one account from 20 addresses: locked after 5
  S6 case variants     ALICE/Alice/alice share one counter
  S7 stolen account    an attacker who can sign in to one account gains only a
                       small allowance (34), not a classroom's
Prints a PASS/FAIL line per check and a summary; exit 1 on any failure.
"""
import concurrent.futures as cf, json, os, random, secrets, sqlite3, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))

rep = os.path.abspath(sys.argv[1])
EXPECT = sys.argv[sys.argv.index("--expect") + 1] if "--expect" in sys.argv else "candidate"
env = dict(l.strip().split("=", 1) for l in open(os.path.join(rep, "replica.env")) if "=" in l)
assert env.get("EDGE_TRUST_XFF") == "1", "build the replica with --edge-trust-xff"
os.environ.setdefault("GLC_CONNECT", "127.0.0.1:" + env["P_EDGE"])
os.environ.setdefault("GLC_TEACHER_PASS_FILE", os.path.join(rep, "private", "teacher.pass"))
import glc  # noqa: E402

RUN = secrets.token_hex(2)
# Fresh addresses per run (benchmarking range 198.18.0.0/15), so no rate or
# credit row from an earlier run on the same replica can affect this one.
_o = int(RUN, 16) % 250
CLASS_A, CLASS_B = "198.18.%d.10" % _o, "198.18.%d.20" % _o
ATTACK = ["198.19.%d.%d" % (_o, i) for i in range(1, 40)]
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def dev(addr):
    return glc.Device(extra_headers={"X-Forwarded-For": addr})


teacher = glc.Teacher()
accounts = {}


def make(n, prefix):
    names = []
    for i in range(n):
        u = f"{prefix}{RUN}{i:02d}"
        pw = "Pw-" + secrets.token_urlsafe(10)
        st, d = teacher.create_student(u, pw)
        assert st == 201, (u, st, d)
        accounts[u] = pw
        names.append(u)
    return names


def login(addr, u, pw):
    st, d, dt = dev(addr).login(u, pw)
    return st


def db_rows(prefix):
    db = sqlite3.connect(f"file:{os.path.join(rep, 'io', 'accounts.db')}?mode=ro", uri=True)
    return db.execute("SELECT key, failures FROM login_rate WHERE key LIKE ?", (prefix + "%",)).fetchall()


cls = make(30, "c")
other = make(10, "o")
fresh = make(45, "f")   # untouched accounts for S5-S7

# S1 classroom burst: 45 typos spread over 30 students (max 3 each), then success.
random.seed(7)
typos = {u: 0 for u in cls}
for _ in range(45):
    u = random.choice([x for x in cls if typos[x] < 3])
    typos[u] += 1


def student_s1(u):
    t0 = time.time()
    codes = []
    for _ in range(typos[u]):
        codes.append(login(CLASS_A, u, "typo-" + secrets.token_hex(2)))
        time.sleep(random.uniform(0.5, 3))
    codes.append(login(CLASS_A, u, accounts[u]))
    return codes, time.time() - t0


time.sleep(1)
t0 = time.time()
with cf.ThreadPoolExecutor(30) as ex:
    out = dict(zip(cls, ex.map(student_s1, cls)))
ok_final = sum(1 for c, _ in out.values() if c[-1] == 200)
blocked = sum(1 for c, _ in out.values() if 429 in c)
check("S1 classroom: all 30 students signed in after 45 typos", ok_final == 30,
      f"{ok_final}/30 signed in, {blocked} saw 429, {time.time() - t0:.1f}s")

# S2 one student keeps failing.
u = cls[0]
codes = [login(CLASS_A, u, "wrong-" + secrets.token_hex(2)) for _ in range(8)]
check("S2 repeated wrong passwords lock that account after 5 (6th is 429)",
      codes[:5] == [401] * 5 and codes[5:] == [429] * 3, str(codes))
check("S2 the right password is refused while locked", login(CLASS_A, u, accounts[u]) == 429)
mates = [login(CLASS_A, v, accounts[v]) for v in cls[1:6]]
check("S2 classmates on the same address still sign in", mates == [200] * 5, str(mates))
temp = "Temp-" + secrets.token_urlsafe(8)
st, h, _ = teacher.hash_password(temp)
st, d, _ = teacher.t("POST", "/api/teacher/manage?username=" + u + "&action=reset",
                     "salt=" + h["salt"] + "&hash=" + h["hash"])
check("S2 teacher reset succeeds", st == 200, str(st))
d2 = dev(CLASS_A)
st, body, _ = d2.login(u, temp)
check("S2 student signs in with the temporary password at once", st == 200, str(st))
check("S2 temporary password must be changed", (body or {}).get("must_change_password") in (True, 1, "1"),
      str((body or {}).get("must_change_password")))
newpw = "New-" + secrets.token_urlsafe(10)
st, d, _ = d2.change_password(temp, newpw)
check("S2 compulsory change accepted", st == 200, str(st))
accounts[u] = newpw

# S3 brute force on one account.
v = other[0]
codes = [login(ATTACK[0], v, "guess-" + secrets.token_hex(2)) for _ in range(7)]
check("S3 brute force on one account locked after 5", codes[:5] == [401] * 5 and set(codes[5:]) == {429}, str(codes))

# S4 spraying across 40 accounts from one address; classroom address unaffected.
spray_targets = cls[10:30] + other[1:] + cls[6:10]
codes = [login(ATTACK[1], t, "Spring2027!") for t in spray_targets[:40]]
first429 = codes.index(429) + 1 if 429 in codes else None
check("S4 spraying address blocked by its 31st attempt", first429 is not None and first429 <= 31,
      f"first 429 at attempt {first429}; {codes.count(401)} x 401")
cl = [login(CLASS_B, w, accounts[w]) for w in cls[20:25]]
check("S4 a different classroom address is unaffected", cl == [200] * 5, str(cl))
cl = [login(CLASS_A, w, accounts[w]) for w in cls[25:28]]
check("S4 the first classroom address is unaffected", cl == [200] * 3, str(cl))

# S5 distributed attack on one account from 20 addresses.
w = fresh[0]
codes = [login(ATTACK[5 + i], w, "guess-" + secrets.token_hex(2)) for i in range(20)]
check("S5 distributed attack on one account locked after 5", codes[:5] == [401] * 5 and set(codes[5:]) == {429},
      f"{codes.count(401)} x 401, {codes.count(429)} x 429")

# S6 case variants share one counter.
w = fresh[1]
variants = [w.upper(), w.capitalize(), w, w.upper(), w.swapcase(), w.capitalize(), w]
codes = [login(ATTACK[30], x, "guess-" + secrets.token_hex(2)) for x in variants]
check("S6 case variants of one username share the 5-attempt limit", codes[5:] == [429, 429], str(codes))

# S7 an attacker with one valid login gains little allowance.
x = fresh[2]
for _ in range(3):
    login(ATTACK[31], x, accounts[x])
targets = fresh[3:43]
codes = [login(ATTACK[31], t, "Summer2027!") for t in targets]
first429 = codes.index(429) + 1 if 429 in codes else None
check("S7 one stolen login raises the allowance by 4 only (blocked by attempt 35)",
      first429 is not None and first429 <= 35, f"first 429 at attempt {first429}")

keys = db_rows("ok:")
print("credit rows:", len(keys), "address rows:", len(db_rows("ip:")))
passed = sum(ok for _, ok in results)
print(f"LOGIN_POLICY {'OK' if passed == len(results) else 'FAILED'} {passed}/{len(results)} (expect {EXPECT})")
json.dump({"run": RUN, "expect": EXPECT, "results": results}, open(os.path.join(rep, "logs", f"login-policy-{RUN}.json"), "w"))
sys.exit(0 if passed == len(results) else 1)
