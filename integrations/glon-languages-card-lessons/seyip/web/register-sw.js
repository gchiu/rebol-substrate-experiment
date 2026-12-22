// Register the GL-L5.1 static-asset service worker scoped to the directory
// containing this script. On the shared preview root that is "/" as before;
// under an experimental path (for example /experimental/vocabulary-01/) it
// registers that path's own /sw.js with a path-scoped scope, so it cannot
// replace or control the shared preview service worker. Registration is
// best-effort: if the browser or environment disallows service workers, the
// app still works (served with no-store, just without the offline cache).
"use strict";
if ("serviceWorker" in navigator) {
  var scriptEl = document.currentScript;
  var swUrl = scriptEl && scriptEl.src ? new URL("sw.js", scriptEl.src).href : "/sw.js";
  var scopePath = new URL("./", swUrl).pathname;
  window.addEventListener("load", () => {
    navigator.serviceWorker.register(swUrl, { scope: scopePath }).catch((e) => {
      if (window.console) console.log("[glon] service worker not registered: " + e.message);
    });
  });
}
