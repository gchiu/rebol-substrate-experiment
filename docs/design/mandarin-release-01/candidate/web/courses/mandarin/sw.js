// GL-L5.1 offline static-asset cache.
//
// The native Glon/CivetWeb server sends `Cache-Control: no-store` for every
// response and the runtime is frozen, so HTTP caching cannot be enabled from
// the server. This service worker provides the same benefit without touching
// the server: versioned static assets are cached once and served cache-first,
// while HTML and the mutable audio manifest are network-first (revalidated).
//
// Invalidation: the cache name embeds the build version (see version.js). A
// deploy that changes assets bumps the version; on activate, every cache from
// a previous version is deleted, so stale assets are never served.
//
// Privacy: only same-origin GET requests for static assets are cached. Cache
// Storage is private to the user's browser profile (never a shared/public
// cache), and learner data lives in localStorage and is never fetched over the
// network, so no private data is stored. The dev basic-auth credential that the
// reverse proxy adds is not user data and does not prevent caching.
"use strict";
const VERSION = "20261218-mandarin-release-01";
const SCOPE_PATH = new URL(self.registration.scope).pathname;
const SCOPE_TAG = SCOPE_PATH.replace(/^\/|\/$/g, "").replace(/[^A-Za-z0-9._-]+/g, "_");
const CACHE_PREFIX = SCOPE_TAG ? "glon-path-" + SCOPE_TAG + "-" : "glon-static-";
const CACHE = CACHE_PREFIX + VERSION;

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (e) =>
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys
      .filter((k) => k.indexOf(CACHE_PREFIX) === 0 && k !== CACHE)
      .map((k) => caches.delete(k)));
    await self.clients.claim();
  })()));

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // P06-B1: never cache API responses (session, login, sync, teacher data).
  // They are per-account and must always hit the network.
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return;
  const isHtml = req.mode === "navigate" || url.pathname.endsWith(".html");
  const isManifest = url.pathname.endsWith("/manifest.json");
  const isCurriculum = url.pathname.endsWith("/student/curriculum.json");
  const versioned = url.searchParams.get("v");
  if (isCurriculum) { e.respondWith(networkFirst(req)); return; }
  // Mutable content (HTML documents without a version, the audio manifest) is
  // revalidated; reliably versioned assets (anything with ?v=, plus other
  // static files) are cached immutably.
  if (isManifest) { e.respondWith(staleWhileRevalidate(req)); return; }
  if (isHtml && !versioned) { e.respondWith(networkFirst(req)); return; }
  e.respondWith(cacheFirst(req));
});

// Cache key ignores per-switch / per-lesson params (n, title, segs, lessonId)
// so a reused iframe that navigates with new data still hits cached preview.html.
function cacheKey(req) {
  const u = new URL(req.url);
  for (const k of ["n", "title", "segs", "lessonId", "lesson", "metaKey", "profileId", "classroom"]) u.searchParams.delete(k);
  return u.href;
}

async function cacheFirst(req) {
  const c = await caches.open(CACHE);
  const key = cacheKey(req);
  const hit = await c.match(key);
  if (hit) return hit;
  // Media Range requests return 206, which Cache.put rejects. Fetch the
  // complete versioned resource once for small lesson audio and cache it so
  // independent Cantonese replay and narration replay remain available offline.
  const wantsRange = !!(req.headers && req.headers.has("range"));
  const fetchReq = wantsRange ? new Request(req.url, { method: "GET" }) : req;
  const res = await fetch(fetchReq);
  if (res.status === 200) {
    try { await c.put(key, res.clone()); } catch (e) {}
  }
  return res;
}

async function networkFirst(req) {
  const c = await caches.open(CACHE);
  try {
    const res = await fetch(req);
    if (res.ok) c.put(req, res.clone());
    return res;
  } catch (err) {
    const hit = await c.match(req);
    if (hit) return hit;
    throw err;
  }
}

// Mutable manifest: serve the cached copy immediately (fast) and refresh it in
// the background so the next load sees any regenerated recordings.
async function staleWhileRevalidate(req) {
  const c = await caches.open(CACHE);
  const hit = await c.match(req);
  const network = fetch(req).then((res) => {
    if (res.ok) c.put(req, res.clone());
    return res;
  }).catch(() => null);
  if (hit) return hit;
  const res = await network;
  if (res) return res;
  throw new Error("manifest unavailable and no cached copy");
}