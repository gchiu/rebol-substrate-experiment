# pilot06 — post-deployment acceptance of the classroom

Independent checks for GL-LANGUAGES-PILOT06-FINAL-ACCEPTANCE. Report:
`../reports/GL-LANGUAGES-PILOT06-FINAL-ACCEPTANCE.md`.

- `live_acceptance.py WORK` — creates ONE disposable student through the teacher
  API, runs lesson, review, sync, fresh-browser restore, dashboard and account
  management checks, probes the manage route on that account only, then leaves
  it quarantined with its sessions revoked. Genuine accounts are only read and
  must be unchanged. About 15 minutes.
- `sw_session_cache.py WORK` — reproducer for P06-B1 (service worker caching
  `/api/session` and `/api/sync`); re-enables and re-quarantines the same
  disposable account.

Environment as in `../README.md`: `GLA_HOST`, `GLA_TEACHER_USER`/`GLA_TEACHER_PASS`
(from a private file, never committed), `GLA_SITE_USER`/`GLA_SITE_PASS` (any value
when the student site has no shared login), `GLA_VERIFY_TLS=1`. The disposable
password is kept only in `WORK/disposable.json` (mode 0600).
