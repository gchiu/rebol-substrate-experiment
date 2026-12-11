# Pilot service workers (test fixtures, unmodified)

Copied byte for byte on 2026-12-11 from the Glon Languages staging server, to
test migration from the workers students' browsers actually have installed:

| Directory | Build | Source on the staging server | sw.js sha256 (first 12) |
|---|---|---|---|
| `pilot-04/` | 20261210-srs9-pilot-04 | `backups/pilot06-pre-deploy-20261211T012724Z/web/` (the tree replaced by pilot-06) | 0f4a21171d29 |
| `pilot-06/` | 20261211-srs9-pilot-06 | `candidate-pilot-06/web/` = live `web/` at the time | af7d81d10c44 |

Both are the same code apart from the version string.  They serve every
same-origin GET that is not HTML cache-first into `glon-static-<version>`,
including `/api/*`, with cache keys that drop `profileId` and `classroom`, and
ignore `Cache-Control: no-store`: one account's API answers can be served to
the next account on the same browser (pilot-06 finding B1).  The tests use them
as negative controls and as the starting point of every upgrade test.
