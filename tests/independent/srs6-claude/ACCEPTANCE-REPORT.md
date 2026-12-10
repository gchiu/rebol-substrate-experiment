---
title: GL-SRS6-INDEPENDENT-ACCEPTANCE-01 — accounts staging, runtime a4133ff6 + app a3d44c9 (build 20261208-srs6)
date: 2026-12-10 (VPS UTC 2026-12-09 21:45 – 23:14)
tester: Claude (independent; no application, runtime or content changed)
endpoint: https://160.30.240.168:9456 (Caddy) -> 127.0.0.1:9455 (glon)
decision: FAIL. Runtime PASS; application functional correctness FAIL; production readiness FAIL
---

## Decision
- **Runtime (a4133ff6): PASS.** There was no crash, halt or unplanned restart across about 9,000 requests, 2,487 of them malformed. Peak RSS was 44 MB. All the previously failing long-form logins are answered normally.
- **Application functional correctness: FAIL.** There are three app defects. Two lose student data silently while the UI says "Synced." The third lets about 32 bad requests disable every login until a manual restart.
- **Production readiness: FAIL.** The blockers below must be fixed, and the large-login-body limit applied.

## Identity (verified independently)
- **Process:** PID 1266369 runs `/home/graham/scratch/glon-runtime-a4133ff6/glon`, sha256 0f1c42d5…; the command line matches the deployment report.
- **Source:** DeepSeek's tree is identical to a clean `git archive a4133ff6` (diff shows build products only).
- **My rebuild:** I rebuilt on the VPS with the same flags, using the local SQLite headers. The .text, .rodata and .data sections are byte-identical; the whole file differs only in debug and path sections.
- **modules/web.glon:** sha256 d9437ad3…, the fixed version.
- **App:** app9455.glon sha256 e512d4aa…. All four srs6 patches (app, app.js, cloud.js, learner.js from a3d44c9) reverse-apply cleanly to the deployed files. The served build is 20261208-srs6.

## What passed
- **Genuine review saves (phase A).** 4 real browser students (3 desktop, 1 iPhone 13 emulation) completed 26 lessons and graded 571 reviews: 132 Again, 79 Hard, 360 remembered. That produced **1,616 PUT /api/lesson, all 200**, with 0 page errors. Further browser runs (cross-device, failed-save and race tests) added about 120 more.
- **Concurrency.** Over 45 minutes, the 4 browsers ran alongside 2 scripted students (5,162 requests: p50 0.40 s, p95 1.1–1.2 s) and a hostile client (2,487 requests). All but one of the scripted students' requests were 200 (that one is under "Unexplained" below).
- **Malformed and oversized requests,** 2,487 in all. Each got its expected code: malformed form encoding 400, binary body 400, long password or username 401, 400 fields 401, %-encoded username 401, invalid UTF-8 400, overlong UTF-8 400, malformed JSON 400, wrong types and unknown keys 400, foreign item keys 400, 8,193-byte and 60 KB saves 413, bad course or lesson 400, long lesson id 400 or 414, %-encoded lesson 414, negative fields 400, no CSRF 403, forged teacher header 401. None was a 5xx and none interrupted other students.
- **Fresh-browser restore (4 accounts, and again after a restart).** Server and restored local copies match exactly: event counts and ids, no duplicate or null ids, Again counts (35/34/34/29), item states and lesson completion. Every restored item has a history array, and grading after a reload works with 0 page errors. The srs5 blockers 1 and 2 are fixed.
- **Repeated Again events are preserved** (Again counts equal on server and after restore; same-day repeats kept).
- **Failed-save retry.** I aborted 14 saves, then answered 20 with 503, across 10 grades (5 Again). The panel showed "Cloud save pending — 4 changes will retry." After closing and reopening, the 4 rows uploaded (all 200), the server held all 10 events with 5 Again, and there were no duplicate ids.
- **Accounts and isolation: 39/39.** Creation validation: short, long, space, non-ASCII and ../ usernames, bad salt or hash, control characters in the display name and a duplicate (any case) are all refused; salt and hash travel in the POST body. Isolation: a student can't see or overwrite another's rows; CSRF is required and tied to the session; logout revokes the session; 5 wrong passwords give 429 and the lockout holds for the correct password; usernames are case-insensitive. A forged X-Glon-Teacher gets 401 on 6 path variants. The teacher dashboard lists the students' progress.
- **Controlled restart.** The DB snapshot (27 students, 501 rows, rows sha 3fcc4d6f…) was identical before and after. A fresh browser then restored s6b3 exactly (162 events, 5 lessons).
- **Record sizes (test accounts).** Item rows reached 279 bytes, history chunks 1,334 and lesson rows 165, all well under the 8,192 cap.

## Release blockers
1. **Lost updates in cloud.js `flush()` (application; silent data loss).**
   - Cause: flush loads the profile, then for each key awaits `uploadLesson` and calls `pending.delete(key)`. A change made to the same row during the upload is queued into the key already pending, then deleted. `previous` already holds the new signature, so the change is never uploaded. The UI shows "Synced." with nothing pending.
   - Measured, phase A: 14 of 571 review events (3–4 per student, about 2.5%) and **8 of 26 lesson completions** never reached the server, with every PUT 200.
   - Deterministic repro (race.py, 1.5 s added latency): completing 1 lesson and grading 12 cards left the server showing the lesson not completed (slide 20 of 21) and missing 2 of the 12 events, with the UI showing "Synced."
   - Lesson completion is probably re-uploaded at the next app load on the same device (localMoreAdvanced; code reading, not tested). Lost history events are not recovered.
   - Fix: give each key a change generation, delete it only if nothing changed during the upload (otherwise re-queue), and build `previous` from what was actually uploaded.
2. **Cross-device overwrite (application; silent data loss and disruption).**
   - One account was graded on desktop and phone at once. 6 of the desktop's 54 events were overwritten on the server, though that browser reported "Synced.".
   - Each 409 makes the client call `location.reload()`, and on start `pullMerge(true)` re-uploads its pending rows over the server's without merging. The phone was reloaded 12 times in about 3 minutes and managed only 5 grades.
   - Fix: on 409, fetch the row, merge history by event id and item state, then retry without reloading the page.
3. **SQLite statements leaked on error paths; all logins fail (application).**
   - The runtime allows 32 statements (GLON_SQLITE_MAX_STMTS). Several error closures answer without `sqlite/finalize`, including:
     - app/login-rate-check and app/login-lookup on bind or step errors;
     - app/session-lookup;
     - teacher-create2 and teacher-create-hash on duplicate username (409) and bind errors;
     - sync, logout and teacher-progress bind or step errors.
   - Reproduced twice:
     - 30 duplicate-username creations (plus 2 earlier) → every login answers 500 "login rate check failed";
     - **35 login attempts with an 8,300-byte username**, which needs only the shared site password → the same outage.
   - The server keeps running, so systemd does not restart it. I restarted it manually twice (23:11:18 and 23:13:08 UTC) to recover.
   - Fix: finalize on every error path (as app/finalize-respond does), and check username length (≤64) before any SQL. Runtime hardening could also be considered: releasing a request's unfinalized statements when its response is sent, or a stderr warning when statement slots are exhausted.
4. **Large login bodies block every student (application and configuration).** Measured on this -O0 build, one request at a time, with a probe student polling every 0.2 s:

   | Login body | Request time | Other students |
   |---|---|---|
   | 1 KB of %XX | 1.0 s | 0.55 s worst |
   | 4 KB of %XX | 3.1 s | 3.1 s |
   | 8 KB of %XX | 6.1 s | 5.5 s |
   | 16 KB of %XX | 11.7 s | about 10 s, then **503** |
   | 32 KB of %XX | 24 s | 503s |
   | 63 KB of %XX | 46 s | 4 of 6 probes **503** |
   | 16 KB plain | 1.7 s | 1.2 s |
   | 63 KB plain | 6.8 s | 6.2 s |
   | 70 KB (over --http-max-body) | 413 in 1.1 s | unaffected |

   - Cost: about 0.73 ms per escape and about 0.1 ms per plain byte. 4 parallel requests serialize (one 401, three 503), and others still wait.
   - **Recommended production limits:**
     - the app rejects /api/login, /api/teacher/hash and /api/teacher/students bodies over **1,024 bytes** before form checking or decoding (a real login is under 600 bytes even fully %-encoded); worst case about 0.75 s;
     - `--http-max-body 12288` (saves are capped at 8,192 bytes);
     - a matching Caddy `request_body { max_size 12KB }` at the edge;
     - build production at -O2. R4 measured -O2 at about 40% faster; I did not measure it here.

     With all of these, the worst single request blocks the evaluator for about 1 s, against 46 s today.

## Unexplained (not blocking by itself; investigate)
- At 22:34:19 and 22:34:27 UTC, two requests from two different clients got no response until the client's 60 s timeout. A third client was served normally during that time, and the server logged nothing. Caddy access logging is off on staging, so they can't be traced. Enable it for production.

## Monitoring
- Monitored 21:52:59–23:13:22 UTC every 5 s. PID 1266369 ran until the first manual restart; NRestarts stayed 0; VmHWM peaked at 44,260 kB. server.log gained only start-up lines.

## Left on staging
- **Disposable accounts:** s6b1–s6b4, s6x1–s6x4, s6vic1–s6vic2, s6iso1–s6iso2, s6val-ok_1. Other student data is untouched.
- **VPS scratch:** ~/scratch/claude-a41-verify.* (rebuild), claude-strip.*, claude-a41-verify.tar, claude-srs6-mon.{sh,log,pid}, claude-dbsnap.py.
- **Local evidence:** /tmp/claude-1000/s/981918638127/scratchpad/srs6.wII1/ (t/ scripts: walk, verify, failsave, race, victim, hostile, sweep, isolation, leak; logs/ JSON results).

## Next
- DeepSeek fixes blockers 1–3 and the app half of 4 in the application.
- The operator applies the max-body and Caddy limits and the -O2 build in the production configuration.
- Then repeat this acceptance test (scripts reusable).
