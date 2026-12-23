# VPS resource inventory and retirement proposals (2026-12-23)

VPS glon-development: 4 vCPU, 2 GB RAM, 4 GB swap, 40 GB disk (79% used,
8.1 GB free), `/tmp` 987 MB tmpfs. Nothing was stopped or deleted.

## Baseline before load testing
- Load average ~0.0–0.5; memory PSI some/full avg10 0.00; IO PSI ~1.9.
- MemAvailable 770–900 MB. **Swap allocated 1.9 GB, but active swapping is
  near zero** (vmstat si/so 0 at rest; 1–6 pages/s measured by the health
  check). Allocated swap is mostly idle pages of long-running processes,
  above all DeepSeek's opencode sessions (~1.2 GB swapped, not ours).
- Cumulative since boot (24 days): pswpin 31.7 M, pswpout 31.3 M pages:
  heavy swapping happened in the past (earlier browser/build work), not now.

## Keep (live or in use)
| Service | Process(es) | RSS / swap | Notes |
|---|---|---|---|
| Root Caddy (443) | 1181096 (root) | 52 / 2 MB | all public sites |
| Classroom app | glon-accounts-staging.service, 5584 | 18 / 18 MB | learn.tungjung.nz |
| Classroom Caddy | glon-accounts-caddy.service, 1866443 | 35 / 2 MB | |
| Authoring worker | python 892879 (:9447) + glon 892877 (:9445) + Caddy 935507 (:9446) | small | `/author/` on the classroom; **runs in a login session, not a unit** |
| Vocabulary/Seyip/Taishanese preview Caddy | 3214692 (:9481) | 40 / 1 MB | Quin's recording route |
| Pronunciation review API | 3209616 (:9482) | 27 / 21 MB | Cantonese teacher recordings |
| Seyip recorder | glon-seyip-recorder.service, 1078403 (:9485) | 19 / 8 MB | Quin |
| Mandarin preview | Caddy 3454667 (:9483/9484) | 23 / 2 MB | evaluation |
| Shared preview root `/student/` | transient Caddy 1214254 (:9466) | 16 / 3 MB | |
| Legacy canto.tungjung.nz | glon-languages.service: Caddy 957897 (:8443), glon.real 957855 (:8446) | 23 / 21 MB | NRestarts=5; still public |

## Proposed retirement (each needs approval; dependencies checked)
| Candidate | Processes / ports | RSS / swap | CPU since start | Dependency check |
|---|---|---|---|---|
| Orphaned rehearsal runtimes | glon-o2 3726618 (:50513), 3726958 (:51569) | 2 / 29 MB | 2 × 1,148 s | their directories are deleted; no proxy points to them |
| Account-management smoke | glon-o2 3305751 (:9494) | 1 / 27 MB | 1,445 s | no Caddy routes to 9494 |
| class-enrolment-01 preview | glon-o2 3759999 (:9498), Caddy 3537367 (:9499) | 19 / 9 MB | 1,301 s | superseded by teacher-ui-01 and production; access log idle since 17 Dec |
| teacher-ui-01 preview | glon-o2 4178587 (:9501), Caddy 4178628 (:9503) | 14 / 17 MB | 909 s | accepted and deployed; no route from root |
| teacher-ui-01 fallback preview | glon-o2 4178651 (:9511), Caddy 4178692 (:9513) | 13 / 5 MB | 908 s | as above |
| Unreferenced glon | 957752 (:8482) | 0 / 4 MB | 2,763 s | not referenced by any Caddyfile we can read; confirm with root Caddyfile first |
| **Total** | 10 processes | **~50 MB RSS, ~90 MB swap** | each idle runtime ~0.2% of a CPU | |

Gain: modest memory (mostly swap, i.e. not pressure), about 1–2% of one CPU,
fewer listening ports and less confusion. Not required for capacity.

Not ours (do not touch): opencode (DeepSeek), deepseek-gate, firebird,
`/tmp/fbproxy.py` (tja-membership).

## Disk
- `/var/tmp/glon-card-accounts-stage/backups` 2.1 GB of deployment backups
  (recovery files; keep; to be hard-linked on migration).
- Our test work under `~/scratch/ops27.zCpP` (replicas, rehearsal sets):
  listed for retirement after acceptance (see READINESS-REPORT.md).
