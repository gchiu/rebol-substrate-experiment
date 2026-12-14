# pilot-10 helpers

- `run_status_all.py SCRIPT [ARGS]` — runs an unchanged pilot06–pilot09 probe against pilot-10 or later.
  From pilot-10, `GET /api/teacher/students` lists active students only unless `?status=` is given. The shim
  adds `status=all` to such GET requests and changes nothing else. Example:
  `python3 pilot10/run_status_all.py pilot09/privacy_probe.py OUTDIR` (GLA_* environment as for the suite).
- `tutorial_js_port.py` — line-for-line Python port of `tests/tutorial.js` (glon-languages-policy) for
  machines without Node. Environment: `TUTORIAL_BASE`, `TUTORIAL_USER`, `TUTORIAL_PASS`.

Results for pilot-10 are in `docs/design/GL-LANGUAGES-TEACHER-PROGRESS-02.md`.
