#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 classroom login protection: build the candidate application.

Applies a minimal, reviewable change to the live application source
(teacher-ui-01 app9457.glon, SHA-256 9253d0c3...) and writes the candidate.
Every replacement must match exactly once, or nothing is written.

  make_login_candidate.py LIVE_APP OUT_APP

Policy (all limits are per 300-second window unless stated):
  * Per account: unchanged, 5 failed logins lock that account for 5 minutes;
    a teacher reset clears it. Keys are now case-folded (ASCII, like the
    username column's NOCASE), so "Alice" and "alice" share one counter;
    previously each spelling had its own 5 attempts.
  * Per client address: block when failures >= 30 + 4 x (distinct accounts that
    signed in successfully from that address in the last 30 minutes), with the
    credit capped at 40 accounts (190 failures). A classroom where 30 students
    sign in earns 150 failures of allowance; an attacker with no valid login
    still stops at 30; one stolen account earns only 4 more.
  * Each successful login records one credit row ('ok:<address>|<student id>',
    30 minutes). Rows expired for more than a day are purged on each failure.

Function-site budget: this adds exactly 2 func literals (the success and
failure callbacks of the credit write); everything else is SQL text in
existing statements. Outer-block elements: unchanged (no new top-level
definitions).
"""
import hashlib, sys

LIVE_SHA = "9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4"
NOW = "strftime('%s','now')"

EDITS = [
    # 1. Address check: success-credited threshold, case-folded key.
    ('"SELECT failures FROM login_rate WHERE key=? AND expires_at > strftime(\'%s\',\'now\') AND failures >= 30"',
     '"SELECT failures FROM login_rate WHERE key=lower(?1) AND expires_at > strftime(\'%s\',\'now\') AND failures >= 30 + 4 * MIN(40, (SELECT COUNT(*) FROM login_rate o WHERE o.key > \'ok\' || substr(lower(?1),3) || \'|\' AND o.key < \'ok\' || substr(lower(?1),3) || \'}\' AND o.expires_at > strftime(\'%s\',\'now\')))"'),
    # 2. Address failure counter: case-folded key.
    ('"INSERT INTO login_rate(key,failures,expires_at) VALUES (?,1,strftime(\'%s\',\'now\')+300) ON CONFLICT(key) DO UPDATE SET failures=CASE WHEN login_rate.expires_at <= strftime(\'%s\',\'now\') THEN 1 ELSE login_rate.failures+1 END,expires_at=CASE',
     '"INSERT INTO login_rate(key,failures,expires_at) VALUES (lower(?),1,strftime(\'%s\',\'now\')+300) ON CONFLICT(key) DO UPDATE SET failures=CASE WHEN login_rate.expires_at <= strftime(\'%s\',\'now\') THEN 1 ELSE login_rate.failures+1 END,expires_at=CASE'),
    # 3. Account check: case-folded key (threshold 5 unchanged).
    ('sqlite/prepare app/db "SELECT failures FROM login_rate WHERE key=? AND expires_at > strftime(\'%s\',\'now\') AND failures >= 5"\n        func [st] [\n            sqlite/bind-text st 1 key\n                func [b] [\n                    sqlite/step st\n                        func [row] [\n                            sqlite/finalize st\n                                func [f] [\n                                    either row [\n                                        app/error-json request 429 "too many login attempts; try again later"',
     'sqlite/prepare app/db "SELECT failures FROM login_rate WHERE key=lower(?) AND expires_at > strftime(\'%s\',\'now\') AND failures >= 5"\n        func [st] [\n            sqlite/bind-text st 1 key\n                func [b] [\n                    sqlite/step st\n                        func [row] [\n                            sqlite/finalize st\n                                func [f] [\n                                    either row [\n                                        app/error-json request 429 "too many login attempts; try again later"'),
    # 4. Account failure: purge rows expired over a day ago, then reset this key if expired.
    ('"DELETE FROM login_rate WHERE key=? AND expires_at <= strftime(\'%s\',\'now\')"',
     '"DELETE FROM login_rate WHERE expires_at <= strftime(\'%s\',\'now\') - 86400 OR (key=lower(?) AND expires_at <= strftime(\'%s\',\'now\'))"'),
    # 5. Account failure counter: case-folded key.
    ('"INSERT INTO login_rate(key,failures,expires_at) VALUES (?,1,strftime(\'%s\',\'now\')+300) ON CONFLICT(key) DO UPDATE SET failures=login_rate.failures+1,expires_at=strftime(\'%s\',\'now\')+300"',
     '"INSERT INTO login_rate(key,failures,expires_at) VALUES (lower(?),1,strftime(\'%s\',\'now\')+300) ON CONFLICT(key) DO UPDATE SET failures=login_rate.failures+1,expires_at=strftime(\'%s\',\'now\')+300"'),
    # 6. Teacher reset / password change clears both case-folded keys.
    ('"DELETE FROM login_rate WHERE key=? OR key=?"',
     '"DELETE FROM login_rate WHERE key=lower(?) OR key=lower(?)"'),
    # 7. Password-change limiter (authenticated): case-folded key.
    ('sqlite/prepare app/db "SELECT failures FROM login_rate WHERE key=? AND expires_at > strftime(\'%s\',\'now\') AND failures >= 5"\n            func [st] [\n                sqlite/bind-text st 1 key\n                    func [b] [\n                        sqlite/step st\n                            func [row] [\n                                sqlite/finalize st\n                                    func [f] [\n                                        either row [\n                                            app/error-json request 429 "too many password attempts; try again later"',
     'sqlite/prepare app/db "SELECT failures FROM login_rate WHERE key=lower(?) AND expires_at > strftime(\'%s\',\'now\') AND failures >= 5"\n            func [st] [\n                sqlite/bind-text st 1 key\n                    func [b] [\n                        sqlite/step st\n                            func [row] [\n                                sqlite/finalize st\n                                    func [f] [\n                                        either row [\n                                            app/error-json request 429 "too many password attempts; try again later"'),
    ('"INSERT INTO login_rate(key,failures,expires_at) VALUES (?,1,strftime(\'%s\',\'now\')+300) ON CONFLICT(key) DO UPDATE SET failures=CASE WHEN login_rate.expires_at <= strftime(\'%s\',\'now\') THEN 1 ELSE login_rate.failures+1 END, expires_at=strftime(\'%s\',\'now\')+300"',
     '"INSERT INTO login_rate(key,failures,expires_at) VALUES (lower(?),1,strftime(\'%s\',\'now\')+300) ON CONFLICT(key) DO UPDATE SET failures=CASE WHEN login_rate.expires_at <= strftime(\'%s\',\'now\') THEN 1 ELSE login_rate.failures+1 END, expires_at=strftime(\'%s\',\'now\')+300"'),
    # 8. Successful login: record the address credit after the response is sent.
    ('                                                                            http/respond-with request 200 "application/json; charset=utf-8"\n                                                                                reduce [ "Set-Cookie" cookie "Cache-Control" "no-store" ] body\n',
     '                                                                            http/respond-with request 200 "application/json; charset=utf-8"\n                                                                                reduce [ "Set-Cookie" cookie "Cache-Control" "no-store" ] body\n'
     '                                                                            either app/client-ip request [\n'
     '                                                                                app/db-write "INSERT INTO login_rate(key,failures,expires_at) VALUES (lower(?),1,strftime(\'%s\',\'now\')+1800) ON CONFLICT(key) DO UPDATE SET failures=login_rate.failures+1,expires_at=strftime(\'%s\',\'now\')+1800"\n'
     '                                                                                    reduce [ \'text s/+ s/+ s/+ "ok:" app/client-ip request "|" s/from-int sid ]\n'
     '                                                                                    func [] [ none ] func [e] [ none ]\n'
     '                                                                            ] [ none ]\n'),
]


def main():
    live, out = sys.argv[1:3]
    src = open(live, encoding="utf-8").read()
    if hashlib.sha256(src.encode()).hexdigest() != LIVE_SHA:
        sys.exit("live app hash differs from the reviewed baseline; refusing")
    for i, (old, new) in enumerate(EDITS, 1):
        n = src.count(old)
        if n != 1:
            sys.exit(f"edit {i}: expected 1 match, found {n}; nothing written")
        src = src.replace(old, new)
    open(out, "w", encoding="utf-8").write(src)
    print(f"candidate written: {out} sha256 {hashlib.sha256(src.encode()).hexdigest()}")
    print("new func literals:", src.count("func [") - open(live, encoding="utf-8").read().count("func ["))


if __name__ == "__main__":
    main()
