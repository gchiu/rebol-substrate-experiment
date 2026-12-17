# GL-LANGUAGES-PILOT12 — F7 deploy smoke pipeline correction

Date: 2026-12-17
Branch: `class-enrolment-01`
Base accepted tutorial tree: `f847cff` (applies Claude-verified 6eacb846 139-file tutorial packages; production `validate_tutorial.py` passes, candidate `SHA256SUMS` verified).
No production deployment, staging DB mutation, runtime/S1 change, tutorial regeneration, or F5 cosmetic change.

## F7 failure

`deploy-class-enrolment-01.sh` runs under `set -euo pipefail`. Its service-managed
smoke block used `curl ... | grep -q PATTERN` (including the 241 KB Mandarin
audio manifest). `grep -q` exits on first match, curl receives SIGPIPE (exit 23),
and pipefail made the pipeline fail. Every production-mode deploy stopped with
the incomplete marker and service stopped (fail closed, but unable to complete).

Reproduced on the existing synthetic service-managed stack (`p12re.tC49` +
`p12tools/pilot12/p12stack.sh` with non-empty `DEPLOY_UNIT` and real smoke
tests): `evidence/f7-repro.txt` shows SMOKE fail + safe recovery restore.

## Correction

- Deploy smoke checks now use `smoke_check expected_status needle url [GET|POST|TEACHER]`:
  curl captures the complete response plus `-w '\n%{http_code}'`, checks the
  exact expected HTTP status (200, 401 for unauthenticated password endpoint,
  teacher header mode), then matches the body with shell `case` (no pipeline,
  no early-exit grep). HTTP error/status detection is preserved and stronger
  (wrong status fails even if body matched).
- All affected `curl|grep`/`printf|grep` pipelines removed from
  `deploy-class-enrolment-01.sh` and `rollback-class-enrolment-01.sh`; rollback
  smoke output parsing also captures full response + HTTP 200/401 status.
- Added targeted regression `tests/class-enrolment-01/f7_check.py` (11 checks):
  no affected pipelines, helper preserves HTTP/body/error detection with
  controlled fake curl, candidate SHA256SUMS and production tutorial validator
  still pass accepted hashes. `evidence/f7-targeted-checks.txt`.

## Verification (targeted only; service-managed production-mode path)

- Original failure reproduced: `evidence/f7-repro.txt` (SMOKE fail, safe recovery).
- Corrected production-mode deploy with non-empty `DEPLOY_UNIT` and real smoke
  tests (genuine tutorial packages, no rehearsal fixture env):
  PASS — `evidence/f7-smoke.txt` (deploy completes, app pilot-12, web
  `20261216-srs9-pilot-12`, no markers, service running).
- Forward recovery service-managed scenarios F-K3/K4/K7 (kill at app swap,
  web old move, after smoke; marker refusal, reboot exposure check, recovery,
  deploy forward, student/password/progress unchanged, F2 rollback timestamp
  preserved): 63/63 PASS — `evidence/f7-forward-recovery.txt`.
- Targeted F7 checks 11/11 PASS; accepted application/tutorial hashes
  preserved (`candidate/SHA256SUMS`, validator pass).

F5 remains deferred cosmetic (no app.js changes).
