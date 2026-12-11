# Glon reference service worker (WF-5)

A service worker that Glon web applications use unchanged. Each application
supplies only a small asset manifest. It is part of GLON-WEB-FOUNDATION-01;
the design is in `docs/design/GLON-WEB-FOUNDATION-01.md` §10.

| File | What it is |
|---|---|
| `glon-sw.js` | The worker. Serve it unchanged at the URL your pages register, usually `/sw.js`. |
| `glon-sw-client.js` | Optional page helper: status, server reachability, a per-account pending queue. |
| `glon-sw-config.js` | Written by the application: the manifest, in the same directory as the worker. |

## What it does and never does

It caches **only** same-origin `GET` requests for paths the manifest lists,
and stores a response only if it is `200`, same-origin, has no
`Cache-Control: no-store` or `private`, and does not vary on `Cookie` or
`Authorization`.

It **never** intercepts:
- non-`GET` requests;
- other origins;
- requests carrying `Authorization`;
- anything under `networkOnly` (default `/api/`): sign-in, sessions and
  progress always reach the server.

Offline, an API call fails as a network error, exactly as without a worker.
The worker never answers one from a cache or invents a success. A page that
is not listed and cannot be loaded gets an explicit offline page (`503`,
`X-Glon-Offline: 1`).

Cookies are not visible to a service worker, so the worker cannot tell a
personal response by its `Set-Cookie` header. Two rules cover that instead:
the manifest lists public files only, and everything a Glon program answers
carries `Cache-Control: no-store`, so even a wrongly listed Glon route is
never stored.

## Server setting

Glon's `--http-root` files are sent with `Cache-Control: no-store` by
default, so a worker that respects it stores nothing. Name the public,
non-personal parts of the tree explicitly:

    glon --http-root DIR --http-static-cache revalidate \
         --http-static-public /student/ --http-static-public /audio/ ...

Files under a `--http-static-public` prefix carry `Cache-Control: no-cache`:
they may be stored, and are revalidated before reuse. Every other static file
(for example teacher material behind Caddy's `basic_auth`) and every response
of the Glon program keep `no-store`, even if a manifest lists them by mistake.

- A prefix covers itself and what is below it: `/pub` covers `/pub` and
  `/pub/x`, never `/publicity`. `..` and encoded tricks are resolved first.
- `revalidate` without a `--http-static-public` prefix, or a prefix without
  `revalidate`, refuses to start.
- Without the flag the worker still runs safely but stores nothing, and
  `GlonSW.status()` lists every precache entry under `missing`.

Only files that are the same for every visitor may be public. If a file is
behind a login, or differs per user, leave it out.

`make web-foundation-sw-test` checks these headers through a real Caddy
(`reverse_proxy`, `encode gzip zstd`, `basic_auth`): Caddy passes them through
unchanged and adds none of its own.

## Two different caches

| | Browser HTTP cache (`--http-static-cache revalidate`) | Service-worker cache (this worker) |
|---|---|---|
| Controlled by | the server's `Cache-Control` header | the manifest and `glon-sw.js` |
| `no-cache` means | may be stored, but asked for again before every use | may be stored; the worker decides when to use it |
| Online use | every use is a request to the server. Glon does not answer 304, so the whole file is sent again | listed assets are served from Cache Storage without a request (navigations go to the network first) |
| Offline | nothing: revalidation needs the server | listed assets and fallback pages, if already stored |
| Updated by | the next request | a new manifest `version` (new worker): the precache is fetched again, old versions deleted |
| Cleared by | the browser | worker activation, or the user clearing site data |

`no-cache` is what makes a file eligible for the worker's cache. The worker,
not the HTTP cache, provides speed and offline use.

## Offline needs a populated cache

A browser can only work offline with what an earlier online visit stored.
A first visit while offline fails. Lessons that were never opened, and audio
never played, are not available offline unless they are in `precache`.
`GlonSW.status().offlineReady` is true only when every `precache` entry is
stored; check it before telling a student that lessons will work offline.

## The manifest

`app` names the cache (`glon-sw:<app>:<version>`): 1–64 characters of
`a-z`, `0-9` and `-`. Because the name cannot contain `:`, one app's cleanup
never matches another app's caches on the same origin. With an invalid name the
worker stores nothing and reports the problem.

```js
/* glon-sw-config.js */
self.GLON_SW_CONFIG = {
  app: "languages",                 // cache name: glon-sw:languages:<version>
  version: "20261212-1",            // change on every release
  precache: ["/student/", "/student/index.html", "/student/app.js"],
  assets: ["/student/curriculum.json"],
  assetPrefixes: ["/audio/", "/fonts/", "/student/lessons/"],
  navigateFallback: { "/student/": "/student/index.html" },
  networkOnly: ["/api/"],           // the default
  purgeCaches: ["glon-static-"]     // older workers' caches to delete
};
```

- **precache:** fetched at install. `offlineReady` is true when all are stored.
- **assets, assetPrefixes:** stored the first time they are used. A prefix must
  end with `/` and may not be `/`.
- **navigateFallback:** the stored page served offline for a navigation under a
  path (exact path, or a prefix ending in `/`).
- **networkOnly:** paths never intercepted. An entry in any other list that
  overlaps it is dropped and reported under `problems`.
- **purgeCaches:** cache-name prefixes of this app's older, non-reference
  workers, deleted on activation (this app's own older versions are deleted
  anyway). An entry shorter than 4 characters, or one that could match any
  `glon-sw:` cache (`glon-sw:`, `glon-`, `g`, `glon-sw:other:`), is refused and
  reported, so a manifest cannot delete another application's caches. Name a
  legacy prefix no other app on the origin uses.
- **rangeFill** (default `true`): a `Range` request (audio, video) that misses
  stores the whole file in the background. Later ranges, also offline, are cut
  from it.

## Page helper

```html
<script src="/glon-sw-client.js"></script>
<script>
  GlonSW.register("/sw.js");
  window.addEventListener("glon-sw", (e) => { /* e.detail.type === "glon-sw-activated" */ });
  const st = await GlonSW.status();               // offlineReady, missing, version
  const up = await GlonSW.serverReachable("/api/session");
  const q = GlonSW.queue(signedInAccountId);      // per-account pending items
  q.push(event);
  await q.flush(async (item) => (await fetch(...)).status === 200);
</script>
```

Report two separate things to the student: whether lessons work offline
(`offlineReady`), and whether the server can be reached (`serverReachable`).
Lessons can work offline while signing in and saving cannot.

`GlonSW.queue(account)` keeps each account's pending items under its own
`localStorage` key. Flush only with the signed-in account's id, taken from the
server (`/api/session`), never from the page's own memory of who was last
signed in. An item is removed only after the server accepts it.

## Releasing a new version

Change `version` and deploy. On the next update check (a navigation, or
`registration.update()`), the new worker fetches its precache, activates,
deletes the old version's cache, takes control of open pages and posts
`glon-sw-activated` with the new `version`.

A page loaded under the old version keeps running its old code, but from then
on gets the new version's assets, and an asset dropped from the manifest
comes from the network, never from the old cache. Its API calls and its
pending queue are unaffected. If old page code cannot work with new assets,
listen for `glon-sw-activated` and ask the student to reload.

## Migrating from an unsafe worker

The Glon Languages pilot workers (`pilot-04`, `pilot-06`, copies in
`tests/web-foundation/sw/fixtures`) cache API answers in `glon-static-*`
caches. To replace them:

1. Serve `glon-sw.js` at the same URL (`/sw.js`). Keep the existing
   registration script; the browser compares the script and installs the new
   worker on the next navigation or update check.
2. Put `glon-sw-config.js` next to it, with `purgeCaches: ["glon-static-"]`.
3. Start the server with `--http-static-cache revalidate` and a
   `--http-static-public` prefix for each public part of the tree.
4. Keep `/api/` out of every list.

On activation the new worker deletes the old caches, takes control of open
tabs without a reload and posts `glon-sw-activated` (with `purged`) to them.
It does not touch `localStorage`, IndexedDB or cookies, so progress a page has
queued locally survives. A page that keeps such a queue must still send it
under the right account (see above).

`tests/web-foundation/sw/sw_test.py` checks this upgrade from both pilot
workers in Chromium (desktop, Pixel 7 and iPhone 13 emulation) and Firefox.

## Browser coverage and what is outstanding

- **Tested:** Chromium (desktop, and with Pixel 7 and iPhone 13 emulation),
  Firefox (cases on already-open pages; Playwright's Firefox does not route
  new page loads through a service worker).
- **Outstanding: Safari / WebKit.** It has not been tested. The "iPhone 13"
  runs are Chromium imitating an iPhone's screen and touch, not Safari, and
  are not Safari acceptance. Safari differs in service-worker lifetime,
  storage eviction (Cache Storage can be cleared after about 7 days without a
  visit) and `Range` handling. Real Safari on macOS and iOS must be tested
  before relying on offline use there.
