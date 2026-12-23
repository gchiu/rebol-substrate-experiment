# Glon Languages operations (GL-LANG-OPS-JAN27)

Classroom operational readiness for January 2027 (30 students, three classes).
Start with **docs/READINESS-REPORT.md**.

| Path | Purpose |
|---|---|
| docs/READINESS-REPORT.md | PASS/FAIL/BLOCKED per requirement, decisions needed |
| docs/TEACHER-RUNBOOK.md | one-page teacher runbook |
| docs/ENROLMENT-PROCEDURE.md | classes, rosters, slips, transfers, resets |
| docs/STORAGE-MIGRATION-PLAN.md | leave /var/tmp: tmpfiles exclusion, migration, rollback |
| docs/BACKUP-AND-RESTORE.md | backups, encryption, Windows pull, restore |
| docs/LOGIN-PROTECTION.md | shared-address lockout fix and tests |
| docs/LOADTEST-REPORT.md | 30-student load test, capacity curve, VPS recommendation |
| docs/CAPACITY-INVESTIGATION.md | why only ~3 more functions fit; measured headroom |
| docs/RESOURCE-INVENTORY.md | services, baseline, retirement proposals |
| docs/N1-NETWORK-ISSUE.md | unresolved request loss: evidence needed |
| docs/DEEPSEEK-ACCEPTANCE.md | independent acceptance instructions |
| replica/ | isolated replica of the live classroom (setup, start/stop) |
| lib/glc.py | student and teacher API client |
| login/ | login-01 candidate generator and candidate app |
| backup/ | backup, restore, pull-only SSH command, Windows scripts |
| storage/ | migration and rollback |
| monitor/ | health check |
| roster/ | roster tool |
| loadtest/ | classroom load harness |
| capacity/ | load-time capacity probe |
| preview/ | vocabulary-01 redirect fix (applied 2026-12-23) |
| systemd/ | backup and health timers (not installed) |
| tests/ | login policy, XFF probe, restore and storage rehearsals, quarantine regression |
| evidence/ | load-test results and thresholds |
