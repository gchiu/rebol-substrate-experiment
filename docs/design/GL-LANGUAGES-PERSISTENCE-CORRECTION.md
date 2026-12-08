# GL-LANGUAGES-PERSISTENCE-CORRECTION — 2026-12-08

Staging build: **`20261208-srs5`**
Integrated staging: **https://160.30.240.168:9456/student/**
No production deployment. srs4 was not deployed.

## 1. Bounded SRS storage

The growing course-wide state is no longer stored in one SQLite value.

- Each canonical learning item has a small state row:
  `__srs_<hash>` containing only modality state (`interval`, `ease100`,
  `reps`, `due`, `lapses`).
- Review history is stored in deterministic bounded rows:
  `__srs_h_<hash>_<chunk>`, at most 40 history events per row.
- A 1000-rating synthetic history test produced rows of at most **4,704
  bytes**; state rows are about **277 bytes**. No row approaches the account
  store's 52,000-byte state limit.
- Row identity is stable from the canonical key; growing the course adds rows,
  not row size. Course-wide deduplication, separate modalities and history are
  preserved.

Legacy `__course__` rows are read for migration but ignored once per-item rows
exist, so old whole-course data cannot overwrite newer per-item state.

## 2. Cloud save reliability

- Pending save keys are persisted in `glon-cloud-pending-v1`.
- A failed upload remains queued; it is not cleared and is retried with bounded
  exponential backoff.
- `Synced` is shown only when the pending set is empty after server
  acknowledgements.
- Local changes remain in the profile across reloads/disconnections.
- Pending rows are not overwritten by a server pull; a 409 conflict still
  reloads rather than overwriting a newer server row.
- Uploads replace one bounded row state, so retries do not duplicate history.

## 3. Again retry persistence

- Again sets the modality's due date to today (while preserving SM-2 interval,
  ease and repetition state for long-term scheduling).
- The retry is recorded in `profile.reviewRetries` with an attempt counter.
- The item reappears after three intervening cards in the current session and
  remains due today after reload/session termination.
- Successful review clears the retry record; repeated misses increment the
  counter.

## 4. Sentence production

Expression review now loads the English meaning from the lesson metadata and
shows it before production:

```text
Say in Cantonese: “My surname is Chan.”
我姓陳。
ngo5 sing3 can4
```

The existing memory state is preserved while expressions gain the recall
modality.

## 5. Account creation and restoration

- Salt and hash are POST body fields; username/display_name remain in the
  query.
- The server validates username/display and 32/64-character hex salt/hash.
- Malformed creation requests return 400 without stopping the backend.
- `GET /api/teacher/students` is independent and authenticated.
- Teacher creation uses the bridge-safe hash → create sequence.
- Lesson `best` and `reviewEnrolled` are included in the stored lesson state
  and restored in a fresh browser.

## 6. Testing and cleanup

- 1000-event history storage test: bounded rows as above.
- Restore test: `best` and `reviewEnrolled` survived a fresh-browser login.
- Again test: card remained due and reappeared after reload.
- Malformed creation request returned 400; backend stayed up.
- Controlled backend restart returned student, login, teacher dashboard and
  teacher-list 200; forged header 401.
- Staging database backed up to:
  `/var/tmp/glon-card-accounts-stage/backups/accounts-20261208T060841Z.db`
- Disposable test accounts created during this work were removed. Remaining
  accounts are the original `carduser`, `testpilotx`, `minpilot` and `apilot`.

## 7. Staging reliability

Backend and Caddy are linger-enabled user systemd units with `Restart=on-failure`.
The previous Caddy 502/9455 failure and corrupted HTTPS diagnostic are recorded
separately in `GL-STAGING-RELIABILITY-20261208.md`; the runtime was not modified.

External verification after the restart:

```text
student page        200
build              20261208-srs5
teacher dashboard  200
teacher list       200
forged header      401
```
