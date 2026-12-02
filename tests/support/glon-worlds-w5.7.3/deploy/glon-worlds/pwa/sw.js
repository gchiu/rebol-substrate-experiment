/* Glon Worlds service worker.
 *
 * Only public, versioned static assets are cached. Authenticated API calls,
 * media, previews and invitation/session data are never cached. Navigation is
 * network-first so an installed client always boots the current UI when online
 * and falls back to the precached public shell when offline.
 *
 * Bump CACHE_VERSION whenever index.html, the manifest, the icons or this file
 * change. Activating a new worker deletes every older cache.
 */
"use strict";

const CACHE_VERSION = "w5.7-c-4";
const CACHE_NAME = "glon-worlds-static-" + CACHE_VERSION;
const PRECACHE = [
  "/",
  "/index.html",
  "/app.css",
  "/app-admin.js",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/maskable-512.png"
];
const STATIC_PATHS = new Set([
  "/app.css",
  "/app-admin.js",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/maskable-512.png"
]);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE.map((url) => new Request(url, { cache: "reload" }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  const data = event.data || {};
  if (data.type !== "private-clear") return;
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      ))
      .then(() => {
        if (event.source && event.source.postMessage) {
          event.source.postMessage({ type: "private-clear-done" });
        }
      })
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  /* Never intercept the worker itself, the API, media or preview endpoints.
   * These are authenticated and/or mutable; they must always hit the network
   * and must never enter a cache. */
  if (url.pathname === "/sw.js" ||
      url.pathname.startsWith("/api/") ||
      url.pathname.startsWith("/media/")) {
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .catch(() => caches.match("/index.html").then((hit) => hit || caches.match("/")))
    );
    return;
  }

  if (STATIC_PATHS.has(url.pathname)) {
    event.respondWith(
      caches.match(request).then((hit) => {
        if (hit) return hit;
        return fetch(request).then((response) => {
          if (response && response.ok && response.type === "basic") {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        });
      })
    );
  }
});
