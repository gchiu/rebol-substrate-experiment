#!/usr/bin/env node
/*
 * Student tutorial acceptance — GL-LANGUAGES-TUTORIAL-UPDATE-02.
 *
 * Usage:
 *   TUTORIAL_BASE=https://host:port [TUTORIAL_USER=... TUTORIAL_PASS=...] \
 *     node tests/tutorial.js
 *
 * Exits 0 only when the guide, all images, the walkthrough video, its caption
 * track, the in-page anchors, the student-header link and the responsive
 * layout all pass on desktop and phone.  This replaces the December 4–6 checks
 * that asserted tutorial.mp4, img/0*.png and a 3–5 minute video.
 */
const { chromium, devices } = require("playwright");

const BASE = (process.env.TUTORIAL_BASE || "http://127.0.0.1:9466").replace(/\/$/, "");
const AUTH = process.env.TUTORIAL_USER
  ? { username: process.env.TUTORIAL_USER, password: process.env.TUTORIAL_PASS || "" }
  : null;

const REQUIRED_TEXT = [
  "Which site are you using?",
  "Quick start",
  "A short walkthrough",
  "Signing in",
  "Your password",
  "Changing your password",
  "If you forget your password",
  "Change temporary password",
  "Password change required before studying",
  "Devices that are offline",
  "Your class",
  "Supplementary course",
  "Learner profiles on the preview",
  "Choosing a lesson",
  "Listen, say it, then recall",
  "Audio preferences",
  "Display modes",
  "Words and characters",
  "Building sentences",
  "Daily review",
  "Saving your progress",
  "Reading the prompt",
  "On a phone",
];

const results = [];
const failures = [];

function check(name, ok, detail) {
  results.push({ check: name, ok: !!ok, detail });
  if (!ok) failures.push(name);
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? " " + JSON.stringify(detail).slice(0, 240) : ""}`);
}

async function pageChecks(browser, name, contextOptions) {
  const context = await browser.newContext(
    Object.assign({ ignoreHTTPSErrors: true }, contextOptions, AUTH ? { httpCredentials: AUTH } : {})
  );
  const page = await context.newPage();
  const pageErrors = [];
  const badResponses = [];
  page.on("pageerror", (e) => pageErrors.push(String(e).slice(0, 200)));
  page.on("response", (r) => {
    if (r.status() >= 400) badResponses.push(`${r.status()} ${r.url().slice(-90)}`);
  });

  await page.goto(`${BASE}/student/tutorial.html`, { waitUntil: "networkidle" });
  await page.evaluate("[...document.images].forEach((i) => (i.loading = 'eager'))");
  await page.evaluate("window.scrollTo(0, document.body.scrollHeight)");
  await page.waitForTimeout(1200);
  await page.waitForLoadState("networkidle");

  const imageCount = await page.locator("img").count();
  const brokenImages = await page.evaluate(() =>
    [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.getAttribute("src"))
  );
  check(`${name}: at least 30 tutorial images`, imageCount >= 30, { imageCount });
  check(`${name}: every image loads`, brokenImages.length === 0, { brokenImages: brokenImages.slice(0, 5) });
  check(`${name}: no failed asset requests`, badResponses.length === 0, { badResponses: badResponses.slice(0, 5) });

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
  );
  check(`${name}: no horizontal scrolling`, overflow <= 1, { overflow });

  const bodyText = await page.locator("body").innerText();
  const missingText = REQUIRED_TEXT.filter((t) => !bodyText.includes(t));
  check(`${name}: required guide sections`, missingText.length === 0, { missingText });

  const missingAnchors = await page.evaluate(() =>
    [...document.querySelectorAll('a[href^="#"]')]
      .map((a) => a.getAttribute("href").slice(1))
      .filter((id) => id && !document.getElementById(id))
  );
  check(`${name}: every in-page link resolves`, missingAnchors.length === 0, { missingAnchors });

  const leaks = (await page.content()).match(
    /password\s*[:=]\s*\S+|demo\.[0-9a-f]{6}|uxcheck\.|\b[a-z]+:test\b|@[a-z0-9-]+\.[a-z.]+/gi
  );
  check(`${name}: no credentials or private names`, !leaks, { leaks: (leaks || []).slice(0, 5) });
  check(`${name}: no page errors`, pageErrors.length === 0, { pageErrors: pageErrors.slice(0, 3) });

  if (name === "desktop") {
    const video = await page.evaluate(
      () =>
        new Promise((resolve) => {
          const v = document.querySelector("#tutorial-video");
          const done = () =>
            resolve({
              duration: v.duration,
              width: v.videoWidth,
              height: v.videoHeight,
              cues: v.textTracks[0] ? ((v.textTracks[0].mode = "showing"), v.textTracks[0].cues ? v.textTracks[0].cues.length : -1) : -2,
            });
          if (v.readyState >= 1) setTimeout(done, 1200);
          else {
            v.addEventListener("loadedmetadata", () => setTimeout(done, 1200));
            v.load();
          }
        })
    );
    check("video is the 1280x900 walkthrough", video.width === 1280 && video.height === 900, video);
    check("video duration is 60–120 s", video.duration >= 60 && video.duration <= 120, { duration: video.duration });
    check("caption track has at least 20 cues", video.cues >= 20, { cues: video.cues });

    await page.goto(`${BASE}/student/`, { waitUntil: "networkidle" });
    const headerLinks = await page.locator("a[href*='tutorial.html']").count();
    check("student header links to the tutorial", headerLinks > 0, { headerLinks });
  }

  await context.close();
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  await pageChecks(browser, "desktop", { viewport: { width: 1280, height: 900 } });
  await pageChecks(browser, "phone", devices["iPhone 13"]);
  await browser.close();
  console.log(`\n${results.length - failures.length}/${results.length} passed`);
  if (failures.length) {
    console.error("FAILURES: " + failures.join(", "));
    process.exit(1);
  }
})().catch((e) => {
  console.error("TUTORIAL TEST ERROR:", e);
  process.exit(1);
});
