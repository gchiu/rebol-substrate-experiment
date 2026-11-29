# W5.7 Phase A — schema, migration and administrator bootstrap

Date: 2026-11-29
Branch: `w5.7/phase-a` (from `integration/glon-worlds-w5.6.1-pwa` @ `fa8e55b6`)
Status: **Phase A implemented and tested; not merged, pushed or deployed**
Runtime for development: `ci/glon-site-cap` (`0677da6c`) 1,024-site profile
applied **uncommitted** in the dev worktree; the branch contains no core change.

## Scope

Phase A is schema, migration and the administrator bootstrap policy.  No group
APIs, group UI, W5.8 invitation functionality or W5.6-H1 code.  The schema commit
leaves `server.glon` unchanged; the bootstrap revision changes only first-user
registration/role logic.

## Schema (schema_version = w5.7a)

```sql
meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)
groups(id, slug UNIQUE NOCASE, name, description, created_at, archived_at,
       created_by REFERENCES users(id))
group_members(group_id REFERENCES groups(id),
              user_id REFERENCES users(id),
              role DEFAULT 'member', joined_at, added_by,
              PRIMARY KEY(group_id,user_id))
media_groups(media_id PRIMARY KEY, group_id REFERENCES groups(id),
             created_at, added_by)
auth_invites.group_id INTEGER REFERENCES groups(id)   -- nullable
```

Indexes: `group_members(user_id)`, `group_members(group_id)`,
`media_groups(group_id)`.

Seed: one `general` group (`slug/name = general`, "Default group"), a `member`
row for every existing user, and `media_groups` mappings to `general` for every
existing 32-hex media file and image/preview-image id referenced by
`messages.ndjson`.  Messages and media are never rewritten.

Metadata: `schema_version`, `migrated_at`, `general_group_id`,
`invites_group_column`, `media_mapped`, `messages_sha256`, message/media counts,
and `admin_migration` (`pending` / `existing` / `explicit` / `bootstrap`) plus
`admin_user` and bootstrap timestamps when applicable.

## Administrator policy (revised)

- **Fresh install:** the first successfully registered user becomes
  administrator automatically.  The role decision is inside the registration
  transaction (`BEGIN IMMEDIATE` + `CASE WHEN (SELECT COUNT(*) FROM users)=0
  THEN 'admin' ELSE 'user' END`), so concurrent first registrations cannot both
  become administrators.  After the first user exists no later registration is
  promoted.
- **Existing installation with no administrator:** the one-time migration
  `--bootstrap-admin --approve-admin` selects the earliest active registered
  user (`ORDER BY id ASC`), verifies no administrator exists and at least one
  active user, backs up the database, and promotes inside a transaction.  It is
  a no-op if an administrator already exists and is idempotent on rerun.
- **Explicit alternative:** `--admin-user NAME --approve-admin` promotes a named
  existing active user.  No role is changed without both flags.
- **Persistent:** the role is stored in `users.role`; the registration response
  and session user object expose it.
- **Preservation:** existing users, passwords, sessions, invitations, rate
  limits, messages and media are not rewritten.

## Migration tool

`scripts/w5.7-migrate.py` (Python 3 + sqlite3):

```sh
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds --check
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds \
    --bootstrap-admin --approve-admin          # existing install, no admin
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds \
    --admin-user NAME --approve-admin          # explicit named admin
python3 scripts/w5.7-migrate.py --io-root /var/lib/glon-worlds --rollback
```

- idempotent; `BEGIN IMMEDIATE` transaction around schema/seed/media/admin;
- consistent pre-change SQLite backup preserving mode/owner;
- rollback validates the backup, snapshots the current DB, restores, removes
  stale WAL/SHM and runs `quick_check`;
- `--check` reports schema/counts and the bootstrap candidate (earliest active
  user) without changes;
- run with the Glon service stopped; a locked DB fails rather than proceeding.

## Tests and results

`tests/glon-worlds-w5.7/schema.py` (`make w5.7a-schema-test`) covers:

- schema/tables/column/indexes, one `general`, all users as members;
- media files and referenced ids mapped to `general`;
- existing invitations preserved with NULL `group_id`;
- users/passwords/sessions/invites/rate, messages and media unchanged;
- no automatic admin promotion during migration without explicit flags;
- explicit named admin and `--admin-user`/`--approve-admin` gate;
- **bootstrap:** earliest active user, existing-admin no-op, disabled-user skip,
  no-active-user rollback, repeated bootstrap no-op, approval required;
- **fresh install:** first registration admin, second user; **concurrent first
  registrations** both succeed with exactly one admin;
- idempotent rerun; rollback restores legacy schema/rows and leaves
  messages/media unchanged;
- app starts on the migrated DB and keeps `/api/auth/session` 200 /
  `/api/messages` 401.

Result: **`W5.7A_SCHEMA PASS`**.

Full regression on the 1,024 dev build: static shell, W5.6.1 excerpt, W5.6
replies, W5.6 PWA, W5.3 UI, W5.5 Markdown, W5.4A media, W5.1 pilot,
`profile-check` (8), frozen S1 — all PASS.

## SITE capacity

After the bootstrap revision, with the migrated DB and 1,024-site build:

| Metric | Value |
|---|---|
| Sites used | **576** |
| Cap | **1,024** |
| Free | **448** |
| Change from pre-bootstrap | **-24** (the registration path reuses the existing transactional helpers) |

Phase B budgets from 448 free.  The 640 cap would leave 64 free and is not
viable for the full group design.

## Next — Phase B

1. Add an app schema-version check/refusal for group features if `w5.7a` is
   absent (legacy `general` behaviour remains available).
2. Add authenticated group list/create/archive/member APIs; group-filtered
   messages/replies/media with membership checks; archived groups read-only
   where appropriate; CSRF/rate limits.
3. Add group UI and per-group archives in Phase C; preserve `general` and all
   current data; measure sites after each step.
4. Keep the capacity core change separate; no H1; no production change without
   approval.

## Boundaries

No group UI/APIs in Phase A, no W5.8 invitations, no production change, no push,
merge or deployment.  Frozen S1 untouched.
