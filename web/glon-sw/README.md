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
default, so a worker that respects it stores nothing. Start the server with

    glon --http-root DIR --http-static-cache revalidate ...

and static files carry `Cache-Control: no-cache` instead: they may be
stored, and the browser revalidates them before reuse. Responses from the
Glon program keep `no-store`. Without the flag the worker still runs safely
but stores nothing, and `GlonSW.status()` lists every precache entry under
`missing`.

## The manifest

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
- **purgeCaches:** cache-name prefixes deleted on activation, in addition to
  this app's older versions.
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

## Migrating from an unsafe worker

The Glon Languages pilot workers (`pilot-04`, `pilot-06`, copies in
`tests/web-foundation/sw/fixtures`) cache API answers in `glon-static-*`
caches. To replace them:

1. Serve `glon-sw.js` at the same URL (`/sw.js`). Keep the existing
   registration script; the browser compares the script and installs the new
   worker on the next navigation or update check.
2. Put `glon-sw-config.js` next to it, with `purgeCaches: ["glon-static-"]`.
3. Start the server with `--http-static-cache revalidate`.
4. Keep `/api/` out of every list.

On activation the new worker deletes the old caches, takes control of open
tabs without a reload and posts `glon-sw-activated` (with `purged`) to them.
It does not touch `localStorage`, IndexedDB or cookies, so progress a page has
queued locally survives. A page that keeps such a queue must still send it
under the right account (see above).

`tests/web-foundation/sw/sw_test.py` checks this upgrade from both pilot
workers in Chromium (desktop, Pixel 7 and iPhone 13 emulation) and Firefox.
