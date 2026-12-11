/* Asset manifest for the WF-5 test site (see web/glon-sw/README.md). */
self.GLON_SW_CONFIG = {
  app: "wf5test",
  version: "1",
  precache: ["/student/index.html", "/student/app.js", "/student/style.css",
             "/glon-sw-client.js", "/register-sw.js", "/lesson/1.html"],
  assets: ["/personal/config.json"],          /* answered by Glon with no-store: never stored */
  assetPrefixes: ["/audio/"],
  navigateFallback: { "/student/": "/student/index.html" },
  networkOnly: ["/api/"],
  purgeCaches: ["glon-static-"]               /* the pilot workers' caches */
};
