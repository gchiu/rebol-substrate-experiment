# Independent SRS6 acceptance evidence — provenance

Task: GL-SRS7-SYNC-INTEGRITY-01, section 1.

## What is preserved here

- `ACCEPTANCE-REPORT.md` — Claude's full independent SRS6 acceptance report,
  exported byte-for-byte from
  `viking://resources/glon-languages/gl-srs6-independent-acceptance-01.md`
  (10,108 bytes) on 2026-12-09.

## Original test scripts

The report records the scripts at:

```text
/tmp/claude-1000/s/981918638127/scratchpad/srs6.wII1/
  t/walk, verify, failsave, race, victim, hostile, sweep, isolation, leak
  logs/ and JSON results
```

That path **does not exist on this host**. Recovery attempts made before any
application change:

- `/tmp/claude-1000/` exists but is empty (tmpfs, created 2026-11-28); there is
  no `s/` directory, so the tester ran with a different, private `/tmp`.
- A filesystem search for `srs6.wII1`, `race.py`, `hostile.py`, `failsave.py`,
  `victim.py`, `sweep.py`, `isolation.py` and `leak.py` found nothing.
- The VPS scratch directory `/home/graham/scratch` contains the acceptance
  monitor, database snapshot helper, runtime rebuild and stripped binary
  (`claude-srs6-mon.*`, `claude-dbsnap.py`, `claude-a41-verify.*`,
  `claude-strip.*`) but **not** the `t/` scripts. The 39 MB
  `claude-a41-verify.tar` is runtime source only.
- OpenViking contains the report but no `race.py`, `hostile.py`, `srs6*` script
  or attachment (glob and directory listing checked).

No copy of the original scripts could be recovered. They are therefore **not**
reproduced here under their original names, because a reconstruction is not the
original evidence. Equivalent SRS7 regression tests live separately in
`tests/srs7/` and are labelled as new tests.

No credential, cookie, session token or student body is stored in this
directory. The report itself contains no secrets; it names disposable test
accounts only.

## Reproduction of the SRS6 failures

The new tests in `tests/srs7/` deliberately reproduce the three application
blockers and the large-login-body defect described in the report, with 1.5 s
artificial latency for the cloud race. They are independent of the lost
Python scripts.
