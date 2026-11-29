# W5.7 Phase A — groups, membership, media and invitation schema

Date: 2026-11-29
Branch: `w5.7/phase-a` (from `integration/glon-worlds-w5.6.1-pwa` @ `fa8e55b6`)
Status: **Phase A implemented and tested; not merged, pushed or deployed.**
Runtime for development: the site-cap profile (`server-https` = 1024 sites) was
applied from `ci/glon-site-cap` (`0677da6c`) **uncommitted** in the dev worktree;
the W5.7 branch contains no core changes.

## Scope

Phase A is schema and migration only.  No group APIs, group UI, invitation
functionality, production change or W5.6-H1 code.  `server.glon` is unchanged.

## Schema (schema_version = w5.7a)

```sql
meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)

groups(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE COLLATE NOCASE,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  archived_at TEXT,
  created_by INTEGER REFERENCES users(id)
)

group_members(
  group_id INTEGER NOT NULL REFERENCES groups(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  role TEXT NOT NULL DEFAULT 'member',
  joined_at TEXT NOT NULL,
  added_by INTEGER,
  PRIMARY KEY(group_id,user_id)
)

media_groups(
  media_id TEXT PRIMARY KEY,
  group_id INTEGER NOT NULL REFERENCES groups(id),
  created_at TEXT NOT NULL,
  added_by INTEGER
)

auth_invites.group_id INTEGER REFERENCES groups(id)   -- nullable
```

Indexes: `group_members(user_id)`, `group_members(group_id)`,
`media_groups(group_id)`.

Seeding: one `general` group (`slug/name = general`, description "Default
group"), a `member` row for every existing user, and `media_groups` mappings to
`general` for every existing 32-hex media file plus image/preview image ids
referenced by `messages.ndjson`.  `messages.ndjson` and media files are never
rewritten (their hashes are recorded and checked).

Metadata: `schema_version`, `migrated_at`, `general_group_id`,
`invites_group_column`, `media_mapped`, `messages_sha256`, message/media counts,
and `admin_migration` (`pending` / `existing` / `explicit`) plus `admin_user`
when explicitly approved.

## Migration tool

`scripts/w5.7-migrate.py` (Python 3 + sqlite3 stdlib):

```sh
# inspect first
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds --check

# migrate (stop the Glon service first)
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds

# explicitly approve one existing active user as administrator
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds \
    --admin-user NAME --approve-admin

# restore the pre-migration database
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds \
    --rollback /var/lib/glon-worlds/users.db.w5.7a-backup-<timestamp>
# or --rollback (newest backup beside users.db)
```

Properties:

- **Idempotent:** a second run detects `schema_version=w5.7a`, validates the
  tables/column and makes no schema change (an explicit admin request may still
  be applied, with its own backup).
- **Transactional:** schema, seed, media mapping and admin role update run
  inside `BEGIN IMMEDIATE`/`COMMIT`, with `ROLLBACK` on error.  SQLite DDL is
  transactional.
- **Backed up:** a consistent SQLite backup is written before changes, with the
  database's mode/owner preserved.  The migration records the backup path.
- **Reversible:** `--rollback` validates the backup, writes a safety copy of
  the current database, restores the backup, removes stale `-wal`/`-shm`, and
  runs `quick_check`.
- **Explicit admin gate:** no role is changed unless both `--admin-user` and
  `--approve-admin` are supplied.  Without them the state is `pending` (no
  admins) or `existing` (pre-existing admin preserved).  Unknown/inactive users
  are rejected and the transaction rolls back.
- **Explicit invitation extension:** `auth_invites.group_id` is nullable;
  existing invitations remain NULL (legacy/general) until W5.8 assigns a group.
  No invitation UI/API is added.
- **Service stopped:** run against `/var/lib/glon-worlds` while the Glon service
  is stopped; the tool uses `BEGIN IMMEDIATE` and will fail rather than proceed
  on a locked database.  `--check` is read-only.

## Development capacity and SITE measurement

The dev worktree applied the `ci/glon-site-cap` patch uncommitted and built
`MEM_PROFILE=server-https` with `R0S1_SITE_PARENT_CAP=1024`.  The W5.7 branch
commit contains only application/test/migration files.

Measured with the 1024 build and a migrated database (`gdb p next_site` after
startup):

| Metric | Value |
|---|---|
| Sites used (app + all loaded vocabularies, incl. `strings-ext`) | **600** |
| Cap | **1,024** |
| Free | **424** |
| Phase A added Glon sites | **0** (migration is Python/SQL; `server.glon` unchanged) |

This matches the corrected production/site-cap measurement (600 used; 640 would
leave only 40 free).  Phase B must budget from 424 free.

## Tests and results

`tests/glon-worlds-w5.7/schema.py` (`make w5.7a-schema-test`) builds a legacy
`users.db` (users, passwords, sessions, invites, rate), messages with media
references and media files, then verifies:

- tables/column/indexes, one `general`, all users as members;
- media files and referenced ids mapped to `general`;
- existing invitations preserved with NULL `group_id`;
- users/passwords/sessions/invites/rate rows, messages and media bytes
  unchanged;
- no automatic admin promotion; explicit admin only with both flags; unknown/
  inactive users rejected and schema rolled back;
- repeat run idempotent and no extra backup;
- rollback restores the legacy schema and rows and leaves messages/media
  unchanged;
- the app starts against the migrated database (1024 build) and still returns
  200 for `/api/auth/session` and 401 for `/api/messages`.

Result: `W5.7A_SCHEMA PASS`.

Full regression on the 1024 dev build: `W5.6.1_STATIC_SHELL PASS`,
`W5.6.1_EXCERPT PASS`, `W5.6_REPLIES PASS`, `W5.6_PWA PASS`, `W5.3_UI PASS`,
`W5.5_MARKDOWN PASS`, `W5.4A_MEDIA PASS`, `W5.1_PILOT PASS`, `profile-check`
(8 profiles), frozen S1 OK.

## Next: Phase B

1. Ensure the migration is run before enabling group code; Phase B may add an
   app-side schema-version check/refusal if the tables are absent (no silent
   fallback).
2. Add group APIs/data paths (list/create/archive/members; message filtering by
   the existing `"group"` marker; reply/by-id checks; media membership with
   legacy `general` fallback), preserving `general` and all current data.
3. Add group UI and per-group archives; measure SITE usage after each step from
   the 424-site headroom.
4. Keep the core capacity change separate from the Worlds branch; no H1; no
   production change without approval.

## Boundaries

No group UI/APIs, no invitation functionality, no production change, no push,
merge or deployment.  Frozen S1 is untouched.  W5.6-H1 is excluded.
