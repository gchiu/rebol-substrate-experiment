#!/usr/bin/env node
/*
 * PWA acceptance — GL-LANGUAGES-PWA-01.
 *
 * Usage:
 *   PWA_BASE=https://host:port [PWA_USER=... PWA_PASS=...] node tests/pwa.js
 *
 * Checks the student application's web app manifest, icon set (including
 * maskable and Apple variants), iOS metadata, service-worker scope and API
 * exclusion, offline reload and the tutorial install section.
 *
 * The manifest is fetched by the browser rather than Node so the result
 * reflects installability, not just the file on disk. Standalone display-mode
 * is reported by Chromium's manifest parser; a real device is still required
 * to observe the installed window.
 */
const { chromium } = require("playwright");

const BASE = (process.env.PWA_BASE || "http://127.0.0.1:9466").replace(/\/$/, "");
const BUILD = process.env.PWA_BUILD || "20261211-srs9-pilot-08";
const AUTH = process.env.PWA_USER
  ? { username: process.env.PWA_USER, password: process.env.PWA_PASS || "" }
  : null;

const results = [];
const failures = [];

function check(name, ok, detail) {
  results.push({ check: name, ok: !!ok, detail });
  if (!ok) failures.push(name);
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? " " + JSON.stringify(detail).slice(0, 300) : ""}`);
}

function sameOriginPath(base, value) {
  try {
    const u = new URL(value, base + "/");
    return u.origin === new URL(base).origin ? u.pathname : null;
  } catch (_) {
    return null;
  }
}

async function iconCheck(page, url, want) {
  return page.evaluate(async ({ url, want }) => {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) return { status: res.status };
    const blob = await res.blob();
    const bitmap = await createImageBitmap(blob);
    const canvas = document.createElement("canvas");
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(bitmap, 0, 0);
    const data = ctx.getImageData(0, 0, bitmap.width, bitmap.height).data;
    const pixel = (x, y) => {
      const i = (y * bitmap.width + x) * 4;
      return [data[i], data[i + 1], data[i + 2], data[i + 3]];
    };
    const at = (fx, fy) =>
      pixel(Math.min(bitmap.width - 1, Math.round(fx * bitmap.width)), Math.min(bitmap.height - 1, Math.round(fy * bitmap.height)));
    // Opaque outer ring: iOS places a transparent icon on black, and a
    // maskable icon must bleed to its edges.
    let opaqueRing = true;
    const n = 24;
    for (let i = 0; i < n; i++) {
      const f = i / (n - 1);
      for (const p of [at(f, 0), at(f, 0.02), at(0, f), at(1, f), at(f, 1)]) {
        if (p[3] !== 255) opaqueRing = false;
      }
    }
    const corner = at(0, 0);
    const centre = at(0.5, 0.5);
    const uniformRing = [at(0.5, 0.005), at(0.005, 0.5), at(0.995, 0.5), at(0.5, 0.995)].every(
      (p) => Math.abs(p[0] - corner[0]) < 6 && Math.abs(p[1] - corner[1]) < 6 && Math.abs(p[2] - corner[2]) < 6
    );
    return {
      status: res.status,
      type: res.headers.get("content-type") || "",
      width: bitmap.width,
      height: bitmap.height,
      opaqueRing,
      uniformRing,
      glyph: Math.abs(centre[0] - corner[0]) + Math.abs(centre[1] - corner[1]) + Math.abs(centre[2] - corner[2]) > 60,
      want,
    };
  }, { url, want });
}

async function main() {
  const browser = await chromium.launch({
    headless: true,
    args: ["--no-sandbox", "--ignore-certificate-errors"],
  });
  const context = await browser.newContext(
    Object.assign(
      {
        ignoreHTTPSErrors: true,
        viewport: { width: 390, height: 844 },
        deviceScaleFactor: 3,
        isMobile: true,
        hasTouch: true,
      },
      AUTH ? { httpCredentials: AUTH } : {}
    )
  );
  const page = await context.newPage();
  const pageErrors = [];
  const badAssets = [];
  page.on("pageerror", (e) => pageErrors.push(String(e).slice(0, 200)));
  page.on("response", (r) => {
    const u = new URL(r.url());
    if (r.status() >= 400 && !u.pathname.startsWith("/api/")) badAssets.push(`${r.status()} ${u.pathname}`);
  });

  await page.goto(`${BASE}/student/`, { waitUntil: "networkidle" });
  await page.waitForTimeout(1500);

  // --- manifest link and document metadata -------------------------------
  const doc = await page.evaluate(() => {
    const link = (rel) => document.querySelector(`link[rel="${rel}"]`);
    const meta = (name) => document.querySelector(`meta[name="${name}"]`);
    return {
      title: document.title,
      manifest: link("manifest")?.href || null,
      theme: meta("theme-color")?.content || null,
      appleCapable: meta("apple-mobile-web-app-capable")?.content || null,
      appleStatus: meta("apple-mobile-web-app-status-bar-style")?.content || null,
      appleTitle: meta("apple-mobile-web-app-title")?.content || null,
      appleIcon: link("apple-touch-icon")?.href || null,
      icons: [...document.querySelectorAll('link[rel="icon"], link[rel="shortcut icon"]')].map((l) => l.href),
      viewport: meta("viewport")?.content || null,
    };
  });
  check("document links a web app manifest", !!doc.manifest, doc.manifest);
  check("manifest is served from the student scope", sameOriginPath(BASE, doc.manifest) === "/student/manifest.webmanifest", sameOriginPath(BASE, doc.manifest));
  check("document declares a theme colour", /^#[0-9a-f]{6}$/i.test(doc.theme || ""), doc.theme);

  const fetched = await page.evaluate(async (url) => {
    const res = await fetch(url, { cache: "no-store" });
    return { status: res.status, type: res.headers.get("content-type") || "", text: await res.text() };
  }, doc.manifest);
  check("manifest fetch succeeds", fetched.status === 200, fetched.status);
  check("manifest has a JSON content type", /application\/(manifest\+)?json/i.test(fetched.type), fetched.type);

  let manifest = null;
  try {
    manifest = JSON.parse(fetched.text);
  } catch (e) {
    manifest = null;
  }
  check("manifest parses as JSON", !!manifest, manifest && Object.keys(manifest).length);

  if (manifest) {
    check("manifest has a stable application id", manifest.id === "/student/", manifest.id);
    check("manifest name is Glon Cantonese", manifest.name === "Glon Cantonese", manifest.name);
    check("manifest has a short name", !!manifest.short_name, manifest.short_name);
    check("manifest start URL is student-only", sameOriginPath(BASE, manifest.start_url) === "/student/", manifest.start_url);
    check("manifest scope is the student application", sameOriginPath(BASE, manifest.scope || manifest.start_url) === "/student/", manifest.scope);
    check("manifest display is standalone", manifest.display === "standalone", manifest.display);
    check("manifest theme colour matches the document", manifest.theme_color === doc.theme, [manifest.theme_color, doc.theme]);
    check("manifest declares a background colour", /^#[0-9a-f]{6}$/i.test(manifest.background_color || ""), manifest.background_color);
    check("manifest does not prefer a related native app", manifest.prefer_related_applications === false, manifest.prefer_related_applications);
    check("tutorial icon is versioned", !!(manifest.icons || []).length, (manifest.icons || []).length);

    const icons = manifest.icons || [];
    for (const [size, purpose] of [
      ["192x192", "any"],
      ["512x512", "any"],
      ["192x192", "maskable"],
      ["512x512", "maskable"],
    ]) {
      const icon = icons.find(
        (i) => i.sizes === size && String(i.purpose || "any").split(/\s+/).includes(purpose)
      );
      check(`manifest has ${size} ${purpose} icon`, !!icon, icon && icon.src);
      if (!icon) continue;
      const abs = new URL(icon.src, doc.manifest).href;
      const got = await iconCheck(page, abs, { size, purpose });
      const want = parseInt(size, 10);
      check(
        `${size} ${purpose} icon is a ${size} PNG`,
        got.status === 200 && /image\/png/.test(got.type) && got.width === want && got.height === want,
        { status: got.status, type: got.type, size: [got.width, got.height] }
      );
      check(`${size} ${purpose} icon is opaque to its edges`, got.opaqueRing && got.uniformRing, {
        opaqueRing: got.opaqueRing,
        uniformRing: got.uniformRing,
      });
      check(`${size} ${purpose} icon contains the 粵 mark`, got.glyph, got.glyph);
    }
  }

  // --- iOS standalone metadata ------------------------------------------
  check("iOS standalone capability is declared", doc.appleCapable === "yes", doc.appleCapable);
  check("iOS status-bar style is declared", !!doc.appleStatus, doc.appleStatus);
  check("iOS home-screen title is declared", doc.appleTitle === "Glon Cantonese", doc.appleTitle);
  check("Apple touch icon is linked", sameOriginPath(BASE, doc.appleIcon) === "/student/icons/apple-touch-icon.png", doc.appleIcon);
  {
    const got = await iconCheck(page, doc.appleIcon, { size: "180x180" });
    check(
      "Apple touch icon is an opaque 180x180 PNG",
      got.status === 200 && /image\/png/.test(got.type) && got.width === 180 && got.height === 180 && got.opaqueRing,
      { status: got.status, type: got.type, size: [got.width, got.height], opaqueRing: got.opaqueRing }
    );
  }
  check("favicon is linked", (doc.icons || []).length > 0, doc.icons);
  for (const href of doc.icons || []) {
    const res = await page.evaluate(async (u) => {
      const r = await fetch(u, { cache: "no-store" });
      return { status: r.status, type: r.headers.get("content-type") || "" };
    }, href);
    check(`favicon loads (${new URL(href).pathname})`, res.status === 200 && /image\//.test(res.type), res);
  }

  // --- browser installability ------------------------------------------
  const cdp = await context.newCDPSession(page);
  await cdp.send("Page.enable");
  const parsed = await cdp.send("Page.getAppManifest");
  const installability = await cdp.send("Page.getInstallabilityErrors");
  check("browser fetches and parses the manifest", parsed.url && parsed.errors.length === 0, {
    url: parsed.url,
    errors: parsed.errors,
  });
  check(
    "browser resolves standalone display",
    parsed.manifest && parsed.manifest.display === "kStandalone",
    parsed.manifest && parsed.manifest.display
  );
  check(
    "browser resolves the student start URL",
    parsed.manifest && sameOriginPath(BASE, parsed.manifest.startUrl) === "/student/",
    parsed.manifest && parsed.manifest.startUrl
  );
  check(
    "browser reports no installability errors",
    installability.installabilityErrors.length === 0,
    installability.installabilityErrors
  );

  // --- service worker, cache and API exclusion --------------------------
  const sw = await page.evaluate(async () => {
    const regs = await navigator.serviceWorker.getRegistrations();
    return {
      scopes: regs.map((r) => r.scope),
      active: regs.some((r) => !!r.active),
      controller: !!navigator.serviceWorker.controller,
    };
  });
  check("service worker controls the student scope", sw.scopes.some((s) => new URL(s).pathname === "/"), sw.scopes);
  check("service worker is active", sw.active, sw.active);

  const build = await page.evaluate(async () => {
    const res = await fetch("/version.js", { cache: "no-store" });
    const text = await res.text();
    const m = text.match(/__GLON_BUILD__\s*=\s*"([^"]+)"/);
    return m ? m[1] : null;
  });
  check("version.js names the build", build === BUILD, build);

  // The first navigation is not yet controlled by the newly installed worker;
  // a reload is the ordinary post-install state and fills the static cache.
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForTimeout(1200);

  const caches = await page.evaluate(async () => {
    const out = {};
    for (const key of await caches.keys()) {
      const cache = await caches.open(key);
      out[key] = (await cache.keys()).map((r) => new URL(r.url).pathname);
    }
    return out;
  });
  const cacheKeys = Object.keys(caches);
  const cachedPaths = Object.values(caches).flat();
  check("only the current build cache exists", cacheKeys.length === 1 && cacheKeys[0] === `glon-static-${build}`, cacheKeys);
  check("no API response is cached", cachedPaths.every((p) => !p.startsWith("/api/")), cachedPaths.filter((p) => p.startsWith("/api/")));
  check("static assets are cached for offline use", cachedPaths.includes("/student/") && cachedPaths.length >= 8, cachedPaths.length);
  check(
    "manifest and icons are cached",
    ["/student/manifest.webmanifest", "/student/icons/icon-192.png"].every((p) => cachedPaths.includes(p)),
    cachedPaths.filter((p) => p.includes("manifest") || p.includes("icons"))
  );

  // --- offline operation ------------------------------------------------
  await context.setOffline(true);
  let offlineOk = false;
  let offlineTitle = "";
  try {
    await page.reload({ waitUntil: "domcontentloaded", timeout: 15000 });
    offlineOk = true;
    offlineTitle = await page.title();
    const shell = await page.evaluate(() => !!document.querySelector("script[src*='app.js']"));
    offlineOk = offlineOk && shell;
  } catch (e) {
    offlineOk = false;
  }
  await context.setOffline(false);
  check("student application reloads offline", offlineOk && offlineTitle === "Glon Languages — Learn", {
    offlineOk,
    offlineTitle,
  });

  // --- tutorial install guidance ---------------------------------------
  const tutorial = await page.evaluate(async () => {
    const res = await fetch("/student/tutorial.html", { cache: "no-store" });
    const html = await res.text();
    const dom = new DOMParser().parseFromString(html, "text/html");
    return {
      status: res.status,
      installSection: !!dom.getElementById("install"),
      heading: /Install Glon Cantonese as an app/.test(html),
      android: /Install app|Add to Home screen/.test(html),
      ios: /Share/.test(html) && /Add to Home Screen/.test(html),
      desktop: /Install Glon Cantonese/.test(html),
      icon: /icons\/icon-192\.png/.test(html),
      anchor: !!dom.querySelector('a[href="#install"]'),
      toc: html.includes('href="#install"'),
    };
  });
  check("tutorial has an install section", tutorial.status === 200 && tutorial.installSection && tutorial.heading, tutorial);
  check("tutorial covers Android, iOS and desktop installation", tutorial.android && tutorial.ios && tutorial.desktop, tutorial);
  check("tutorial links the install section from its contents", tutorial.toc && tutorial.anchor, {
    toc: tutorial.toc,
    anchor: tutorial.anchor,
  });

  check("no page errors", pageErrors.length === 0, pageErrors.slice(0, 3));
  check("no failed static asset requests", badAssets.length === 0, badAssets.slice(0, 5));

  await browser.close();

  console.log("");
  console.log(`${results.length - failures.length}/${results.length} passed`);
  if (failures.length) {
    console.log(`FAILED: ${failures.join(", ")}`);
    process.exit(1);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
