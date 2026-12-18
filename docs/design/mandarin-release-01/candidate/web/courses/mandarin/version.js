// GL-L5.1 asset build version. Bump this on every deploy that changes any
// static asset; the service worker cache name and all versioned asset URLs
// derive from it, so a bump invalidates every previously cached asset.
"use strict";
window.__GLON_BUILD__ = "20261218-mandarin-release-01";
// Append the build version to a same-origin static asset URL so that the
// service worker can cache it immutably and a deploy invalidates it.
window.glonVer = function (u) {
  if (!u || typeof u !== "string") return u;
  if (u.indexOf("data:") === 0 || u.indexOf("blob:") === 0) return u;
  if (u.indexOf("?") >= 0 || u.indexOf("#") >= 0) return u;
  return u + "?v=" + window.__GLON_BUILD__;
};