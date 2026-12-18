#!/usr/bin/env node
/* Browser/audio acceptance for GL-LANGUAGES-MANDARIN-RELEASE-01.
 * Runs against an isolated loopback copy of the deployed Pilot-12 shell +
 * production account app after the content-only release installer has applied
 * the complete 48-lesson Mandarin edition.
 */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const https = require('https');

const BASE = (process.env.MANDARIN_RELEASE_BASE || 'https://127.0.0.1:9521').replace(/\/$/, '');
const EVIDENCE_DIR = process.env.MANDARIN_RELEASE_EVIDENCE || '/tmp';
const RESULT_FILE = process.env.MANDARIN_RELEASE_RESULT || '';
const BUILD = '20261218-mandarin-release-01';
const OLD_BUILD = '20261216-srs9-pilot-12';
const COURSE = 'yue-for-mandarin-01';
const stamp = Date.now().toString(36).slice(-6);
const user = 'rel' + stamp;
const pass = 'Rel-' + stamp + '!';
const display = 'Release ' + stamp;
let checks = 0;
function ok(cond, msg) {
  if (!cond) throw new Error('ASSERT: ' + msg);
  checks++;
  console.log('PASS:', msg);
}

function rawRequest(method, pathname, headers = {}, body = null) {
  return new Promise((resolve, reject) => {
    const u = new URL(BASE + pathname);
    const h = Object.assign({ Origin: BASE }, headers);
    if (body !== null) h['Content-Length'] = Buffer.byteLength(body);
    const req = https.request({ hostname: u.hostname, port: u.port, path: u.pathname + u.search,
      method, headers: h, rejectUnauthorized: false }, (res) => {
      const chunks = [];
      res.on('data', (d) => chunks.push(d));
      res.on('end', () => {
        const buffer = Buffer.concat(chunks);
        resolve({ status: res.statusCode, headers: res.headers, buffer,
          text: buffer.toString('utf8') });
      });
    });
    req.on('error', reject);
    if (body !== null) req.write(body);
    req.end();
  });
}
async function teacherPost(pathname, form) {
  const body = new URLSearchParams(form).toString();
  const r = await rawRequest('POST', pathname, {
    'X-Glon-Teacher': '1', 'Content-Type': 'application/x-www-form-urlencoded'
  }, body);
  let parsed = r.text;
  try { parsed = r.text ? JSON.parse(r.text) : null; } catch (_) {}
  return { status: r.status, body: parsed, raw: r.text };
}
async function createStudentAndGrant() {
  const h = await teacherPost('/api/teacher/hash', { password: pass });
  assert.equal(h.status, 200, JSON.stringify(h));
  const q = new URLSearchParams({ username: user, display_name: display }).toString();
  const r = await teacherPost('/api/teacher/students?' + q, { salt: h.body.salt, hash: h.body.hash });
  assert.equal(r.status, 201, JSON.stringify(r));
  assert(r.body.class_id > 0, 'default primary English class assigned');
  const g = await teacherPost(`/api/teacher/supplementary?username=${user}&action=grant&course_id=${COURSE}`, {});
  assert.equal(g.status, 201, 'grant Mandarin supplementary: ' + JSON.stringify(g));
  return r.body;
}
function contextOptions(viewport, mobile, serviceWorkers) {
  return {
    ignoreHTTPSErrors: true,
    viewport,
    isMobile: !!mobile,
    hasTouch: !!mobile,
    serviceWorkers,
  };
}
async function waitCloud(page) {
  await page.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 20000 });
}
async function loginOn(page, pathname) {
  await page.goto(BASE + pathname, { waitUntil: 'load' });
  await waitCloud(page);
  const state = await page.evaluate(() => {
    const a = window.Cloud.access();
    return { signedIn: a.signedIn, courseId: a.courseId };
  });
  if (state.signedIn) return;
  await page.locator('#cloud-slot input[autocomplete="username"]').waitFor({ timeout: 15000 });
  await page.locator('#cloud-slot input[autocomplete="username"]').fill(user);
  await page.locator('#cloud-slot input[type="password"]').fill(pass);
  await Promise.all([
    page.waitForNavigation({ waitUntil: 'load' }).catch(() => {}),
    page.locator('#cloud-slot form button').click(),
  ]);
  await waitCloud(page);
  await page.waitForFunction(() => window.Cloud.access().signedIn === true, null, { timeout: 20000 });
  await page.waitForFunction(() => {
    const s = window.Cloud.status ? window.Cloud.status() : '';
    return /Cloud progress loaded|已加载云端进度|Synced|已同步/.test(s);
  }, null, { timeout: 25000 }).catch(() => {});
  await page.waitForTimeout(400);
}
async function openMandarinLesson(page, lessonId, mid, chapter) {
  await page.locator(`[data-main-unit="${mid}"]`).click();
  await page.waitForTimeout(200);
  const block = page.locator(`.chapter-block[data-chapter="${chapter}"]`);
  if (!(await block.evaluate((el) => el.classList.contains('expanded')))) {
    await block.locator('[data-toggle-chapter]').click();
    await page.waitForTimeout(150);
  }
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(900);
  const frame = page.frames().find((f) => f.url().includes('/courses/mandarin/preview.html') && f.url().includes(lessonId));
  assert(frame, 'lesson iframe opened: ' + lessonId);
  await frame.locator('#goals-start').waitFor({ timeout: 15000 });
  return frame;
}
async function cardInfo(frame) {
  return await frame.evaluate(() => {
    const root = document.querySelector('#glon-root');
    if (!root) return { missing: true };
    const q = (s) => { const el = root.querySelector(s); return el ? el.textContent.trim() : ''; };
    return {
      progress: q('.progress'), target: q('.target'), jyutping: q('.jyutping'), text: root.innerText,
      bar: q('.narration-bar'), buttons: [...root.querySelectorAll('button')].map((b) => ({
        text: b.textContent.trim(), ev: b.getAttribute('data-glon-event'),
        nar: b.hasAttribute('data-narration-play'), tgt: b.hasAttribute('data-narration-target')
      })),
      complete: !!root.querySelector('.card.complete'),
    };
  });
}

async function serverSync(page, course) {
  return await page.evaluate(async (course) => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    const r = await fetch('/api/sync?after=&course=' + encodeURIComponent(course), {
      credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': s.csrf || '' }
    });
    return { status: r.status, text: await r.text() };
  }, course);
}

(async () => {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  const result = { base: BASE, user, build: BUILD };
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const pageErrors = [];
  const consoleErrors = [];
  const audioRequests = [];
  const failed = [];
  const badResponses = [];
  let ctxA = null, ctxSW = null;
  try {
    await createStudentAndGrant();
    // ---- Static endpoints served after release install ----
    const curR = await rawRequest('GET', '/courses/mandarin/student/curriculum.json');
    ok(curR.status === 200, 'curriculum HTTP 200');
    const cur = JSON.parse(curR.text);
    ok(cur.course.id === COURSE && cur.mainUnits.length === 2 && cur.units.length === 7,
      'curriculum has 2 main units, 7 chapters, course id preserved');
    ok(cur.units.reduce((n, u) => n + u.lessons.length, 0) === 48,
      'curriculum exposes all 48 lessons');
    ok(cur.mainUnits[0].title.includes('初级') && cur.mainUnits[1].title.includes('中级'),
      'main units distinguish beginner and intermediate');
    ok(cur.units.find((u) => u.id === 'unit-1').lessons.map((l) => l.id).join(',') ===
       'mandarin-01-day-01,mandarin-02-day-01,mandarin-03-day-01,mandarin-04-day-01',
       'four beginner IDs preserved in unit-1');
    const interIds = cur.units.flatMap((u) => u.lessons.map((l) => l.id)).filter((id) => id.startsWith('mandarin-intermediate-'));
    ok(interIds.length === 44, '44 intermediate lesson IDs present');
    const meta = JSON.parse((await rawRequest('GET', '/courses/mandarin/deploy-meta.json')).text);
    ok(meta.build === BUILD && meta.release === 'GL-LANGUAGES-MANDARIN-RELEASE-01' && meta.lessons.length === 48,
      'deploy-meta names release build and 48 lessons');
    const manifest = JSON.parse((await rawRequest('GET', '/courses/mandarin/audio/manifest.json')).text);
    ok(manifest.entries.length === 2531 && manifest.narration.mandarinUniqueClips === 1335 &&
       manifest.narration.cantoneseUniqueClips === 702, 'manifest has 2,531 entries (1,335 Mandarin + shared Cantonese)');
    const scriptMapR = await rawRequest('GET', '/courses/mandarin/script-map.json');
    const rootScriptMapR = await rawRequest('GET', '/script-map.json');
    let scriptMap = null;
    try { scriptMap = JSON.parse(scriptMapR.text); } catch (_) {}
    ok(scriptMapR.status === 200 && rootScriptMapR.status === 200 && scriptMapR.text === rootScriptMapR.text &&
       scriptMap && scriptMap.schema === 'glon-script-map' && Array.isArray(scriptMap.map) && scriptMap.map.length === 30,
      'edition serves complete script-map.json identical to root (no missing map 404)');
    const clipR = await rawRequest('GET', '/courses/mandarin/audio/fsi25c-s-7eb64cceb6.wav');
    ok(clipR.status === 200 && clipR.buffer.length === 217396, 'verified shared clip served from edition audio');
    // Root English build and manifest remain Pilot-12 and free of the edition-only clip.
    ok((await rawRequest('GET', '/version.js')).text.includes(OLD_BUILD), 'root English build remains Pilot-12');
    const rootManifest = JSON.parse((await rawRequest('GET', '/audio/manifest.json')).text);
    ok(rootManifest.entries.length === 3201 && !rootManifest.entries.some((e) => e.resourceId === 'fsi25c-s-7eb64cceb6'),
      'root English audio manifest unchanged (no clip addition)');
    ok((await rawRequest('GET', '/courses/mandarin/audio/fsi25c-s-7eb64cceb6.wav')).status === 200 &&
       (await rawRequest('GET', '/audio/fsi25c-s-7eb64cceb6.wav')).status !== 200,
      'edition-only clip is not visible in English root audio');

    // ---- Desktop: login English primary, preserve progress, open Mandarin ----
    ctxA = await browser.newContext(contextOptions({ width: 1280, height: 900 }, false, 'block'));
    const page = await ctxA.newPage();
    page.on('pageerror', (e) => pageErrors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) consoleErrors.push(m.text().slice(0, 250)); });
    page.on('response', (r) => { if (r.status() >= 400 && !r.url().endsWith('/favicon.ico')) badResponses.push(r.status() + ' ' + r.url()); });
    page.on('request', (r) => { if (/\/courses\/mandarin\/audio\/.*\.(wav|mp3)(\?|$)/.test(r.url())) audioRequests.push(r.url()); });
    page.on('requestfailed', (r) => { const err = (r.failure() && r.failure().errorText) || ''; if (err !== 'net::ERR_ABORTED') failed.push(r.url() + ' ' + err); });
    await loginOn(page, '/student/');
    const engAccess = await page.evaluate(() => window.Cloud.access());
    ok(engAccess.signedIn && engAccess.courseId === 'cantonese-foundations', 'English primary login works');
    const engLesson = 'rel-eng-' + stamp;
    await page.evaluate(async ({ course, lesson }) => {
      const p = Learner.getActive();
      let c = (p.courses || []).find((x) => x.courseId === course);
      if (!c) { c = { courseId: course, enrolled: true, lessonProgress: {} }; p.courses = p.courses || []; p.courses.push(c); }
      c.lessonProgress[lesson] = { started: true, completed: false, lastSlide: 2, best: null, reviewEnrolled: true };
      Learner.saveProfile(p);
      await Cloud.syncNow();
      while (Cloud.pendingCount() > 0) await new Promise((r) => setTimeout(r, 100));
    }, { course: 'cantonese-foundations', lesson: engLesson });
    const engSync = await serverSync(page, 'cantonese-foundations');
    ok(engSync.status === 200 && engSync.text.includes(engLesson),
      'English primary progress synced before Mandarin use: ' + engSync.status + ' ' + engSync.text.slice(0, 120));

    await page.goto(BASE + '/courses/mandarin/student/', { waitUntil: 'load' });
    await waitCloud(page);
    await page.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await page.waitForFunction(() => document.querySelectorAll('[data-lesson-id]').length >= 4, null, { timeout: 15000 });
    ok(await page.locator('header a.tutorial-access[href="tutorial.html"]').count() === 1,
      'production Mandarin header preserves visible tutorial link');
    ok(await page.locator('#eval-link').count() === 0, 'experimental evaluation link not copied into production shell');
    ok(await page.locator('#account-badge').count() === 1 && await page.locator('#cloud-slot').count() === 1,
      'production account shell (badge + cloud slot) preserved');
    const mainUnits = await page.locator('[data-main-unit]').evaluateAll((els) => els.map((e) => e.dataset.mainUnit));
    ok(mainUnits.join(',') === 'main-1,main-2', 'two main units rendered: ' + mainUnits.join(','));
    const beginnerIds = await page.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
    ok(beginnerIds.join(',') === 'mandarin-01-day-01,mandarin-02-day-01,mandarin-03-day-01,mandarin-04-day-01',
      'main-1 lists exactly the four preserved beginner lessons');
    await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-home-beginner.png'), fullPage: true });
    await page.locator('[data-main-unit="main-2"]').click();
    await page.waitForTimeout(250);
    const interCount = await page.locator('[data-lesson-id]').count();
    ok(interCount === 44, 'main-2 lists all 44 intermediate lessons');
    const chapterIds = await page.locator('.chapter-block').evaluateAll((els) => els.map((e) => e.dataset.chapter));
    ok(chapterIds.join(',') === Array.from({ length: 6 }, (_, i) => `unit-fsi-original-${25 + i}`).join(','),
      'six FSI chapter blocks rendered under main-2');
    const homeText = await page.locator('#main-panel').innerText();
    ok(homeText.includes('中级粤语（FSI 第25–30课）') && homeText.includes('中级第一课'), 'intermediate titles rendered in Simplified Chinese');
    await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-home-intermediate.png'), fullPage: true });

    // New converted lesson (44 cards) opens in the production shell.
    const frame = await openMandarinLesson(page, 'mandarin-intermediate-26-day-01', 'main-2', 'unit-fsi-original-26');
    const goals = await frame.locator('#goals-screen').innerText();
    ok(goals.includes('会话目标') && goals.includes('语法目标') && goals.includes('开始'),
      'new intermediate lesson goals localized in production shell');
    for (const en of ['Conversational Goals', 'Grammar Goals', 'Start']) ok(!goals.includes(en), 'goals no English: ' + en);
    await frame.locator('#goals-start').click();
    await page.waitForTimeout(800);
    let info = await cardInfo(frame);
    ok(!info.missing && info.progress === '卡片 1 / 44', 'new intermediate lesson starts at card 1/44: ' + info.progress);
    await frame.evaluate(() => {
      const b = document.querySelector('#glon-root [data-glon-event="next"]');
      if (b) b.click();
    });
    await page.waitForTimeout(400);
    info = await cardInfo(frame);
    ok(info.target && /[\u3400-\u9fff]/.test(info.target), 'new intermediate card renders target expression: ' + info.target);
    ok(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), 'Mandarin narration bar rendered');
    const playBtn = frame.locator('#glon-root [data-narration-play]');
    if (await playBtn.count()) await playBtn.click();
    await page.waitForTimeout(500);
    const tgtBtn = frame.locator('#glon-root [data-narration-target]');
    if (await tgtBtn.count()) await tgtBtn.click();
    await page.waitForTimeout(500);
    const narReqs = audioRequests.filter((u) => /\/audio\/nar-zh-[0-9a-f]{10}\.mp3/.test(u));
    const cantoReqs = audioRequests.filter((u) => /\/audio\/(?:fsi|word|canto)[^/]*\.(?:wav|mp3)/.test(u));
    ok(narReqs.length >= 1, 'new lesson requests Mandarin narration MP3: ' + narReqs.length);
    ok(cantoReqs.length >= 1, 'new lesson requests shared Cantonese target audio: ' + cantoReqs.length);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-intermediate-card2.png'), fullPage: true });
    await frame.locator('#exit-btn').click().catch(() => {});
    await page.waitForFunction(() => document.getElementById('lesson-stage').classList.contains('hidden'), null, { timeout: 8000 }).catch(() => {});
    await page.waitForTimeout(300);
    // The real lesson UI wrote Mandarin progress locally; sync it and verify
    // it lands in the Mandarin course row while English remains untouched.
    await page.evaluate(async () => {
      await Cloud.syncNow();
      while (Cloud.pendingCount() > 0) await new Promise((r) => setTimeout(r, 100));
    });
    await page.waitForTimeout(300);
    const mandSync = await serverSync(page, COURSE);
    const engSync2 = await serverSync(page, 'cantonese-foundations');
    ok(mandSync.status === 200 && mandSync.text.includes('mandarin-intermediate-26-day-01'),
      'intermediate lesson progress syncs under yue-for-mandarin-01: ' + mandSync.status);
    ok(engSync2.status === 200 && engSync2.text.includes(engLesson),
      'English progress is preserved alongside Mandarin progress: ' + engSync2.status);
    // Preserved beginner lesson opens with 40 cards and its original build-independent content.
    const beginnerFrame = await openMandarinLesson(page, 'mandarin-01-day-01', 'main-1', 'unit-1');
    await beginnerFrame.locator('#goals-start').click();
    await page.waitForTimeout(400);
    const binfo = await cardInfo(beginnerFrame);
    ok(!binfo.missing && binfo.progress === '卡片 1 / 40', 'preserved beginner lesson still has 40 cards: ' + binfo.progress);
    await beginnerFrame.locator('#exit-btn').click().catch(() => {});
    await page.waitForTimeout(200);

    // ---- Mobile 390x844 ----
    const ctxM = await browser.newContext(contextOptions({ width: 390, height: 844 }, true, 'block'));
    const pm = await ctxM.newPage();
    pm.on('pageerror', (e) => pageErrors.push('M ' + e.message));
    pm.on('response', (r) => { if (r.status() >= 400 && !r.url().endsWith('/favicon.ico')) badResponses.push(r.status() + ' ' + r.url()); });
    await loginOn(pm, '/courses/mandarin/student/');
    await pm.waitForFunction(() => document.querySelectorAll('[data-main-unit]').length === 2, null, { timeout: 15000 });
    ok(await pm.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile Mandarin home no horizontal overflow');
    await pm.locator('[data-main-unit="main-2"]').click();
    await pm.waitForTimeout(200);
    ok(await pm.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile intermediate home no horizontal overflow');
    await pm.screenshot({ path: path.join(EVIDENCE_DIR, 'mobile-home-intermediate.png'), fullPage: true });
    await ctxM.close();

    // ---- Service worker: new cache version, old edition cache cleanup, offline assets ----
    ctxSW = await browser.newContext(contextOptions({ width: 1280, height: 900 }, false, 'allow'));
    const psw = await ctxSW.newPage();
    psw.on('pageerror', (e) => pageErrors.push('SW ' + e.message));
    psw.on('response', (r) => { if (r.status() >= 400 && !r.url().endsWith('/favicon.ico')) badResponses.push(r.status() + ' ' + r.url()); });
    psw.on('request', (r) => { if (/\/courses\/mandarin\/audio\/.*\.(wav|mp3)(\?|$)/.test(r.url())) audioRequests.push(r.url()); });
    await psw.goto(BASE + '/courses/mandarin/student/', { waitUntil: 'load' });
    await waitCloud(psw);
    await loginOn(psw, '/courses/mandarin/student/');
    await psw.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await psw.evaluate(async () => { if ('serviceWorker' in navigator) await navigator.serviceWorker.ready; });
    // Simulate an old cached edition and re-register so activate cleans only the Mandarin path cache.
    await psw.evaluate(async () => {
      const regs = await navigator.serviceWorker.getRegistrations();
      for (const r of regs) if (r.scope.endsWith('/courses/mandarin/')) await r.unregister();
      const old = await caches.open('glon-path-courses_mandarin-20261216-srs9-pilot-12');
      await old.put('/courses/mandarin/old-marker', new Response('old'));
      const rootCache = await caches.open('glon-static-20261216-srs9-pilot-12-keep');
      await rootCache.put('/root-marker', new Response('root'));
    });
    await psw.reload({ waitUntil: 'load' });
    await waitCloud(psw);
    await psw.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 15000 });
    await psw.waitForFunction(() => window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    await psw.waitForTimeout(700);
    let sw = await psw.evaluate(async () => {
      const regs = await navigator.serviceWorker.getRegistrations();
      const keys = await caches.keys();
      const scope = regs.find((r) => r.scope.endsWith('/courses/mandarin/'));
      return {
        mandarinScope: scope ? scope.scope : '',
        controller: navigator.serviceWorker.controller ? navigator.serviceWorker.controller.scriptURL : '',
        keys,
        mandarinCaches: keys.filter((k) => k.startsWith('glon-path-courses_mandarin-')),
      };
    });
    ok(sw.mandarinScope.endsWith('/courses/mandarin/') && sw.controller.endsWith('/courses/mandarin/sw.js'),
      'Mandarin path-scoped service worker controls the edition');
    ok(sw.mandarinCaches.length === 1 && sw.mandarinCaches[0] === 'glon-path-courses_mandarin-' + BUILD,
      'new Mandarin build cache active: ' + JSON.stringify(sw.mandarinCaches));
    ok(!sw.keys.includes('glon-path-courses_mandarin-' + OLD_BUILD), 'old Mandarin build cache removed');
    ok(sw.keys.includes('glon-static-20261216-srs9-pilot-12-keep'), 'root/other cache namespace untouched');
    // Open intermediate lesson through SW and load narration + shared + edition-only clip.
    const fsw = await openMandarinLesson(psw, 'mandarin-intermediate-25-day-01', 'main-2', 'unit-fsi-original-25');
    await fsw.locator('#goals-start').click();
    await psw.waitForTimeout(800);
    await fsw.evaluate(() => {
      const b = document.querySelector('#glon-root [data-glon-event="next"]');
      if (b) b.click();
    });
    await psw.waitForTimeout(600);
    await psw.evaluate(async () => {
      for (const u of ['../audio/fsi25c-s-7eb64cceb6.wav', '../audio/word-zoi3-gin3.wav']) {
        const r = await fetch(u);
        if (!r.ok) throw new Error('preload ' + u + ' ' + r.status);
        await r.arrayBuffer();
      }
    });
    await psw.waitForTimeout(500);
    await psw.evaluate(async () => { await navigator.serviceWorker.ready; });
    const cached = await psw.evaluate(async () => {
      const name = 'glon-path-courses_mandarin-' + '20261218-mandarin-release-01';
      const c = await caches.open(name);
      const keys = (await c.keys()).map((r) => r.url);
      return {
        count: keys.length,
        lexicon: keys.find((u) => /\/lexicon\.json\?v=20261218-mandarin-release-01$/.test(u)) || '',
        manifest: keys.find((u) => /\/audio\/manifest\.json$/.test(u)) || '',
        narration: keys.find((u) => /\/audio\/nar-zh-[0-9a-f]{10}\.mp3/.test(u)) || '',
        shared: keys.find((u) => /\/audio\/word-zoi3-gin3\.wav/.test(u)) || '',
        clip: keys.find((u) => /\/audio\/fsi25c-s-7eb64cceb6\.wav/.test(u)) || '',
      };
    });
    ok(cached.lexicon && cached.manifest, 'new manifest/lexicon cached under new build URLs: ' + JSON.stringify(cached));
    ok(cached.narration && cached.shared && cached.clip, 'new narration, shared Cantonese and edition-only clip cached');
    await ctxSW.setOffline(true);
    const offline = await psw.evaluate(async (urls) => {
      const out = {};
      for (const [k, u] of Object.entries(urls)) {
        const r = await fetch(u);
        const b = await r.arrayBuffer();
        out[k] = { status: r.status, bytes: b.byteLength };
      }
      return out;
    }, { lexicon: cached.lexicon, manifest: cached.manifest, narration: cached.narration, shared: cached.shared, clip: cached.clip });
    await ctxSW.setOffline(false);
    ok(Object.values(offline).every((x) => x.status === 200 && x.bytes > 100),
      'new build assets replay offline: ' + JSON.stringify(offline));

    ok(pageErrors.length === 0, 'no page errors: ' + pageErrors.join(' | '));
    ok(consoleErrors.length === 0, 'no console errors: ' + consoleErrors.join(' | '));
    ok(failed.length === 0, 'no failed requests: ' + failed.join(' | '));
    ok(badResponses.length === 0, 'no unexpected HTTP errors (including script-map/lesson resources): ' + badResponses.join(' | '));
    result.checks = checks;
    result.serviceWorker = sw;
    result.audioRequests = { narration: audioRequests.filter((u) => /nar-zh-/.test(u)).length,
      cantonese: audioRequests.filter((u) => /(?:fsi|word|canto)/.test(u)).length };
    result.cached = cached;
    result.offline = offline;
    result.pageErrors = pageErrors;
    result.consoleErrors = consoleErrors;
    result.badResponses = badResponses;
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
    console.log('MANDARIN_RELEASE_BROWSER_OK checks=' + checks);
  } finally {
    if (ctxA) await ctxA.close();
    if (ctxSW) await ctxSW.close();
    await browser.close();
  }
})().catch((e) => { console.error('MANDARIN_RELEASE_BROWSER_FAILED', e && e.stack || e); process.exit(1); });
