#!/usr/bin/env python3
"""Per-client failed-login limit, its classroom side effect, and X-Forwarded-For spoofing.

usage: login_rate.py WORK PREFIX

Creates eight disposable accounts PREFIX+ipa..iph, then from this one client address:
  1. 36 wrong passwords spread over the 8 real accounts (4-5 each, under the
     5-failure per-username lockout): when does 429 start?
  2. a correct password for one of them straight afterwards (the classroom-NAT case);
  3. 35 unknown usernames;
  4. three attempts with forged X-Forwarded-For headers.
SRS8 result: the 31st failure got 429; the correct login was then refused (429);
unknown usernames were refused (429); forged headers did not get past the limit.

RUN THIS LAST: it locks this client address out of every login for up to 5 minutes.
"""
import collections, os, random, sys, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl

work, prefix = sys.argv[1], sys.argv[2]
acc = gl.new_accounts(work, ["ipa", "ipb", "ipc", "ipd", "ipe", "ipf", "ipg", "iph"], prefix)
users = list(acc)


def login(u, p, extra=None):
    return gl.req("POST", "/api/login", urllib.parse.urlencode({"username": u, "password": p}), {**gl.FORM, **(extra or {})})[0]


codes = [login(users[i % 8], "wrong-password-%d" % i) for i in range(36)]
first = codes.index(429) + 1 if 429 in codes else None
print("36 wrong passwords over 8 real accounts:", dict(collections.Counter(codes)), "first 429 at attempt", first)
ok = login(users[0], acc[users[0]])
print("correct password straight afterwards:", ok)
unk = [login("nosuch%05d" % random.randrange(99999), "whatever123") for _ in range(35)]
print("35 unknown usernames:", dict(collections.Counter(unk)))
spoof = [login(users[1], "bad-pass-x%d" % i, {"X-Forwarded-For": "10.9.%d.%d" % (i, i)}) for i in range(3)]
print("forged X-Forwarded-For:", spoof)
print("RESULT limit", "engaged" if first else "NOT engaged",
      "| correct login after limit:", ok, "| spoofing", "bypasses" if any(c in (200, 401) for c in spoof) else "does not bypass")
