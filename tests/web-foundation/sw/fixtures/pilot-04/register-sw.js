// Register the GL-L5.1 static-asset service worker (scope "/"). Loaded by the
// student, lesson preview and authoring pages. Registration is best-effort: if
// the browser or environment disallows service workers, the app still works
// (served with no-store, just without the offline cache).
"use strict";
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch((e) => {
      if (window.console) console.log("[glon] service worker not registered: " + e.message);
    });
  });
}