# TEACHER-PROGRESS-02 candidate tests

Implementation tests for the pilot-10 dashboard and account-badge changes. They are not the
independent acceptance suite (`tests/independent/glon-languages-acceptance/`).

Requirements: Python 3, Playwright with Chromium (`browser_test.py` only).

Environment (nothing site-specific is stored here):

| Variable | Meaning |
|---|---|
| `TP_BASE` | candidate base URL, `https://HOST:PORT` |
| `TP_TEACHER_USER` / `TP_TEACHER_PASS` | teacher Basic credentials (user defaults to `teacher`) |
| `TP_SITE_USER` / `TP_SITE_PASS` | shared student-site Basic credentials (browser test) |
| `TP_STUDENTS` | JSON file of synthetic student passwords written by `seed.py` (mode 0600; never commit) |

Run against a **disposable candidate only** — `seed.py` creates accounts:

```
python3 seed.py                  # once: 5 active + 232 disabled synthetic accounts
python3 apitest.py               # about 30 s
python3 browser_test.py OUTDIR   # about 5 min; screenshots in OUTDIR/shots
```

Expected counts are read from the server, so extra test accounts do not break the checks.
Exit status is 0 only when every check passes.
