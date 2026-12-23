# Thirty-student classroom load test and VPS capacity

Harness: `loadtest/classroom_load.py` (workload and thresholds in its header;
thresholds written to `thresholds.json` before any traffic). Replica `load1`:
production runtime glon-o2 196288e4, live web files, **copy of the live
database** (262 students, 17,862 lesson rows), login-01 candidate app with
trusted proxies, the same edge → accounts Caddy → app chain on loopback;
app unit limited to 300 MB and CPU weight 40.

## Main run: 30 students, 3 classes, 65 minutes (2026-12-23 08:53–09:59 UTC)
Thirty students signed in within 31 s (temporary passwords, compulsory change),
six with a second device, six switching to the Mandarin edition, teacher
dashboard polling, network interruptions at 12/24/36 min (5 students offline
57–80 s each), a planned app restart at 48 min, and the one-hour session limit
(36 re-logins after expiry).

| Check (threshold) | Result | |
|---|---|---|
| Lost acknowledged saves (0) | **0** of 22,307 | PASS |
| Duplicated history entries (0) | 0 | PASS |
| Database integrity | ok | PASS |
| Unplanned failures (≤0.1%) | 14 of 27,262 (0.05%): 13 × 503 + 1 sync 503 under saturation | PASS |
| Unplanned app restarts (0) | 0 | PASS |
| Recovery after planned restart (≤15 s) | 0.51 s | PASS |
| App memory peak (≤250 MB) | 59 MB | PASS |
| System MemAvailable (≥300 MB) | min 730 MB | PASS |
| Active swapping (≤50 pages/s mean) | 0.6 | PASS |
| Live classroom /api/session p95 during test (≤0.5 s) | 0.135 s (new TLS connection each check) | PASS |
| All signed in (≤90 s) | 31 s | PASS |
| p95 login (≤2.0 s) | 2.89 s | **FAIL** |
| p95 save (≤0.5 s) / p99 (≤1.5 s) | 3.78 s / 4.59 s | **FAIL** |
| p95 sync (≤1.0 s) | 4.26 s | **FAIL** |
| p95 session (≤0.3 s) | 4.18 s | **FAIL** |
| p95 teacher progress (≤1.5 s) | 3.93 s | **FAIL** |
| App CPU mean (≤50% of a core) | 100.8% | **FAIL** |
| **Verdict** | data safety PASS, responsiveness **FAIL** | |

Throughput: 7.0 requests/s (5.7 acknowledged saves/s); 1,508 version
conflicts (409) from the second devices were all resolved by re-sync.

## Capacity curve (same per-student behaviour, 10 minutes each)
| Students | Requests/s | App CPU | save p50 / p95 | session p95 | sync p95 | login p95 |
|---|---|---|---|---|---|---|
| 10 | 4.9 | 60% | 0.19 / 0.60 s | 0.72 s | 0.70 s | 0.44 s |
| 20 | 7.1 | 86% | 0.40 / 1.16 s | 1.15 s | 1.22 s | 0.90 s |
| 30 | 7.0 | 101% | 1.80 / 3.78 s | 4.18 s | 4.26 s | 2.89 s |
No acknowledged save was lost at any level.

## Why: per-request CPU in the app (idle replica, sequential requests)
| Request | CPU per request |
|---|---|
| /api/session without a cookie | ~12 ms wall (no database) |
| /api/session signed in | 81 ms |
| lesson save (4-item state) | 145–148 ms |
| SRS history save (~60 entries) | 294 ms |
| login (password check) | 155 ms |
| sync of one course (~165 rows) | **2,585 ms** |
The app is a single-threaded interpreter process: it can use **one** of the
four cores, so it saturates at about 7 signed-in requests/s. Memory and swap
are not the constraint (59 MB; no swapping). Latency rose over the hour
(save p50 1.2 → 3.4 s), consistent with the growing SRS history rows (a ~60-entry history save costs twice a lesson save); not separately proven.

## How realistic is the workload?
Each modelled student answers a card every 4–12 s and the client saves 2–3
rows per answer (as `cloud.js` does with its 600 ms debounce): ~0.28 saves/s
per student. The real classroom rate is **not known**: the classroom site has
no access log. A quieter class (one answer every ~20 s) would roughly halve
the load and sit near the 10–15 student point of the curve. Enabling an
access log on the learn site for one real lesson would settle this.

## VPS capacity recommendation
- **A bigger VPS (more cores or RAM) would not help** the current app: it uses
  one core and <100 MB. Faster single-core CPUs help only proportionally.
- With the current app, 30 simultaneously active students will work and keep
  all their progress, but at the modelled pace page loads (sign-in, sync) take
  3–5 s and saves lag several seconds ("Cloud save pending" messages).
  Up to ~10–15 active students stay responsive.
- Effective options (each a separate, approved change):
  1. Client: a longer save debounce (e.g. 3–5 s, coalescing rows) — cuts
     saves per student several-fold; small change to shared `cloud.js`.
  2. Server: sync builds its JSON reply slowly (2.6 s for 165 rows); fixing that
     path removes the worst page-load delay.
  3. Server: run 2–3 app processes behind the accounts Caddy (see
     CAPACITY-INVESTIGATION.md option c), using the idle cores.
  4. Session extension (sliding) avoids the re-login wave at 60 minutes.
- Classroom practice meanwhile: stagger sign-in by class (5 minutes apart),
  and expect slower sync when all 30 are active.
