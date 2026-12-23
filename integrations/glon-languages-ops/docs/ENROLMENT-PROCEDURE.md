# Class and roster preparation (30 students, three classes)

Tool: `roster/glon_roster.py` (teacher API; no direct database access).
The teacher web page (`/classroom/`) does the same things one student at a time.

## 1. Prepare the roster (Graham)
CSV with a header row, UTF-8 (Excel "CSV UTF-8"):
```
class,edition,given_name,family_name,username,mandarin
Year 9 Cantonese A,english,Mei,Chan,,
Year 9 Cantonese A,english,Tom,Lee,,y
Mandarin speakers,mandarin,Li,Wang,,
```
- `edition`: `english` (Cantonese Foundations) or `mandarin` (粤语 for Mandarin speakers).
- `username` optional: generated as given name + family initial (`meic`), with
  a number added if taken. Existing usernames are never changed.
- `mandarin=y`: also gives access to the Mandarin edition (switchable in the student page).
Keep the roster file private: it contains student names.

## 2. Check, then apply (on the VPS, as graham)
```
export GLC_CONNECT=learn.tungjung.nz:443 GLC_VERIFY=1
export GLC_TEACHER_PASS_FILE=<file holding the teacher password, mode 600>
python3 glon_roster.py check roster.csv          # changes nothing; lists classes, usernames, problems
python3 glon_roster.py apply roster.csv --out ~/glon-roster-private
```
`apply` creates missing classes, then for each new student: account,
temporary password (e.g. `Kauri-4821-Lotus`) with **compulsory change at first
sign-in**, class enrolment, optional Mandarin access. Rerunning is safe:
existing accounts are reported and skipped.

Outputs in `~/glon-roster-private/` (directory 0700):
- `login-slips-<time>.html`: owner-only; open, print (8 slips per A4 page),
  hand out, then delete or keep it locked away.
- `roster-result-<time>.csv`: usernames and results, **no passwords**.

## 3. First lesson
Students sign in with the slip, choose their own password, and start. A whole
class signing in together from the school network is supported once the
login-01 change is deployed (tested: 30 students and 45 typing mistakes from
one address, all signed in).

## 4. Changes during the term
- Transfer: `glon_roster.py transfer USERNAME "Class name"` (progress kept).
- Forgotten password: `glon_roster.py reset USERNAME --out ~/glon-roster-private`
  prints one slip with a new temporary password (compulsory change again; the
  5-minute lock is cleared).
- Leaving: disable on the teacher page (progress kept, account cannot sign in).
- Overview: `glon_roster.py list`.

## Rules
- Real student accounts are created only from Graham's roster. Tests use
  synthetic accounts on isolated replicas only.
- Passwords are never written to logs, Git or OpenViking; only the slip file holds them.
