#!/usr/bin/env node
/* Isolated-preview browser acceptance for CLASS-ENROLMENT-01A supplementary access. */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const https = require('https');

const BASE = (process.env.CLASS_PREVIEW_BASE || 'https://127.0.0.1:9499').replace(/\/$/, '');
const TEACHER_FILE = process.env.CLASS_PREVIEW_TEACHER_FILE || '/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt';
const teacherPw = fs.readFileSync(TEACHER_FILE, 'utf8').trim();
const stamp = Date.now().toString(36).slice(-6);
const user = 'supui' + stamp;
const pass = 'SupUI-' + stamp + '!';
const display = 'Sup UI ' + stamp;
let checks = 0;
function ok(cond, msg) { if (!cond) throw new Error('ASSERT: ' + msg); checks++; console.log('PASS:', msg); }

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
async function createStudent() {
  const h = await rawTeacher('POST', '/api/teacher/hash', new URLSearchParams({ password: pass }));
  assert.equal(h.status, 200, JSON.stringify(h));
  const r = await rawTeacher('POST', '/api/teacher/students?' + new URLSearchParams({ username: user, display_name: display }),
    new URLSearchParams({ salt: h.body.salt, hash: h.body.hash }));
  assert.equal(r.status, 201, JSON.stringify(r));
  return r.body;
}
async function disableStudent() {
  try {
    await rawTeacher('POST', '/api/teacher/enrolments?' + new URLSearchParams({ username: user, action: 'end' }), '');
    await rawTeacher('POST', '/api/teacher/supplementary?' + new URLSearchParams({ username: user, action: 'revoke', course_id: 'yue-for-mandarin-01' }), '');
  } catch (_) {}
  try { await rawTeacher('POST', '/api/teacher/manage?' + new URLSearchParams({ username: user, action: 'disable' }), ''); } catch (_) {}
}
function studentContext(browser, extra = {}) {
  return browser.newContext(Object.assign({
    ignoreHTTPSErrors: true,
    viewport: { width: 1280, height: 900 },
    httpCredentials: { username: 'canto', password: 'test' },
    serviceWorkers: 'block'
  }, extra));
}
async function login(page) {
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForSelector('#cloud-slot input[placeholder="Username"]', { timeout: 20000 });
  await page.fill('#cloud-slot input[placeholder="Username"]', user);
  await page.fill('#cloud-slot input[placeholder="Password"]', pass);
  await Promise.all([
    page.waitForNavigation({ waitUntil: 'load' }).catch(() => {}),
    page.click('#cloud-slot button:has-text("Sign in")')
  ]);
  await page.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
  await page.waitForTimeout(600);
}
async function addLocalLesson(page, course, lesson, slide) {
  return await page.evaluate(({ course, lesson, slide }) => {
    const p = Learner.getActive();
    let c = (p.courses || []).find((x) => x.courseId === course);
    if (!c) { c = { courseId: course, enrolled: true, lessonProgress: {} }; p.courses = p.courses || []; p.courses.push(c); }
    if (!c.lessonProgress) c.lessonProgress = {};
    c.lessonProgress[lesson] = { started: true, completed: false, lastSlide: slide, best: null, reviewEnrolled: true };
    Learner.saveProfile(p);
    return { pending: Cloud.pendingCount(), keys: Cloud.pendingKeys() };
  }, { course, lesson, slide });
}
async function serverSync(page, course) {
  return await page.evaluate(async (course) => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    const r = await fetch('/api/sync?after=&course=' + encodeURIComponent(course), {
      credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': s.csrf || '' }
    });
    return { status: r.status, text: await r.text(), session: s };
  }, course);
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  let tctx = null, ctxA = null, ctxB = null;
  try {
    const created = await createStudent();
    const primaryClassId = created.class_id;
    const engLesson = 'sup-eng-' + stamp;
    const manLesson = 'sup-man-' + stamp;
    const manOffline = 'sup-man-offline-' + stamp;

    // Device A: primary English only — simple experience.
    ctxA = await studentContext(browser);
    const pageA = await ctxA.newPage();
    const errsA = [];
    pageA.on('pageerror', (e) => errsA.push('PAGEERR ' + e.message));
    await login(pageA);
    let a = await pageA.evaluate(() => Cloud.access());
    ok(a.signedIn && a.courseId === 'cantonese-foundations' && a.primaryCourseId === 'cantonese-foundations' &&
       a.supplementaryCourses.length === 0 && a.authorisedCourses.length === 1, 'primary-only student has simple single-course access: ' + JSON.stringify(a));
    let panelA = await pageA.locator('#cloud-slot').innerText();
    ok(panelA.includes('Class: English (default) · Course edition: Cantonese Foundations'), 'primary-only class info remains simple: ' + panelA.slice(0, 160));
    ok(await pageA.locator('#cloud-slot .cloud-courses').count() === 0, 'primary-only student has no supplementary course list');
    ok(await pageA.locator('#cloud-slot select').count() === 0, 'no language/course selector for primary-only student');
    let qA = await addLocalLesson(pageA, 'cantonese-foundations', engLesson, 3);
    ok(qA.keys.some((k) => k === 'cantonese-foundations\u0000' + engLesson), 'primary device queues English lesson');
    await pageA.evaluate(() => Cloud.syncNow());
    await pageA.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 20000 });

    // Teacher dashboard UI: grant supplementary Mandarin access.
    tctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1280, height: 900 },
      httpCredentials: { username: 'teacher', password: teacherPw } });
    const tp = await tctx.newPage();
    const tErrs = [];
    tp.on('pageerror', (e) => tErrs.push('PAGEERR ' + e.message));
    await tp.goto(BASE + '/classroom/progress.html', { waitUntil: 'load' });
    await tp.waitForFunction((d) => document.getElementById('manage-rows').innerText.includes(d), display, { timeout: 20000 });
    const row = () => tp.locator('#manage-rows tr', { hasText: display });
    ok((await row().innerText()).includes('Primary: English (default) — Cantonese Foundations (cantonese-foundations)'), 'dashboard shows primary class and edition');
    await row().locator('select.supplementary-course').selectOption('yue-for-mandarin-01');
    await row().locator('button', { hasText: 'Grant access' }).click();
    await tp.waitForFunction((d) => {
      const r = Array.from(document.querySelectorAll('#manage-rows tr')).find((tr) => tr.innerText.includes(d));
      return r && r.innerText.includes('Mandarin Edition (yue-for-mandarin-01)') && r.querySelector('button') && Array.from(r.querySelectorAll('button')).some((b) => b.textContent === 'Revoke');
    }, display, { timeout: 20000 });
    ok((await row().innerText()).includes('Primary: English (default)'), 'supplementary grant preserves primary class display');

    // Device A reload: presents primary + supplementary, no selector.
    await pageA.reload({ waitUntil: 'load' });
    await pageA.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    await pageA.waitForTimeout(500);
    a = await pageA.evaluate(() => Cloud.access());
    ok(a.courseId === 'cantonese-foundations' && a.primaryCourseId === 'cantonese-foundations' &&
       a.supplementaryCourses.length === 1 && a.supplementaryCourses[0].courseId === 'yue-for-mandarin-01' &&
       a.authorisedCourses.length === 2, 'session/client presents primary + supplementary courses');
    panelA = await pageA.locator('#cloud-slot').innerText();
    ok(panelA.includes('Authorised courses: 2') && panelA.includes('Primary class:') &&
       panelA.includes('Supplementary self-study: Mandarin Edition') && panelA.includes('/courses/mandarin/'),
       'cloud panel lists primary and teacher-authorised supplementary course with link: ' + panelA.slice(0, 260));
    ok(await pageA.locator('#cloud-slot select').count() === 0, 'no general language/course selector introduced');
    ok(await pageA.locator('#cloud-slot .cloud-courses a[href*="/courses/mandarin/"]').count() === 1, 'supplementary link targets assigned edition path');

    // Device B: same account on simulated supplementary Mandarin edition page.
    ctxB = await studentContext(browser);
    await ctxB.route('**/student/curriculum.json*', async (route) => {
      const resp = await route.fetch();
      const data = await resp.json();
      data.course.id = 'yue-for-mandarin-01';
      data.course.title = 'Mandarin Edition';
      await route.fulfill({ response: resp, json: data });
    });
    const pageB = await ctxB.newPage();
    const errsB = [];
    pageB.on('pageerror', (e) => errsB.push('PAGEERR ' + e.message));
    await login(pageB);
    let b = await pageB.evaluate(() => Cloud.access());
    ok(b.signedIn && b.courseId === 'yue-for-mandarin-01' && b.primaryCourseId === 'cantonese-foundations' &&
       b.supplementaryCourses.length === 1, 'supplementary-edition device studies authorised Mandarin while primary stays English');
    let panelB = await pageB.locator('#cloud-slot').innerText();
    ok(panelB.includes('Supplementary self-study: Mandarin Edition (current)') && panelB.includes('Primary class: English (default)'),
      'supplementary device presents both and marks current supplementary edition: ' + panelB.slice(0, 240));

    // Separate progress/pending uploads per course on separate devices.
    await pageA.route('**/api/lesson**', (r) => r.abort());
    await pageB.route('**/api/lesson**', (r) => r.abort());
    const engSecond = 'sup-eng-dev-' + stamp;
    const manSecond = 'sup-man-dev-' + stamp;
    const q1 = await addLocalLesson(pageA, 'cantonese-foundations', engSecond, 4);
    const q2 = await addLocalLesson(pageB, 'yue-for-mandarin-01', manSecond, 5);
    ok(q1.keys.some((k) => k === 'cantonese-foundations\u0000' + engSecond), 'English device queues English pending key');
    ok(q2.keys.some((k) => k === 'yue-for-mandarin-01\u0000' + manSecond), 'Mandarin device queues Mandarin pending key separately');
    ok(!q1.keys.some((k) => k.startsWith('yue-for-mandarin-01\u0000')) && !q2.keys.some((k) => k.startsWith('cantonese-foundations\u0000')),
      'device pending queues remain per-course');
    await pageA.unroute('**/api/lesson**');
    await pageB.unroute('**/api/lesson**');
    await Promise.all([pageA.evaluate(() => Cloud.syncNow()), pageB.evaluate(() => Cloud.syncNow())]);
    await pageA.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 20000 });
    await pageB.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 20000 });
    const syncA = await serverSync(pageA, 'cantonese-foundations');
    const syncB = await serverSync(pageB, 'yue-for-mandarin-01');
    ok(syncA.status === 200 && syncA.text.includes(engLesson) && syncA.text.includes(engSecond) && !syncA.text.includes(manSecond),
      'Device A English course progress separate and excludes Mandarin');
    ok(syncB.status === 200 && syncB.text.includes(manSecond) && !syncB.text.includes(engSecond) && !syncB.text.includes(engLesson),
      'Device B supplementary Mandarin progress separate and excludes English');
    // Teacher historical course progress view sees supplementary progress.
    await tp.selectOption('#progress-class', '');
    await tp.selectOption('#progress-course', 'yue-for-mandarin-01');
    await tp.waitForFunction((d) => document.getElementById('rows').innerText.includes(d) && document.getElementById('rows').innerText.includes('Mandarin Edition (yue-for-mandarin-01)'), display, { timeout: 20000 });
    ok((await tp.locator('#status').innerText()).includes('course history: Mandarin Edition (yue-for-mandarin-01)') &&
       (await tp.locator('#rows').innerText()).includes('Mandarin Edition (yue-for-mandarin-01)'), 'teacher historical progress view shows supplementary course progress');

    // Offline unsynchronised supplementary progress, revoke via UI, preserve pending, regrant restore.
    await ctxB.setOffline(true);
    await pageB.waitForTimeout(150);
    const q3 = await addLocalLesson(pageB, 'yue-for-mandarin-01', manOffline, 6);
    ok(q3.keys.includes('yue-for-mandarin-01\u0000' + manOffline), 'offline supplementary progress queued under Mandarin course');
    await pageB.waitForTimeout(800);
    const bId = await pageB.evaluate(() => Cloud.access().id);
    const pendingBefore = await pageB.evaluate((id) => localStorage.getItem('glon-cloud-pending-v1:' + id), bId);
    ok(pendingBefore && pendingBefore.includes(manOffline), 'offline supplementary pending persisted');

    // Revoke via dashboard UI (confirm dialog).
    tp.once('dialog', async (d) => { await d.accept(); });
    await row().locator('button', { hasText: 'Revoke' }).click();
    await tp.waitForFunction((d) => {
      const r = Array.from(document.querySelectorAll('#manage-rows tr')).find((tr) => tr.innerText.includes(d));
      return r && r.innerText.includes('None') && !Array.from(r.querySelectorAll('button')).some((b) => b.textContent === 'Revoke');
    }, display, { timeout: 20000 });
    ok((await row().innerText()).includes('Primary: English (default)'), 'supplementary revoke leaves primary class membership intact');

    // Device A (English primary) reload: simple experience restored, no supplementary list.
    await pageA.reload({ waitUntil: 'load' });
    await pageA.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    a = await pageA.evaluate(() => Cloud.access());
    ok(a.supplementaryCourses.length === 0 && a.authorisedCourses.length === 1 &&
       await pageA.locator('#cloud-slot .cloud-courses').count() === 0, 'primary-only simple experience restored after revoke');

    // Device B back online on Mandarin page: revoked edition locked, pending preserved.
    await ctxB.setOffline(false);
    await pageB.reload({ waitUntil: 'load' });
    await pageB.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().editionMismatch === true, null, { timeout: 20000 });
    b = await pageB.evaluate(() => Cloud.access());
    const preservedCount = await pageB.evaluate(() => Cloud.preservedPendingCount());
    ok(!b.signedIn && b.editionMismatch && b.courseId === '' && preservedCount >= 1,
      'revoked supplementary edition locks page and preserves pending count: ' + JSON.stringify({ signedIn: b.signedIn, mismatch: b.editionMismatch, preserved: preservedCount }));
    const pendingAfter = await pageB.evaluate((id) => localStorage.getItem('glon-cloud-pending-v1:' + id), bId);
    ok(pendingAfter && pendingAfter.includes(manOffline), 'unsynchronised Mandarin pending progress preserved after revoke');
    const revokedSync = await serverSync(pageB, 'yue-for-mandarin-01');
    ok(revokedSync.status === 403, 'server blocks read/sync of revoked supplementary course');
    const localAfterRevoke = await pageB.evaluate((lesson) => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return !!(c && c.lessonProgress && c.lessonProgress[lesson]);
    }, manOffline);
    ok(localAfterRevoke, 'revoked supplementary local progress remains under Mandarin course');

    // Regrant via dashboard UI: previous progress restores and preserved pending uploads.
    await row().locator('select.supplementary-course').selectOption('yue-for-mandarin-01');
    await row().locator('button', { hasText: 'Grant access' }).click();
    await tp.waitForFunction((d) => {
      const r = Array.from(document.querySelectorAll('#manage-rows tr')).find((tr) => tr.innerText.includes(d));
      return r && r.innerText.includes('Mandarin Edition (yue-for-mandarin-01)');
    }, display, { timeout: 20000 });
    await pageB.reload({ waitUntil: 'load' });
    await pageB.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    await pageB.waitForFunction((lesson) => !Cloud.pendingKeys().some((k) => k.endsWith('\u0000' + lesson)), manOffline, { timeout: 20000 }).catch(() => {});
    await pageB.waitForTimeout(1000);
    const restoredSync = await serverSync(pageB, 'yue-for-mandarin-01');
    ok(restoredSync.status === 200 && restoredSync.text.includes(manSecond) && restoredSync.text.includes(manOffline) && !restoredSync.text.includes(engSecond),
      'regrant restores previous supplementary progress and uploads preserved offline progress');
    ok(await pageB.evaluate(() => Cloud.pendingCount() === 0), 'preserved supplementary pending drained after regrant');
    const finalA = await serverSync(pageA, 'cantonese-foundations');
    ok(finalA.status === 200 && finalA.text.includes(engSecond) && !finalA.text.includes(manOffline), 'primary English progress unaffected throughout supplementary changes');
    ok((errsA.filter((x) => /PAGEERR/.test(x)).length === 0) && (errsB.filter((x) => /PAGEERR/.test(x)).length === 0) &&
       (tErrs.filter((x) => /PAGEERR/.test(x)).length === 0), 'no page errors: ' + errsA.concat(errsB, tErrs).join(' | '));
    console.log('CLASS_ENROLMENT_SUPPLEMENTARY_BROWSER_OK checks=' + checks);
  } finally {
    await disableStudent();
    await browser.close();
  }
})().catch((e) => { console.error('CLASS_ENROLMENT_SUPPLEMENTARY_BROWSER_FAILED', e && e.stack || e); process.exit(1); });
