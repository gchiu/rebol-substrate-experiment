# ACCT-R4 canonical staging and integration report

Date: 2026-12-07
Repository: `/home/graham/repos/glon-acct-r`
Branch: `integration/glon-languages`
Starting point: Claude's canonical commit `7979586a`
DeepSeek work preserved: `95e4383` on `backup/deepseek-acct-r4` and
`design/gpk-2-acct-r`
Local integration commit: `d8b4f35`
Status: **staging only; no production changes, no deployment, no push.**

No runtime source was modified. No HTTP bridge was reimplemented. No Glon
Languages content was rebuilt.

---

## 1. Environment

- Canonical runtime: `7979586a`
- Memory profile: `server`
- HTTP mode: `--http-bridge`, `--http-root`, default transport workers
- Caddy: v2.11.9, isolated high-port staging only
- TLS: Caddy internal CA; Glon staging backend on loopback
- Database: fresh staging database
- Test drivers: curl, Python acceptance, headless Chromium with staging-only
  certificate handling

Staging backend: `127.0.0.1:9445`
Staging Caddy: `https://127.0.0.1:9446`
Production Caddy and Glon Languages were not restarted or contacted.

Staging trees:

```text
/var/tmp/glon-languages-acct-r4-pilot-stage
/var/tmp/acct-r4-pilot-caddy
```

They were stopped after testing.

---

## 2. Caddy teacher-authentication results

Caddy basic-auth users: `canto:test` (student) and `teacher:test` (teacher).

| Request | Actual result |
|---|---|
| student credentials + `X-Glon-Teacher: 1` -> `/api/teacher/progress` | `401` |
| anonymous + `X-Glon-Teacher: 1` -> teacher route | `401` |
| student credentials, no header | `401` |
| teacher credentials | `200`, progress JSON |
| logged-in student + header -> `/api/session` | `200`, student data only |
| `/classroom/*` | student `401`, teacher `200` |
| `/author/*` | student `401`, teacher `200` |
| `/api/authoring/*` | student `401`, teacher `200` |

All tested path variants with student credentials plus `X-Glon-Teacher: 1`
returned `401`:

```text
/api//teacher/progress
/API/teacher/progress
/api/teacher%2Fprogress
/api/x/../teacher/progress
/api/teacher/progress/
/student/../api/teacher/progress
/api/teacher//progress
/api/teacher/%2e%2e/teacher/progress
```

Published content remained available with student auth:

```text
/student/                                200
/student/curriculum.json                 200
/bundles/progressive-cur-routine.glon    200
/audio/canto-first-greeting-1.wav        200
```

### Limitation: direct loopback header trust

A direct request to the Glon backend on loopback with
`X-Glon-Teacher: 1` and no session returns teacher progress JSON. The backend
trusts that internal header; Caddy strips client-supplied copies and adds it
only after teacher authentication.

The backend is bound to `127.0.0.1`, so external students cannot reach it
directly. For the pilot it must remain loopback-only and must not be exposed
publicly. A stronger app-level teacher credential would be a separate change.

---

## 3. Actual browser flow

Verified through Caddy with headless Chromium against the actual Cantonese
student application:

- UI login and first-profile migration: PASS
- actual lesson opened and completed through the existing lesson player: PASS
- daily review card displayed and rated: PASS
- lesson completion and review/SRS state reached SQLite: PASS
- logout revoked the session: PASS
- second browser restored lesson completion, resume position, SRS items and
  review history: PASS
- teacher progress page showed the student and completion: PASS
- no browser page errors: PASS

The test used the actual `cur-routine` lesson and the existing `learner.js`,
lesson player, review UI, service worker and classroom pages.

---

## 4. Canonical acceptance suite

`python3 tests/acct-r4/acceptance.py --glon ./glon --max-rss-mib 100` on the
canonical runtime:

```text
ACCT_R4 PASS
30 students
30 logins
lesson save + >8-lesson sync paging
course separation
stale-save 409
teacher progress
10 simultaneous login+save: 3.13 s
backup created and verified
logout + rate limit
peak RSS 41.1 MiB
```

---

## 5. Blockers found and minimum fixes

### 5.1 Caddy forwarded header caused a canonical bridge failure

A Caddy-proxied teacher POST could machine-halt in the canonical bridge when
Caddy added `X-Forwarded-For`. Direct requests and GETs worked.

Minimum fix applied to the integration Caddy patch:

```caddy
header_up -X-Forwarded-For
```

on the authenticated `/api/teacher/*` reverse proxy. This is a Caddy
configuration change, not a runtime change.

### 5.2 Service worker cached API responses

`web/sw.js` cached same-origin GET responses, including `/api/session`. A
cached pre-login session could survive the login reload, making the first
migrated login appear signed out.

Minimum fixes applied:

- new `integrations/glon-languages/patches/sw.js.patch` returns before caching
  any `/api/` request;
- `cloud.js` requests use `cache: "no-store"`.

### 5.3 Direct loopback header trust

See section 2. Not externally reachable while the backend stays loopback-only.
No app-level change was made for the pilot.

---

## 6. Changes committed at d8b4f35

```text
integrations/glon-languages/patches/Caddyfile.template.patch
integrations/glon-languages/patches/sw.js.patch          new
integrations/glon-languages/student/cloud.js
integrations/glon-languages/install-staging.sh
integrations/glon-languages/README.md
```

No runtime file, frozen S1 file, published lesson, audio, authoring tool,
learner data or spaced-repetition code was changed.

`./check-frozen-s1.sh` passes.

---

## 7. Minimum rollout requirements

1. Use canonical `7979586a` plus integration `d8b4f35`.
2. Run the backend with `--http-bridge`, `server` profile, and `--http-root`.
3. Apply the updated Caddy teacher-API route including
   `header_up -X-Forwarded-For`.
4. Apply the service-worker API bypass.
5. Keep the backend loopback-only; do not expose 9445/8443.
6. Deploy static web files first, then run the existing GL-OPS-1
   `python3 tools/sync-content.py` overlay.
7. Keep shared student basic auth during the pilot.
8. Do not deploy without explicit approval.

No production deployment was made.
