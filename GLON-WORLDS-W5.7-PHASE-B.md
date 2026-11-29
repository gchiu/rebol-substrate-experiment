# W5.7 Phase B — authenticated groups and access control

Status: implemented on branch `w5.7/phase-b` (implementation commit
`86406aa0`), not merged or deployed.
Base: `w5.7/phase-a` @ `80e8a2eb` (schema migration plus first-user /
bootstrap administrator policy).

## Scope

Phase B adds authenticated group APIs and enforces group membership for
messages, replies and media. It does not add a group UI, W5.8 invitations,
or any change to the frozen S1 substrate. The application auto-detects the
Phase A schema; without it the legacy `general` behaviour is preserved and
group APIs return `503`.

## Schema gate

At startup `gw/schema-check` reads `meta.schema_version`. Only `w5.7a`
enables groups (`gw/schema-ok = 1`). The migration remains a deployment-time
tool (`scripts/w5.7-migrate.py`); the app never runs it.

## API

All routes require an authenticated session; writes also require the
`X-CSRF-Token` header (or the JSON `csrf` field).

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/groups` | groups the caller can see; admins see every group |
| `GET` | `/api/groups?members=SLUG` | members of a group (member or global admin) |
| `POST` | `/api/groups` | `action` = `create`, `archive`, `add`, `remove` |

`POST` bodies:

```json
{"action":"create","slug":"team","name":"Team","description":"..."}
{"action":"archive","slug":"team"}
{"action":"add","group":"team","username":"bob","role":"member"}
{"action":"remove","group":"team","username":"bob"}
```

Group creation and archive require a **global administrator**
(`users.role = 'admin'`). Member add/remove also requires a global
administrator. A group creator is recorded as its `admin` member, but group
membership roles do not currently grant administration: Phase B keeps a
single administration policy while the UI is absent.

Responses use the existing JSON error shape (`{"error": "..."}`). Statuses:

- `400` malformed slug/name/description/action/role;
- `401` unauthenticated;
- `403` authenticated but not an administrator, or missing CSRF;
- `404` unknown group, or a group the caller may not see (membership is not
  disclosed);
- `409` duplicate slug, archived group write, or a busy transaction;
- `503` schema not migrated.

## Access rules

- **List/retrieve:** a message is readable only by a member of its group.
  Non-members receive `404` for both listings and guessed message ids.
  `general` remains readable by every authenticated user because every user
  is a member of it.
- **Post:** the target group must exist, be unarchived, and the caller must be
  a member. `general` remains the default group when the body omits `group`.
- **Replies:** the parent message must be in the same group as the new message
  (checked from the stored record, not from the request). Cross-group replies
  are rejected with `400`.
- **Media:** a media id is claimed into a group by the first message that uses
  it (`media_groups`). `/media/<id>` requires membership in that group.
  Guessed media ids from another group return `404`.
- **Revocation:** membership is checked on every request; removing a member
  immediately removes message, reply and media access. Removing a member is
  allowed even after a group is archived (revocation must not be blocked);
  adding members to an archived group is rejected.
- **Archived groups:** read-only. Listing and retrieval continue for members;
  new posts and member additions return `409`.
- **Legacy compatibility:** with no Phase A schema all messages are `general`.
  After migration the legacy `general` group is seeded and existing messages
  and media references are mapped to it.

## Storage

Phase B uses the Phase A tables: `groups`, `group_members`, `media_groups`
and nullable `auth_invites.group_id`. No new table or column is introduced.
Group membership is one row per `(group_id, user_id)`; `role` is `admin` or
`member`. Media ownership is one group per media id (`media_groups.media_id`
is unique).

## Tests

`make w5.7b-groups-test` runs `tests/glon-worlds-w5.7/phase_b.py`:

- group API gated before migration;
- unauthenticated and non-administrator access;
- group create, duplicate and invalid slug;
- member add/list/remove and hidden groups;
- message and by-id isolation between groups;
- reply-to cross-group rejection and unknown groups;
- media isolation and revocation;
- archived group read-only behaviour;
- general compatibility before and after group operations;
- CSRF required on writes;
- member removal revocation.

The test starts on a fresh install, registers the first-user administrator,
runs the Phase A migration, and then exercises the API. It uses the same
1,024-site development build as the other W5.7 tests.

Regressions run on this branch:

- `W5.6.1-PWA` (`make w5.6-pwa-test`) — replies, excerpt UI and PWA;
- `W5.1-PILOT` (`make w5.1-test`);
- `W5.7A_SCHEMA` (`make w5.7a-schema-test`);
- `W5.7B_GROUPS` (`make w5.7b-groups-test`).

## Capacity

Measured on the `server-https` profile with the `ci/glon-site-cap` 1,024-site
change (development only, not part of this branch):

| Resource | Used | Cap | Free |
|---|---|---|---|
| func sites (`next_site`) | **777** | 1,024 | **247** |
| global bindings | 432 | 512 | 80 |
| symbols | 796 | 1,024 | 228 |

Phase A bootstrap left 576 sites used. Phase B adds 201 sites. The
1,024-site change is still a separate, unmerged experiment; a 640-site build
would not load this application.

## Limitations

- There is no group UI; the API is the only interface.
- Global administrators, not group administrators, manage groups and members.
  The `role` stored on `group_members` is recorded but not yet used for
  authorisation.
- No invitation-to-group flow (W5.8); `auth_invites.group_id` is unused by
  Phase B.
- The migration has not been run in production; deployment requires stopping
  the service, backing up, running `scripts/w5.7-migrate.py`, and starting the
  Phase B binary. No production change was made by this work.
- Group operations use `BEGIN IMMEDIATE` and reject a busy database with
  `503`; there is no retry loop.
- Message listing decodes the `group` field per line when the schema is
  present; the legacy path skips group parsing entirely.
