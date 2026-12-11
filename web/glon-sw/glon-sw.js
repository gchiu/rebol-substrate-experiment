/* Glon reference service worker (GLON-WEB-FOUNDATION-01 WF-5).
 *
 * Generic: an application does not edit this file.  It serves it at the URL
 * its pages register (usually /sw.js) and puts its own asset manifest,
 * glon-sw-config.js, in the same directory (see web/glon-sw/README.md).
 *
 * What it caches: only same-origin GET requests for paths the manifest lists
 * (exact paths in `precache` and `assets`, or path prefixes in
 * `assetPrefixes`), and only responses that are 200, same-origin ("basic"),
 * without Cache-Control no-store or private, and without Vary on Cookie or
 * Authorization.  A Glon server marks --http-root files storable only under
 * its --http-static-public prefixes (--http-static-cache revalidate); other
 * static files and everything a Glon program answers carry no-store and are
 * never kept, even if listed here.
 *
 * What it never touches: non-GET requests, other origins, requests carrying
 * Authorization, and every path under `networkOnly` (default /api/).  These go
 * to the network exactly as without a worker, so an API call made offline
 * fails as a network error: never a cached or invented success.  Pages that
 * are not listed are not stored either; if one cannot be loaded, the worker
 * answers an explicit offline page (503, X-Glon-Offline: 1).
 *
 * Migration: on activation it deletes every older cache of this app and every
 * cache whose name starts with one of `purgeCaches` (for example the
 * "glon-static-" caches of the Glon Languages pilot workers, which stored API
 * answers), then takes control of open pages and tells them
 * {type: "glon-sw-activated"}.  It never touches localStorage, IndexedDB or
 * cookies, so progress a page has queued locally survives the upgrade.
 */
"use strict";

importScripts("glon-sw-config.js");

const CFG = self.GLON_SW_CONFIG || {};
/* The manifest is checked each time the worker starts; an entry that could
 * reach private data, or another application's caches, is dropped (and
 * reported to pages as a problem) rather than trusted. */
const problems = [];

/* Cache names are "glon-sw:<app>:<version>".  The app name may not contain
 * ":", so one app's prefix can never match another app's caches on the same
 * origin ("glon-sw:lang:" does not match "glon-sw:lang-2:" or
 * "glon-sw:lang:x:..." of an app named "lang:x").  With an invalid name the
 * worker stores nothing and deletes only valid purgeCaches. */
const APP_OK = typeof CFG.app === "string" && /^[a-z0-9][a-z0-9-]{0,63}$/.test(CFG.app);
if (!APP_OK) problems.push("app: must be 1-64 of a-z 0-9 - (got " + JSON.stringify(CFG.app) + "); nothing is cached");
const APP = APP_OK ? CFG.app : "";
const VERSION = String(CFG.version || "0");
const ROOT_PREFIX = "glon-sw:";
const PREFIX = ROOT_PREFIX + APP + ":";
const CACHE = PREFIX + VERSION;
function paths(list, what) {
  const out = [];
  for (const p of Array.isArray(list) ? list : []) {
    if (typeof p !== "string" || p[0] !== "/" || p.startsWith("//")) { problems.push(what + ": not a same-origin path: " + p); continue; }
    out.push(p);
  }
  return out;
}
const NETWORK_ONLY = paths(CFG.networkOnly || ["/api/"], "networkOnly");
function networkOnly(path) {
  return NETWORK_ONLY.some((p) => p.endsWith("/") ? path.startsWith(p) || path + "/" === p : path === p || path.startsWith(p + "/"));
}
function allowed(list, what) {
  return paths(list, what).filter((p) => {
    if (networkOnly(p) || NETWORK_ONLY.some((n) => n.startsWith(p))) { problems.push(what + ": overlaps networkOnly: " + p); return false; }
    return true;
  });
}
const PRECACHE = APP_OK ? allowed(CFG.precache, "precache") : [];
const ASSETS = new Set(APP_OK ? PRECACHE.concat(allowed(CFG.assets, "assets")) : []);
const ASSET_PREFIXES = (APP_OK ? allowed(CFG.assetPrefixes, "assetPrefixes") : []).filter((p) => {
  if (!p.endsWith("/") || p === "/") { problems.push("assetPrefixes: must end with / and not be /: " + p); return false; }
  return true;
});
/* purgeCaches names caches of older, non-reference workers of this app (for
 * example the pilot workers' "glon-static-").  An entry may not reach any
 * reference-worker cache ("glon-sw:..." of this or another app; this app's
 * own old versions are deleted anyway) and must be at least 4 characters, so
 * "", "g" or "glon-sw" cannot sweep the origin. */
const PURGE = (Array.isArray(CFG.purgeCaches) ? CFG.purgeCaches : []).filter((p) => {
  if (typeof p !== "string" || p.length < 4 || p.startsWith(ROOT_PREFIX) || ROOT_PREFIX.startsWith(p)) {
    problems.push("purgeCaches: refused: " + JSON.stringify(p)); return false;
  }
  return true;
});
const FALLBACKS = CFG.navigateFallback && typeof CFG.navigateFallback === "object" ? CFG.navigateFallback : {};
const RANGE_FILL = CFG.rangeFill !== false;

function listed(path) {
  return ASSETS.has(path) || ASSET_PREFIXES.some((p) => path.startsWith(p));
}

function storable(res) {
  if (!res || res.status !== 200 || res.type !== "basic") return false;
  const cc = (res.headers.get("Cache-Control") || "").toLowerCase();
  if (/(^|[,\s])(no-store|private)([,\s=]|$)/.test(cc)) return false;
  const vary = (res.headers.get("Vary") || "").toLowerCase();
  if (vary.includes("*") || vary.includes("cookie") || vary.includes("authorization")) return false;
  return true;
}

async function put(req, res) {
  if (!APP_OK || !storable(res)) {
    /* release the unread body, or its connection stays held (install then
     * stalls once the browser's per-host connection pool is used up) */
    if (res && res.body) res.body.cancel().catch(() => {});
    return false;
  }
  const c = await caches.open(CACHE);
  await c.put(req, res);
  return true;
}

self.addEventListener("install", (event) => {
  /* Never fails: an asset that cannot be fetched or is not storable is
   * skipped, so a new safe worker always replaces an old unsafe one. */
  event.waitUntil((async () => {
    for (const p of PRECACHE) {
      try {
        const req = new Request(p, { cache: "reload", credentials: "same-origin" });
        const res = await fetch(req);
        await put(p, res);
      } catch (e) { /* reported by status as missing */ }
    }
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const purged = [];
    for (const k of await caches.keys()) {
      if (k === CACHE) continue;
      if ((APP_OK && k.startsWith(PREFIX)) || PURGE.some((p) => k.startsWith(p))) { await caches.delete(k); purged.push(k); }
    }
    await self.clients.claim();
    for (const c of await self.clients.matchAll({ includeUncontrolled: true, type: "window" }))
      c.postMessage({ type: "glon-sw-activated", app: APP, version: VERSION, purged: purged, problems: problems.slice() });
  })());
});

self.addEventListener("message", (event) => {
  const d = event.data || {};
  if (d.type !== "glon-sw-status" || !event.source) return;
  event.waitUntil((async () => {
    if (!APP_OK) {
      event.source.postMessage({ type: "glon-sw-status", app: null, version: VERSION, offlineReady: false,
                                 missing: [], cached: 0, problems: problems.slice() });
      return;
    }
    const c = await caches.open(CACHE);
    const missing = [];
    for (const p of PRECACHE) if (!(await c.match(p))) missing.push(p);
    /* missing: not fetched, or not storable (status, no-store or private:
     * a Glon server needs --http-static-cache revalidate) */
    event.source.postMessage({ type: "glon-sw-status", app: APP, version: VERSION,
                               offlineReady: missing.length === 0, missing: missing,
                               cached: (await c.keys()).length, problems: problems.slice() });
  })());
});

function offlinePage() {
  return new Response("<!doctype html><meta charset=utf-8><title>Offline</title>" +
    "<p>This page is not available offline. Reconnect and try again.</p>",
    { status: 503, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Glon-Offline": "1" } });
}

/* A Range request answered from a stored full response (audio, video). */
async function fromRange(hit, range) {
  const m = /^bytes=(\d*)-(\d*)$/.exec(range.trim());
  if (!m) return null;
  const buf = await hit.arrayBuffer();
  const n = buf.byteLength;
  let start, end;
  if (m[1] === "") { const k = parseInt(m[2], 10); if (!(k > 0)) return null; start = Math.max(0, n - k); end = n - 1; }
  else { start = parseInt(m[1], 10); end = m[2] === "" ? n - 1 : Math.min(parseInt(m[2], 10), n - 1); }
  if (!(start <= end) || start >= n) return new Response(null, { status: 416, headers: { "Content-Range": "bytes */" + n } });
  const h = new Headers(hit.headers);
  h.set("Content-Range", "bytes " + start + "-" + end + "/" + n);
  h.set("Content-Length", String(end - start + 1));
  return new Response(buf.slice(start, end + 1), { status: 206, statusText: "Partial Content", headers: h });
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (networkOnly(url.pathname)) return;
  if (req.headers.has("Authorization")) return;
  const path = url.pathname;
  const isListed = listed(path);

  if (req.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const res = await fetch(req);
        if (isListed && !url.search) put(path, res.clone()).catch(() => {});
        return res;
      } catch (e) {
        if (!APP_OK) return offlinePage();
        const c = await caches.open(CACHE);
        const hit = (isListed && await c.match(path)) ||
                    (FALLBACKS[path] && await c.match(FALLBACKS[path])) ||
                    await matchFallbackPrefix(c, path);
        return hit || offlinePage();
      }
    })());
    return;
  }

  if (!isListed) return;

  const range = req.headers.get("Range");
  event.respondWith((async () => {
    const c = await caches.open(CACHE);
    const key = path + url.search;
    const hit = await c.match(key);
    if (hit && range) { const r = await fromRange(hit, range); if (r) return r; }
    if (hit && !range) return hit;
    const res = await fetch(req);
    if (!range) { put(key, res.clone()).catch(() => {}); return res; }
    /* A Range miss (audio): keep the whole file for later, offline use. */
    if (RANGE_FILL && res.status === 206)
      event.waitUntil(fetch(new Request(key, { credentials: "same-origin" }))
        .then((full) => put(key, full)).catch(() => {}));
    return res;
  })());
});

async function matchFallbackPrefix(c, path) {
  for (const [from, to] of Object.entries(FALLBACKS))
    if (from.endsWith("/") && path.startsWith(from)) { const hit = await c.match(to); if (hit) return hit; }
  return null;
}
