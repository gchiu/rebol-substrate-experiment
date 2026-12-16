// Mandarin edition service worker registration (path-scoped).
"use strict";
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/courses/mandarin/sw.js").catch((e) => {
      if (window.console) console.log("[glon] service worker not registered: " + e.message);
    });
  });
}
