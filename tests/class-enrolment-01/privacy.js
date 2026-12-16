#!/usr/bin/env node
/* P1-P7 shared-device privacy regression for GL-LANGUAGES-CLASS-ENROLMENT-01.
 * Adapted from docs/design/shared-device-privacy-01/tests with dynamic account
 * ids so it can run against the isolated class-enrolment preview. */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const https = require('https');

const BASE = (process.env.CLASS_PREVIEW_BASE || 'https://127.0.0.1:9499').replace(/\/$/, '');
const TEACHER_FILE = process.env.CLASS_PREVIEW_TEACHER_FILE || '/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt';
const teacherPw = fs.readFileSync(TEACHER_FILE, 'utf8').trim();
const stamp = Date.now().toString(36).slice(-6);
let checks = 0;
const ok = (cond, msg) => { if (!cond) throw new Error('ASSERT: ' + msg); checks++; console.log('PASS:', msg); };

function rawTeacher(method, path, form) {
  return new Promise((resolve, reject) => {
    const u = new URL(BASE + path);
    const h = { Authorization: 'Basic ' + Buffer.from('teacher:' + teacherPw).toString('base64'), Origin: BASE };
    let body = null;
    if (form !== undefined && form !== null) {
      body = typeof form === 'string' ? form : new URLSearchParams(form).toString();
      h['Content-Type'] = 'application/x-www-form-urlencoded';
      h['Content-Length'] = Buffer.byteLength(body);
    }
    const req = https.request({ hostname: u.hostname, port: u.port, path: u.pathname + u.search, method, headers: h, rejectUnauthorized: false }, (res) => {
      let raw = '';
      res.on('data', (d) => { raw += d; });
      res.on('end', () => {
        let parsed = raw;
        try { parsed = raw ? JSON.parse(raw) : null; } catch (_) {}
        resolve({ status: res.statusCode, body: parsed, raw });
      });
    });
    req.on('error', reject);
    if (body !== null) req.write(body);
    req.end();
  });
}

async function createStudent(username, display, password) {
  const h = await rawTeacher('POST', '/api/teacher/hash', new URLSearchParams({ password }));
  assert.equal(h.status, 200, JSON.stringify(h));
  const r = await rawTeacher('POST', '/api/teacher/students?' + new URLSearchParams({ username, display_name: display }),
    new URLSearchParams({ salt: h.body.salt, hash: h.body.hash }));
  assert.equal(r.status, 201, JSON.stringify(r));
  return r.body;
}
async function disableStudent(username) {
  try { await rawTeacher('POST', '/api/teacher/manage?' + new URLSearchParams({ username, action: 'disable' }), ''); } catch (_) {}
}

function ctxOptions(extra = {}) {
  return Object.assign({
    ignoreHTTPSErrors: true,
    httpCredentials: { username: 'canto', password: 'test' },
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true
  }, extra);
}

async function login(page, user, password, wait = true) {
  await page.waitForSelector('#cloud-slot input[placeholder="Username"]', { timeout: 20000 });
  await page.locator('#cloud-slot input[placeholder="Username"]').fill(user);
  await page.locator('#cloud-slot input[placeholder="Password"]').fill(password);
  await Promise.all([
    page.waitForNavigation({ waitUntil: 'load' }).catch(() => {}),
    page.getByRole('button', { name: 'Sign in' }).click()
  ]);
  await page.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 20000 });
  if (wait) await page.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
  await page.waitForTimeout(800);
}

async function state(page) {
  return await page.evaluate(() => {
    const s = window.__glonState ? window.__glonState() : null;
    return {
      hasState: !!s,
      current: s && s.current ? s.current.name : null,
      currentId: s && s.current ? s.current.id : null,
      locked: !!document.querySelector('.locked-note'),
      units: document.querySelectorAll('#unit-list li').length,
      due: document.querySelector('#due-count') ? document.querySelector('#due-count').innerText : '',
      body: document.body.innerText,
      cloud: document.querySelector('#cloud-slot') ? document.querySelector('#cloud-slot').innerText : ''
    };
  });
}

async function seedProgress(page, course, lesson, slide, completed) {
  const out = await page.evaluate(async ({ course, lesson, slide, completed }) => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    const state = {
      prefs: { dailyNew: 10 },
      items: { [lesson + ':vocab:v1:0']: { reading: { interval: 1, ease100: 250, reps: 1, due: 1790000000, lapses: 0, history: [{ ts: 1790000000, rating: 3 }] } } },
      history: [{ ts: 1790000000, itemKey: lesson + ':vocab:v1', modality: 'reading', rating: 3, interval: 1, due: 1790000000 }],
      lesson: { best: 'A', reviewEnrolled: true }
    };
    const q = new URLSearchParams({ lesson, course, started: 1, completed, slide, version: 0 });
    const r = await fetch('/api/lesson?' + q, {
      method: 'PUT', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf || '' }, body: JSON.stringify(state)
    });
    return { status: r.status, text: await r.text(), id: s.student && s.student.id };
  }, { course, lesson, slide, completed });
  assert.equal(out.status, 200, JSON.stringify(out));
  await page.evaluate(() => Cloud.syncNow());
  await page.waitForTimeout(500);
  return out;
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const users = {};
  try {
    const userA = 'pra' + stamp, userB = 'prb' + stamp;
    const pass = 'Priv-' + stamp + '!';
    users.a = userA; users.b = userB;
    const a = await createStudent(userA, 'P12 A ' + stamp, pass);
    const b = await createStudent(userB, 'P12 B ' + stamp, pass);
    const lessonA = 'priv-a-' + stamp, lessonB = 'priv-b-' + stamp;

    // ---------- P1 signed-out hiding (fresh + after sign-out, phone) ----------
    const ctx = await browser.newContext(ctxOptions());
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', (e) => errs.push(e.message));
    await page.goto(BASE + '/student/', { waitUntil: 'load' });
    await page.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await page.waitForFunction(() => document.querySelector('.locked-note') && window.Cloud && !window.Cloud.access().signedIn, null, { timeout: 15000 });
    await page.waitForTimeout(500);
    let s = await state(page);
    ok(s.locked && s.body.includes('Sign in to study') && !s.body.includes('P12 A ' + stamp), 'P1 fresh signed-out view is locked and shows no student name');
    await login(page, userA, pass);
    await seedProgress(page, 'cantonese-foundations', lessonA, 5, 1);
    await page.reload({ waitUntil: 'load' });
    await page.waitForFunction(() => window.Cloud && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    await page.waitForTimeout(600);
    s = await state(page);
    ok(!s.locked && s.body.includes('P12 A ' + stamp), 'P1 signed in shows own account');
    await page.getByRole('button', { name: 'Sign out' }).click();
    await page.waitForFunction(() => window.Cloud && !window.Cloud.access().signedIn, null, { timeout: 15000 });
    await page.waitForTimeout(300);
    s = await state(page);
    ok(s.locked && !s.body.includes('P12 A ' + stamp) && !s.body.includes(lessonA), 'P1 sign-out locks view and hides name/progress on phone viewport');
    ok(s.units === 0, 'P1 signed-out unit list hidden');

    // ---------- P2 A -> B -> A isolation on one browser profile ----------
    await login(page, userA, pass);
    await page.waitForTimeout(500);
    // Seed B progress from a separate temporary context so P2 sees distinct progress.
    const ctxSeedB = await browser.newContext(ctxOptions());
    const pSeedB = await ctxSeedB.newPage();
    const seedBErrs = [];
    pSeedB.on('pageerror', (e) => seedBErrs.push('PAGEERR ' + e.message));
    pSeedB.on('console', (m) => { if (m.type() === 'error') seedBErrs.push('CONSOLE ' + m.text().slice(0, 200)); });
    await pSeedB.goto(BASE + '/student/', { waitUntil: 'load' });
    await pSeedB.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await pSeedB.waitForSelector('#cloud-slot input[placeholder="Username"]', { timeout: 20000 });
    await login(pSeedB, userB, pass);
    await seedProgress(pSeedB, 'cantonese-foundations', lessonB, 2, 0);
    await ctxSeedB.close();

    s = await state(page);
    ok(s.currentId && s.currentId.indexOf('learner-') === 0, 'P2 A has account-scoped local profile: ' + s.currentId);
    const aId = s.currentId;
    await page.getByRole('button', { name: 'Sign out' }).click();
    await page.waitForFunction(() => window.Cloud && !window.Cloud.access().signedIn, null, { timeout: 15000 });
    await login(page, userB, pass);
    s = await state(page);
    const localInfoB = await page.evaluate(({ aSid, bSid }) => {
      const keys = Object.keys(localStorage).filter((k) => k.startsWith('glon-l3-profiles-v1'));
      return {
        keys,
        scopedA: JSON.parse(localStorage.getItem('glon-l3-profiles-v1:' + aSid) || 'null'),
        scopedB: JSON.parse(localStorage.getItem('glon-l3-profiles-v1:' + bSid) || 'null'),
        activeA: localStorage.getItem('glon-l3-active-v1:' + aSid),
        activeB: localStorage.getItem('glon-l3-active-v1:' + bSid)
      };
    }, { aSid: a.id, bSid: b.id });
    ok(!s.locked && s.body.includes('P12 B ' + stamp) && !s.body.includes('P12 A ' + stamp), 'P2 B sees own account only, no A data');
    ok(s.currentId !== aId && localInfoB.scopedA && localInfoB.scopedB && Array.isArray(localInfoB.scopedA) && Array.isArray(localInfoB.scopedB),
      'P2 separate account-scoped profile keys for A and B');
    ok(!s.body.includes(lessonA), 'P2 A lesson not visible to B');
    await page.getByRole('button', { name: 'Sign out' }).click();
    await page.waitForFunction(() => window.Cloud && !window.Cloud.access().signedIn, null, { timeout: 15000 });
    await login(page, userA, pass);
    s = await state(page);
    const aSync = await page.evaluate(async (lesson) => {
      const ses = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
      const r = await fetch('/api/sync?after=&course=cantonese-foundations', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': ses.csrf || '' } });
      return { status: r.status, text: await r.text() };
    }, lessonA);
    ok(s.body.includes('P12 A ' + stamp) && !s.body.includes('P12 B ' + stamp) && aSync.status === 200 && aSync.text.includes(lessonA),
      'P2 A returns to own account/profile and server progress restores');
    await ctx.close();

    // ---------- P3 stale tab on account switch; P4 stale-tab server fence ----------
    const ctxTabs = await browser.newContext(ctxOptions({ viewport: { width: 1280, height: 900 }, isMobile: false, hasTouch: false }));
    const p1 = await ctxTabs.newPage();
    const p1errs = [];
    p1.on('pageerror', (e) => p1errs.push(e.message));
    await p1.goto(BASE + '/student/', { waitUntil: 'load' });
    await p1.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await login(p1, userA, pass);
    const aSess = await p1.evaluate(async () => (await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json())));
    // Queue a local pending row on tab 1 and hold uploads.
    await p1.route('**/api/lesson**', (route) => route.abort());
    const pendingLesson = 'priv-pending-' + stamp;
    const queued = await p1.evaluate((lesson) => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'cantonese-foundations') || { courseId: 'cantonese-foundations', enrolled: true, lessonProgress: {} };
      if (!p.courses.some((x) => x.courseId === 'cantonese-foundations')) p.courses.push(c);
      c.lessonProgress = c.lessonProgress || {};
      c.lessonProgress[lesson] = { started: true, completed: false, lastSlide: 6, best: null, reviewEnrolled: false };
      Learner.saveProfile(p);
      return { keys: Cloud.pendingKeys(), id: Cloud.access().id };
    }, pendingLesson);
    ok(queued.keys.some((k) => k.endsWith('\u0000' + pendingLesson)), 'P3 tab 1 queued local pending row');
    const p2 = await ctxTabs.newPage();
    await p2.route('**/api/lesson*', (route) => route.abort());
    await p2.goto(BASE + '/student/', { waitUntil: 'load' });
    await p2.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await p2.waitForTimeout(500);
    // Tab 2 starts signed in as A; sign out then sign in B.
    const outBtn2 = p2.getByRole('button', { name: 'Sign out' });
    if (await outBtn2.count()) { await outBtn2.click(); await p2.waitForTimeout(300); }
    await login(p2, userB, pass);
    await p1.waitForTimeout(1000);
    let p1State = await state(p1);
    ok(p1State.locked && !p1State.body.includes('P12 A ' + stamp), 'P3 stale tab 1 locks on account switch and hides A name');
    const pendingStored = await p1.evaluate((id) => localStorage.getItem('glon-cloud-pending-v1:' + id), a.id);
    ok(pendingStored && pendingStored.includes(pendingLesson), 'P3 A pending row kept after account switch');
    // P4 stale tab server fence: old A CSRF with B cookie and missing CSRF both 403.
    const fence = await p1.evaluate(async ({ csrf }) => {
      const r1 = await fetch('/api/sync?after=&course=cantonese-foundations&history=auto', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': csrf } });
      const r2 = await fetch('/api/sync?after=&course=cantonese-foundations&history=auto', { credentials: 'same-origin', cache: 'no-store' });
      return { stale: r1.status, staleBody: await r1.text(), missing: r2.status, missingBody: await r2.text() };
    }, { csrf: aSess.csrf });
    ok(fence.stale === 403 && fence.missing === 403, 'P4 stale A CSRF and missing CSRF under B cookie return 403: ' + JSON.stringify(fence));
    // Return to A on tab 1: pending row uploads after unblocking.
    await p1.unroute('**/api/lesson**');
    const outBtn1 = p1.getByRole('button', { name: 'Sign out' });
    if (await outBtn1.count()) { await outBtn1.click(); await p1.waitForTimeout(400); }
    await login(p1, userA, pass);
    await p1.waitForFunction((lesson) => Cloud.pendingKeys().every((k) => !k.endsWith('\u0000' + lesson)), pendingLesson, { timeout: 20000 }).catch(() => {});
    await p1.waitForTimeout(1200);
    const p1Sync = await p1.evaluate(async () => {
      const ses = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
      const r = await fetch('/api/sync?after=&course=cantonese-foundations', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': ses.csrf || '' } });
      return { status: r.status, text: await r.text() };
    });
    ok(p1Sync.status === 200 && p1Sync.text.includes(pendingLesson), 'P3 A pending row uploads and appears after signing back in');
    await p2.waitForTimeout(800);
    const p2State = await state(p2);
    ok(p2State.locked && !p2State.body.includes('P12 A ' + stamp), 'P3/P4 tab 2 locks when A signs back in and shows no A data');
    await ctxTabs.close();

    // ---------- P5 legacy migration + poisoned binding ----------
    const ctxMig = await browser.newContext(ctxOptions());
    const pm = await ctxMig.newPage();
    await pm.goto(BASE + '/version.js');
    await pm.evaluate(({ aId, bId }) => {
      const legacy = [
        { id: 'learner-legacyA', name: 'Legacy A', courses: [{ courseId: 'cantonese-foundations', enrolled: true, lessonProgress: { 'legacy-marker': { started: true, completed: false, lastSlide: 2 } } }], items: {}, history: [], prefs: {} },
        { id: 'learner-guest', name: 'Guest', courses: [], items: {}, history: [], prefs: {} }
      ];
      localStorage.setItem('glon-l3-profiles-v1', JSON.stringify(legacy));
      localStorage.setItem('glon-l3-active-v1', 'learner-legacyA');
      localStorage.setItem('glon-cloud-profile-v1:' + aId, 'learner-legacyA');
      localStorage.setItem('glon-cloud-profile-v1:' + bId, 'learner-legacyA');
      localStorage.removeItem('glon-l3-storage-v2');
      localStorage.removeItem('glon-cloud-session-v1');
      localStorage.removeItem('glon-last-account-v1');
    }, { aId: a.id, bId: b.id });
    await pm.goto(BASE + '/student/', { waitUntil: 'load' });
    await pm.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await pm.waitForTimeout(600);
    const keysAfterMig = await pm.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith('glon-l3-profiles-v1')));
    ok(!keysAfterMig.includes('glon-l3-profiles-v1'), 'P5 legacy global profile key split/removed only after target writes');
    ok(keysAfterMig.includes('glon-l3-profiles-v1:guest'), 'P5 guest scope preserved: ' + JSON.stringify(keysAfterMig));
    await login(pm, userA, pass);
    const migA = await pm.evaluate(() => {
      const s = window.__glonState();
      return { id: s.current && s.current.id, name: s.current && s.current.name, marker: s.current && s.current.courses[0] && s.current.courses[0].lessonProgress['legacy-marker'] || null };
    });
    ok(migA.marker && migA.marker.lastSlide === 2, 'P5 A receives legacy profile marker: ' + JSON.stringify(migA));
    await pm.getByRole('button', { name: 'Sign out' }).click();
    await pm.waitForTimeout(400);
    await login(pm, userB, pass);
    const migB = await pm.evaluate(() => {
      const s = window.__glonState();
      return { id: s.current && s.current.id, marker: s.current && s.current.courses[0] && s.current.courses[0].lessonProgress['legacy-marker'] || null,
        profilesA: JSON.parse(localStorage.getItem('glon-l3-profiles-v1:' + (window.Cloud.access().id)) || '[]').map((p) => p.id) };
    });
    ok(migB.id !== 'learner-legacyA' && !migB.marker, 'P5 poisoned B binding gets fresh profile, not A legacy data');
    await ctxMig.close();

    // ---------- P6 offline reauthentication + offline sync ----------
    const ctxOff = await browser.newContext(ctxOptions({ serviceWorkers: 'allow' }));
    let po = await ctxOff.newPage();
    await po.goto(BASE + '/student/', { waitUntil: 'load' });
    await po.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await login(po, userA, pass);
    await po.evaluate(async () => {
      if (!('serviceWorker' in navigator)) return;
      await navigator.serviceWorker.ready;
      if (!navigator.serviceWorker.controller) {
        await new Promise((resolve) => {
          navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true });
          setTimeout(resolve, 4000);
        });
      }
    });
    const offRecord = await po.evaluate(() => ({
      auth: !!localStorage.getItem('glon-offline-auth-v1:' + Cloud.access().id),
      last: JSON.parse(localStorage.getItem('glon-last-account-v1') || 'null')
    }));
    ok(offRecord.auth && offRecord.last && offRecord.last.enrolment && offRecord.last.enrolment.courseId === 'cantonese-foundations',
      'P6 online sign-in stores verifier and enrolment context: ' + JSON.stringify(offRecord));
    await po.close();
    await ctxOff.setOffline(true);
    po = await ctxOff.newPage();
    await po.goto(BASE + '/student/', { waitUntil: 'domcontentloaded' });
    await po.waitForTimeout(2200);
    const lockedOff = await state(po);
    ok(lockedOff.locked && !lockedOff.body.includes('P12 A ' + stamp) && lockedOff.current === null,
      'P6 offline locked view hides name/progress and shows unlock form: ' + lockedOff.cloud.slice(0, 100));
    await po.locator('#cloud-slot input[placeholder="Password"]').fill('wrong-password');
    await po.getByRole('button', { name: 'Unlock' }).click();
    await po.waitForTimeout(700);
    ok((await po.locator('#cloud-slot .cloud-status').innerText()).includes('Password not recognised'), 'P6 wrong offline password refused');
    await po.locator('#cloud-slot input[placeholder="Password"]').fill(pass);
    await po.getByRole('button', { name: 'Unlock' }).click();
    await po.waitForFunction(() => window.Cloud && window.Cloud.access().signedIn === true, null, { timeout: 15000 });
    await po.waitForTimeout(700);
    const unlocked = await state(po);
    ok(!unlocked.locked && unlocked.body.includes('P12 A ' + stamp), 'P6 correct offline password unlocks own profile');
    const offlineLesson = 'priv-offline-' + stamp;
    await po.evaluate((lesson) => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'cantonese-foundations') || { courseId: 'cantonese-foundations', enrolled: true, lessonProgress: {} };
      if (!p.courses.some((x) => x.courseId === 'cantonese-foundations')) p.courses.push(c);
      c.lessonProgress = c.lessonProgress || {};
      c.lessonProgress[lesson] = { started: true, completed: false, lastSlide: 4, best: null, reviewEnrolled: false };
      Learner.saveProfile(p);
    }, offlineLesson);
    await po.waitForTimeout(500);
    ok((await po.evaluate((id) => (localStorage.getItem('glon-cloud-pending-v1:' + id) || ''), a.id)).includes(offlineLesson),
      'P6 offline progress queued under originating account');
    await ctxOff.setOffline(false);
    await po.getByRole('button', { name: 'Sync' }).click();
    let offSync = { status: 0, text: '' };
    for (let i = 0; i < 40; i++) {
      await po.waitForTimeout(500);
      offSync = await po.evaluate(async () => {
        const ses = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
        const r = await fetch('/api/sync?after=&course=cantonese-foundations', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': ses.csrf || '' } });
        return { status: r.status, text: await r.text() };
      });
      if (offSync.status === 200 && offSync.text.includes(offlineLesson)) break;
    }
    ok(offSync.status === 200 && offSync.text.includes(offlineLesson), 'P6 offline progress syncs after reconnect');
    await ctxOff.close();

    // ---------- P7 back/forward cache after sign-out ----------
    const ctxBf = await browser.newContext(ctxOptions({ viewport: { width: 1280, height: 900 }, isMobile: false, hasTouch: false }));
    const pb = await ctxBf.newPage();
    await pb.goto(BASE + '/student/', { waitUntil: 'load' });
    await pb.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await login(pb, userA, pass);
    await pb.goto(BASE + '/student/tutorial.html', { waitUntil: 'load' });
    // Sign different account / sign out in another tab in same context.
    const pb2 = await ctxBf.newPage();
    await pb2.goto(BASE + '/student/', { waitUntil: 'load' });
    await pb2.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 15000 });
    await pb2.waitForSelector('#cloud-ui button:has-text("Sign out")', { timeout: 20000 });
    await pb2.click('#cloud-ui button:has-text("Sign out")');
    await pb2.waitForFunction(() => window.Cloud && window.Cloud.access && !window.Cloud.access().signedIn, null, { timeout: 15000 });
    await pb2.waitForTimeout(500);
    await pb.goBack({ waitUntil: 'load' }).catch(() => {});
    await pb.waitForTimeout(1200);
    const restored = await state(pb);
    const navType = await pb.evaluate(() => { try { return performance.getEntriesByType('navigation')[0].navigationType || performance.getEntriesByType('navigation')[0].type; } catch (_) { return ''; } });
    ok((restored.locked || restored.body.includes('Sign in to study')) && !restored.body.includes('P12 A ' + stamp),
      'P7 back/forward restore after sign-out is locked and shows no A name (nav=' + navType + ' locked=' + restored.locked + ' body=' + restored.body.slice(0, 120).replace(/\n/g, '|') + ')');
    await ctxBf.close();

    for (const u of Object.values(users)) await disableStudent(u);
    console.log('CLASS_ENROLMENT_PRIVACY_OK checks=' + checks);
  } finally {
    for (const u of Object.values(users)) await disableStudent(u);
    await browser.close();
  }
})().catch((e) => { console.error('CLASS_ENROLMENT_PRIVACY_FAILED', e && e.stack || e); process.exit(1); });
