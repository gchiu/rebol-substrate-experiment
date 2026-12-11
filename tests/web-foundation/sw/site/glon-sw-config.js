/* Asset manifest for the WF-5 test site (see web/glon-sw/README.md). */
self.GLON_SW_CONFIG = {
  app: "wf5test",
  version: "1",
  precache: ["/student/index.html", "/student/app.js", "/student/style.css",
             "/glon-sw-client.js", "/register-sw.js", "/lesson/1.html", "/student/version.txt"],
  /* Deliberate mistakes the server must make harmless: /personal/config.json
   * is answered by Glon (no-store); /protected/notes.txt is a static file
   * outside every --http-static-public prefix (no-store). */
  assets: ["/personal/config.json", "/protected/notes.txt"],
  assetPrefixes: ["/audio/"],
  navigateFallback: { "/student/": "/student/index.html" },
  networkOnly: ["/api/"],
  purgeCaches: ["glon-static-"]               /* the pilot workers' caches */
};
