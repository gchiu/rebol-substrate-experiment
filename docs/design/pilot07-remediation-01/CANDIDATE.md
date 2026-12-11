# Classroom release candidate — 20261211-srs9-pilot-07

Status: candidate only; NOT deployed. Live classroom remains pilot-06 with
public teacher mutation endpoints contained.

## Identity

build:        20261211-srs9-pilot-07
base:         20261211-srs9-pilot-06
live tree:    /var/tmp/glon-card-accounts-stage/candidate-pilot-07/web
candidate URL: https://160.30.240.168:9467/student/ (outer canto:test auth)
candidate teacher credential: mode-0600 private file on the candidate host
  candidate-pilot-07/private-candidate-teacher.txt (not in this bundle)
version.js:   47631f4c...
sw.js:        b085d12e...
host.js:      7d6333fc... (unchanged)
style.css:    771c6fc2...
student/app.js: 95b593a3... (unchanged)
tutorial.html: 664a836a... (tut-20261211c)
classroom/progress.html: 5026d3b6...
app live:     3718679d... (app-pilot-07-live.glon, port 9455)
candidate DB: isolated copy, 5 active / 224 archived / 2 quarantined; not for deployment.

## Fixes

B1: sw.js returns before caching any /api/ request; cache name pilot-07 purges
old glon-static-* caches on activate; app/respond-json sets Cache-Control:
no-store on all JSON API responses. Verified fresh install, account switch,
old pilot-04/06 cache migration, API cache empty, offline static reload and
persistence/restore.

B2: teacher manage uses bound parameters for status/reset/revoke; reset
validates salt/hash length and hex in SQL; username validated by valid-name;
edit/create already parameterized. Injection and malformed inputs return 4xx
without modifying accounts.

B3: teacher POSTs require same-origin Origin (or matching scheme+host) and
reject missing, null, foreign and cross-site origins. Forged header protections
remain; Caddy containment remains on live pilot-06 until deployment.

## Deployment notes

Apply app-pilot-07-live.glon to /var/tmp/glon-card-accounts-stage/app9457.glon
(port 9455), copy changed web files and tutorial, update build to pilot-07,
remove the Caddy teacher-mutation containment blocks after app verification,
restart backend, run tests/tutorial.js and the 38-check/sign-in checks, record
rollback. Do not copy the candidate DB.

Claude should independently verify this candidate before promotion. Candidate
9458/9467 services may be removed after acceptance.
