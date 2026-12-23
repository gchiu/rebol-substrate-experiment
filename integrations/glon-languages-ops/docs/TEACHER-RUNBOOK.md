# Glon Languages — teacher operational runbook (one page)

Classroom site: **https://learn.tungjung.nz/student/** · Teacher pages: **https://learn.tungjung.nz/classroom/** (teacher login)

## Before the lesson (5 minutes)
1. Open the teacher page. If it loads and shows your classes, the service is up.
2. New students: print their **login slips** (from the roster tool; see ENROLMENT-PROCEDURE.md). Each slip has the username and a temporary password.
3. Have a spare slip sheet and a pen for password resets.

## Students signing in
- Students go to the site, enter the username and temporary password, then **must choose a new password** (at least the length the page asks for). That is normal.
- A whole class can sign in together from the school network. One student's mistakes do **not** lock out the others (after the January login fix is deployed).
- **"Too many attempts" for one student:** that account is paused for 5 minutes after 5 wrong passwords. Wait, or reset the password (below).
- Sessions last **one hour** from sign-in. A student who signed in at the start of a long lesson may be asked to sign in again; their work is kept on the device and saved after signing in.

## Password reset (forgotten password)
1. Teacher page → the student → **Reset password** → write the new temporary password on a slip (or run `glon_roster.py reset USERNAME`).
2. The student signs in with it and chooses a new password. The 5-minute pause is cleared by the reset.

## Moving a student to another class
Teacher page → the student → change class (or `glon_roster.py transfer USERNAME "Class name"`). Progress is kept; the student sees the new class's course edition at next sign-in.

## Messages students may see
| Message | Meaning | What to do |
|---|---|---|
| "Cloud save pending — N changes will retry" | Network or server briefly unavailable | Nothing; it retries by itself. Keep the page open until it says "Synced." |
| "Sign in again" / signed out after an hour | Session ended | Sign in; nothing is lost |
| "N rejected save(s) quarantined" after switching between English and Mandarin | Known display defect (no data lost) | Ignore; report if it appears without switching editions |
| "No class assigned" | Account not enrolled | Enrol the student in a class on the teacher page |

## If the site is down
1. Try again after one minute (most interruptions are a few seconds: deployments take under 3 s).
2. Students keep working: progress is stored on the device and uploaded later.
3. Tell Graham: the time, what the page shows, and whether other sites work. Automatic monitoring also alerts Graham.

## Data safety
- Backups are taken automatically twice a day and copied off the server to Graham's computer; restores have been rehearsed.
- Never share the teacher password or put it in email or documents. Slips contain passwords: hand them out, do not leave them lying around.
