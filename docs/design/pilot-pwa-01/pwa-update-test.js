/*
 * Service-worker application-update rehearsal — GL-LANGUAGES-PWA-01.
 *
 * Serves the candidate web root over http://127.0.0.1 (a secure context) and
 * swaps the service-worker script to a new cache version between visits. This
 * exercises the real install/activate/claim path without touching the
 * candidate tree.
 */
const { chromium } = require("playwright");
const http = require("http");
const fs = require("fs");
const path = require("path");

const ROOT = process.env.PWA_WEB_ROOT;
if (!ROOT) {
  console.error("PWA_WEB_ROOT is required");
  process.exit(2);
}
const PORT = 9470;
const V1 = "20261211-srs9-pilot-08";
const V2 = "20261211-srs9-pilot-08-update-test";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".webmanifest": "application/manifest+json",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".ttf": "font/ttf",
  ".mp4": "video/mp4",
  ".vtt": "text/vtt",
  ".glon": "text/plain; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
};

let mode = "v1";

const server = http.createServer((req, res) => {
  const url = new URL(req.url, `http://127.0.0.1:${PORT}`);
  let file = path.join(ROOT, decodeURIComponent(url.pathname));
  if (url.pathname.endsWith("/")) file = path.join(file, "index.html");
  if (!file.startsWith(ROOT)) {
    res.writeHead(403);
    res.end();
    return;
  }
  fs.readFile(file, (err, data) => {
    if (err) {
      res.writeHead(404, { "Content-Type": "text/plain" });
      res.end("not found");
      return;
    }
    const ext = path.extname(file);
    const headers = { "Content-Type": MIME[ext] || "application/octet-stream" };
    if (/\/sw\.js$|\/version\.js$|\/register-sw\.js$/.test(url.pathname)) {
      headers["Cache-Control"] = "no-store";
    }
    if (/\/sw\.js$/.test(url.pathname) && mode === "v2") {
      data = Buffer.from(
        data
          .toString("utf8")
          .replace(`const VERSION = "${V1}"`, `const VERSION = "${V2}"`)
          .replace("// GL-L5.1 offline static-asset cache.", "// GL-L5.1 offline static-asset cache. UPDATE-REHEARSAL-V2")
      );
    }
    res.writeHead(200, headers);
    res.end(data);
  });
});

const results = [];
const failures = [];
function check(name, ok, detail) {
  results.push({ name, ok: !!ok, detail });
  if (!ok) failures.push(name);
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? " " + JSON.stringify(detail).slice(0, 300) : ""}`);
}

(async () => {
  await new Promise((resolve) => server.listen(PORT, "127.0.0.1", resolve));
  const browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));

  await page.goto(`http://127.0.0.1:${PORT}/student/`, { waitUntil: "networkidle" });
  await page.waitForFunction(() => !!navigator.serviceWorker.controller, null, { timeout: 15000 });
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  let state = await page.evaluate(async () => ({
    controller: !!navigator.serviceWorker.controller,
    caches: await caches.keys(),
  }));
  check("v1 worker controls the page", state.controller, state);
  check("v1 cache is present", state.caches.includes(`glon-static-${V1}`), state.caches);
  const v1Paths = await page.evaluate(async (key) => {
    const c = await caches.open(key);
    return (await c.keys()).map((r) => new URL(r.url).pathname);
  }, `glon-static-${V1}`);
  check("v1 cache holds the student shell", v1Paths.includes("/student/") && v1Paths.length >= 8, v1Paths.length);

  // Publish the new worker and ask the registration to check for it.
  mode = "v2";
  const changed = await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.getRegistration();
    return new Promise((resolve) => {
      let done = false;
      const finish = (why) => {
        if (done) return;
        done = true;
        resolve(why);
      };
      reg.addEventListener("updatefound", () => {
        const w = reg.installing;
        if (w) w.addEventListener("statechange", () => w.state === "activated" && finish("activated"));
      });
      navigator.serviceWorker.addEventListener("controllerchange", () => finish("controllerchange"));
      reg.update().catch(() => finish("update-error"));
      setTimeout(() => finish("timeout"), 20000);
    });
  });
  await page.waitForTimeout(1500);
  state = await page.evaluate(async () => ({
    controller: !!navigator.serviceWorker.controller,
    caches: await caches.keys(),
  }));
  check("updated worker takes control", changed === "activated" || changed === "controllerchange", changed);
  check("old build cache is removed on activation", !state.caches.includes(`glon-static-${V1}`), state.caches);

  // The updated application boots once online, then serves its shell offline.
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForTimeout(1000);
  state = await page.evaluate(async () => ({ caches: await caches.keys() }));
  check("new build cache is created for the updated app", state.caches.includes(`glon-static-${V2}`), state.caches);

  await context.setOffline(true);
  let offline = false;
  try {
    await page.reload({ waitUntil: "domcontentloaded", timeout: 15000 });
    offline = (await page.title()) === "Glon Languages — Learn";
  } catch (_) {
    offline = false;
  }
  await context.setOffline(false);
  check("updated application boots offline", offline, offline);

  check("no page errors during the update", errors.length === 0, errors.slice(0, 3));

  await browser.close();
  server.close();

  console.log("");
  console.log(`${results.length - failures.length}/${results.length} passed`);
  if (failures.length) {
    console.log(`FAILED: ${failures.join(", ")}`);
    process.exit(1);
  }
})().catch(async (e) => {
  console.error(e);
  server.close();
  process.exit(1);
});
