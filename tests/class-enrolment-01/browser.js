#!/usr/bin/env node
/* Isolated-preview browser acceptance for GL-LANGUAGES-CLASS-ENROLMENT-01.
 * Targets the isolated class-enrolment preview only (default loopback 9499).
 * Creates disposable accounts/classes and never touches live data. */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const https = require('https');

const BASE = (process.env.CLASS_PREVIEW_BASE || 'https://127.0.0.1:9499').replace(/\/$/, '');
const TEACHER_FILE = process.env.CLASS_PREVIEW_TEACHER_FILE || '/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt';
const teacherPw = fs.readFileSync(TEACHER_FILE, 'utf8').trim();
const stamp = Date.now().toString(36).slice(-6);
const log = (...a) => console.log(...a);
let checks = 0;
function ok(cond, msg) {
  if (!cond) throw new Error('ASSERT: ' + msg);
  checks++;
  log('PASS:', msg);
}

function rawTeacher(method, path, form, extraHeaders) {
  return new Promise((resolve, reject) => {
    const u = new URL(BASE + path);
    const h = Object.assign({
      Authorization: 'Basic ' + Buffer.from('teacher:' + teacherPw).toString('base64')
    }, extraHeaders || {});
    let body = null;
    if (form !== undefined && form !== null) {
      body = typeof form === 'string' ? form : new URLSearchParams(form).toString();
      if (!h['Content-Type']) h['Content-Type'] = 'application/x-www-form-urlencoded';
      h['Content-Length'] = Buffer.byteLength(body);
    }
    const req = https.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search, method, headers: h,
      rejectUnauthorized: false
    }, (res) => {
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

async function teacherCreateClass(name, courseId) {
  const r = await rawTeacher('POST', '/api/teacher/classes?' + new URLSearchParams({ name, course_id: courseId }),
    '', { Origin: BASE });
  assert.equal(r.status, 201, JSON.stringify(r));
  return r.body;
}
async function teacherClasses() {
  const r = await rawTeacher('GET', '/api/teacher/classes');
  assert.equal(r.status, 200, JSON.stringify(r));
  return r.body;
}
async function teacherCreateStudent(username, display, password, classId) {
  const h = await rawTeacher('POST', '/api/teacher/hash', new URLSearchParams({ password }), { Origin: BASE });
  assert.equal(h.status, 200, JSON.stringify(h));
  const q = new URLSearchParams({ username, display_name: display, class_id: String(classId) });
  const r = await rawTeacher('POST', '/api/teacher/students?' + q,
    new URLSearchParams({ salt: h.body.salt, hash: h.body.hash }), { Origin: BASE });
  assert.equal(r.status, 201, JSON.stringify(r));
  return r.body;
}
async function teacherAssign(username, classId) {
  const r = await rawTeacher('POST', '/api/teacher/enrolments?' + new URLSearchParams({ username, action: 'assign', class_id: String(classId) }),
    '', { Origin: BASE });
  assert.equal(r.status, 200, JSON.stringify(r));
  return r.body;
}
async function teacherEnd(username) {
  const r = await rawTeacher('POST', '/api/teacher/enrolments?' + new URLSearchParams({ username, action: 'end' }),
    '', { Origin: BASE });
  assert.equal(r.status, 200, JSON.stringify(r));
  return r.body;
}
async function teacherDisable(username) {
  try {
    await rawTeacher('POST', '/api/teacher/manage?' + new URLSearchParams({ username, action: 'disable' }), '', { Origin: BASE });
  } catch (_) {}
}

function studentContext(browser, opts = {}) {
  return browser.newContext(Object.assign({
    ignoreHTTPSErrors: true,
    viewport: { width: 1280, height: 900 },
    httpCredentials: { username: 'canto', password: 'test' },
    serviceWorkers: 'block'
  }, opts));
}
function teacherContext(browser) {
  return browser.newContext({
    ignoreHTTPSErrors: true,
    viewport: { width: 1280, height: 900 },
    httpCredentials: { username: 'teacher', password: teacherPw }
  });
}

async function studentLogin(page, username, password, waitFor = 'signedIn') {
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForSelector('#cloud-slot input[placeholder="Username"]', { timeout: 20000 });
  await page.fill('#cloud-slot input[placeholder="Username"]', username);
  await page.fill('#cloud-slot input[placeholder="Password"]', password);
  await page.click('#cloud-slot button:has-text("Sign in")');
  await page.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 20000 });
  if (waitFor === 'signedIn') {
    await page.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
  } else if (waitFor === 'unassigned') {
    await page.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().unassigned === true, null, { timeout: 20000 });
  } else if (waitFor === 'mismatch') {
    await page.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().editionMismatch === true, null, { timeout: 20000 });
  }
  await page.waitForTimeout(500);
}

async function seedProgressApi(page, lesson, course, slide = 5, completed = 1, stateTag = lesson) {
  return await page.evaluate(async ({ lesson, course, slide, completed, stateTag }) => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    const state = {
      prefs: { dailyNew: 10 },
      items: {
        [stateTag + ':vocab:v1:0']: {
          reading: { interval: 1, ease100: 250, reps: 2, due: 1790000000, lapses: 0,
            history: [{ ts: 1790000000, rating: 3 }] }
        }
      },
      history: [{ ts: 1790000000, itemKey: stateTag + ':vocab:v1', modality: 'reading', rating: 3, interval: 1, due: 1790000000 }],
      lesson: { best: 'A', reviewEnrolled: true }
    };
    const q = new URLSearchParams({ lesson, course, started: 1, completed, slide, version: 0 });
    const r = await fetch('/api/lesson?' + q.toString(), {
      method: 'PUT', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf || '' },
      body: JSON.stringify(state)
    });
    return { status: r.status, text: await r.text(), enrolment: s.enrolment };
  }, { lesson, course, slide, completed, stateTag });
}

async function apiSync(page, course) {
  return await page.evaluate(async (course) => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    const q = '/api/sync?after=' + (course ? '&course=' + encodeURIComponent(course) : '');
    const r = await fetch(q, { credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': (s && s.csrf) || '' } });
    return { status: r.status, text: await r.text(), enrolment: s && s.enrolment };
  }, course);
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const created = [];
  const createdClasses = [];
  let finalCleanupNeeded = false;
  try {
    const classes0 = await teacherClasses();
    const defaultEnglish = classes0.classes.find((c) => c.name === 'English (default)');
    assert(defaultEnglish, 'default English class present');
    const mandarinClass = await teacherCreateClass('Mandarin UI ' + stamp, 'yue-for-mandarin-01');
    const englishClass = await teacherCreateClass('English UI ' + stamp, 'cantonese-foundations');
    createdClasses.push(mandarinClass.id, englishClass.id);

    // ---------- Student A: English class, multi-device/offline transfer ----------
    const userA = 'clsa' + stamp;
    const passA = 'PassA-' + stamp + '!';
    const studentA = await teacherCreateStudent(userA, 'Student A ' + stamp, passA, defaultEnglish.id);
    created.push(userA);
    const ctxA = await studentContext(browser);
    const pageA = await ctxA.newPage();
    const errsA = [];
    pageA.on('pageerror', (e) => errsA.push('PAGEERR ' + e.message));
    pageA.on('console', (m) => { if (m.type() === 'error') errsA.push('CONSOLE ' + m.text().slice(0, 200)); });
    await studentLogin(pageA, userA, passA);
    ok(await pageA.evaluate(() => Cloud.access().courseId === 'cantonese-foundations' && Cloud.access().signedIn), 'Student A signed in to server-assigned English edition');
    ok(await pageA.evaluate(() => !document.querySelector('#main-panel .locked-note')), 'Student A sees normal learner view');
    const seedLesson = 'seed-eng-' + stamp;
    const seedOut = await seedProgressApi(pageA, seedLesson, 'cantonese-foundations', 5, 1, seedLesson);
    ok(seedOut.status === 200, 'seed English progress saved: ' + seedOut.text.slice(0, 100));
    await pageA.evaluate(() => Cloud.syncNow());
    await pageA.waitForTimeout(500);

    // Second device signed in as A while online.
    const ctxA2 = await studentContext(browser);
    const pageA2 = await ctxA2.newPage();
    await studentLogin(pageA2, userA, passA);
    ok(await pageA2.evaluate(() => Cloud.access().userId !== 'never' && Cloud.access().courseId === 'cantonese-foundations'), 'Student A second device signed in to English');

    // Offline pending progress on Device A (previous course).
    const pendingLesson = 'offline-eng-' + stamp;
    await ctxA.setOffline(true);
    await pageA.waitForTimeout(150);
    const queued = await pageA.evaluate((lesson) => {
      const p = Learner.getActive();
      const course = 'cantonese-foundations';
      let c = (p.courses || []).find((x) => x.courseId === course);
      if (!c) { c = { courseId: course, enrolled: true, lessonProgress: {} }; p.courses = p.courses || []; p.courses.push(c); }
      if (!c.lessonProgress) c.lessonProgress = {};
      c.lessonProgress[lesson] = { started: true, completed: false, lastSlide: 7, best: null, reviewEnrolled: false };
      Learner.saveProfile(p);
      return { pending: Cloud.pendingCount(), keys: Cloud.pendingKeys(), id: Cloud.access().id };
    }, pendingLesson);
    ok(queued.pending > 0 && queued.keys.some((k) => k === 'cantonese-foundations\u0000' + pendingLesson), 'offline English progress queued on Device A: ' + JSON.stringify(queued));
    await pageA.waitForTimeout(900);
    const storedPendingBefore = await pageA.evaluate((id) => localStorage.getItem('glon-cloud-pending-v1:' + id), queued.id);
    ok(storedPendingBefore && storedPendingBefore.includes(pendingLesson), 'pending queue persisted in account scope');
    const localProfileBefore = await pageA.evaluate(() => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'cantonese-foundations');
      return !!(c && c.lessonProgress && c.lessonProgress[Object.keys(c.lessonProgress).find((k) => k.indexOf('offline-eng-') === 0)]);
    });
    ok(localProfileBefore, 'offline English progress kept in local profile under previous course');

    // Teacher transfers A to Mandarin class while A Device 1 is offline.
    const transfer1 = await teacherAssign(userA, mandarinClass.id);
    ok(transfer1.class_id === mandarinClass.id && transfer1.previous_class_id === defaultEnglish.id, 'teacher transfers Student A to Mandarin class');
    // Device 2 online sees transferred enrolment; stale old-course request rejected 403.
    const stale2 = await pageA2.evaluate(async () => {
      const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
      const r = await fetch('/api/sync?after=&course=cantonese-foundations', {
        credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': s.csrf || '' }
      });
      const r2 = await fetch('/api/lesson?' + new URLSearchParams({ lesson: 'forged', course: 'cantonese-foundations', started: 1, completed: 0, slide: 1, version: 0 }), {
        method: 'PUT', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf || '' }, body: '{}'
      });
      return { enrolment: s.enrolment, syncStatus: r.status, saveStatus: r2.status, saveBody: await r2.text() };
    });
    ok(stale2.enrolment && stale2.enrolment.courseId === 'yue-for-mandarin-01', 'Device 2 session revalidates to Mandarin enrolment');
    ok(stale2.syncStatus === 403 && stale2.saveStatus === 403 && stale2.saveBody.includes('course not assigned'), 'Device 2 stale English requests rejected 403: ' + JSON.stringify(stale2));
    // Device 2 reload on English page -> edition mismatch explanatory lock, no selector.
    await pageA2.reload({ waitUntil: 'load' });
    await pageA2.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().editionMismatch === true, null, { timeout: 20000 });
    const mismatch2 = await pageA2.locator('#cloud-slot').innerText();
    ok(mismatch2.includes('Mandarin Edition') && mismatch2.includes('/courses/mandarin/') && mismatch2.includes('Open'), 'assigned edition displayed with path, no selector: ' + mismatch2.slice(0, 160));
    ok(await pageA2.evaluate(() => document.querySelectorAll('#cloud-slot select').length === 0), 'no student language/course selector in mismatch panel');
    ok(await pageA2.evaluate(() => !!document.querySelector('#main-panel .locked-note')), 'mismatched edition locks English progress view');
    ok(!(await pageA2.locator('body').innerText()).includes(seedLesson), 'English lesson title not rendered while assigned elsewhere');

    // Bring Device 1 back online with offline pending old-course progress.
    await ctxA.setOffline(false);
    await pageA.reload({ waitUntil: 'load' });
    await pageA.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().editionMismatch === true, null, { timeout: 20000 });
    const preserved1 = await pageA.evaluate((id) => ({
      keys: Cloud.pendingKeys(),
      preserved: Cloud.preservedPendingCount(),
      active: Cloud.activePendingCount(),
      stored: localStorage.getItem('glon-cloud-pending-v1:' + id)
    }), queued.id);
    ok(preserved1.keys.includes('cantonese-foundations\u0000' + pendingLesson) && preserved1.preserved >= 1 && preserved1.stored.includes(pendingLesson),
      'offline pending progress from previous course preserved (not discarded/relabelled): ' + JSON.stringify(preserved1));
    const newCourseSync = await apiSync(pageA, 'yue-for-mandarin-01');
    ok(newCourseSync.status === 200 && !newCourseSync.text.includes(pendingLesson) && !newCourseSync.text.includes(seedLesson),
      'offline old-course pending not written/merged into newly assigned course');
    // Local profile still keeps old course rows under old course id.
    const stillUnderOld = await pageA.evaluate((lesson) => {
      const p = Learner.getActive();
      const en = (p.courses || []).find((x) => x.courseId === 'cantonese-foundations');
      const mn = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return {
        english: !!(en && en.lessonProgress && (en.lessonProgress[lesson] || en.lessonProgress[Object.keys(en.lessonProgress).find((k) => k.indexOf('seed-eng-') === 0)])),
        mandarinHasOld: !!(mn && mn.lessonProgress && (mn.lessonProgress[lesson] || Object.keys(mn.lessonProgress).some((k) => k.indexOf('offline-eng-') === 0)))
      };
    }, pendingLesson);
    ok(stillUnderOld.english && !stillUnderOld.mandarinHasOld, 'local profile keeps previous-course progress separate from new course');

    // Transfer A back to English class: old pending uploads and old progress restored.
    const transferBack = await teacherAssign(userA, defaultEnglish.id);
    ok(transferBack.class_id === defaultEnglish.id && transferBack.previous_class_id === mandarinClass.id, 'teacher transfers Student A back to English class');
    await pageA.reload({ waitUntil: 'load' });
    await pageA.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    await pageA.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 20000 }).catch(() => {});
    await pageA.waitForTimeout(1200);
    const afterBack = await apiSync(pageA, 'cantonese-foundations');
    ok(afterBack.status === 200 && afterBack.text.includes(seedLesson) && afterBack.text.includes(pendingLesson),
      'returning to former class restores old progress and uploads preserved offline pending: ' + afterBack.text.slice(0, 240));
    ok(await pageA.evaluate(() => Cloud.pendingCount() === 0), 'pending queue drained after returning to former class');
    ok(await pageA.evaluate(() => Cloud.access().courseId === 'cantonese-foundations' && Cloud.access().signedIn), 'Student A page active again on English edition');
    // Mandarin course remains empty (no old label/merge).
    const teacherMandarinProgress = await rawTeacher('GET', '/api/teacher/progress?class_id=' + mandarinClass.id);
    ok(teacherMandarinProgress.status === 200 && teacherMandarinProgress.body.students.length === 0, 'Mandarin class has no migrated old progress from Student A');

    // ---------- Unassigned student B ----------
    const userB = 'clsb' + stamp;
    const passB = 'PassB-' + stamp + '!';
    const studentB = await teacherCreateStudent(userB, 'Student B ' + stamp, passB, englishClass.id);
    created.push(userB);
    const ctxB = await studentContext(browser);
    const pageB = await ctxB.newPage();
    await studentLogin(pageB, userB, passB);
    await seedProgressApi(pageB, 'b-eng-' + stamp, 'cantonese-foundations', 3, 0, 'b-eng-' + stamp);
    await teacherEnd(userB);
    await pageB.reload({ waitUntil: 'load' });
    await pageB.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().unassigned === true, null, { timeout: 20000 });
    const unText = await pageB.locator('#cloud-slot').innerText();
    const mainText = await pageB.locator('#main-panel').innerText();
    ok(unText.includes('No class assigned') && unText.includes('Ask your teacher'), 'unassigned student sees explanatory message: ' + unText.slice(0, 160));
    ok(mainText.includes('No class assigned'), 'main panel explains missing class assignment: ' + mainText.slice(0, 120));
    ok(!/Mandarin|cantonese-foundations|yue-for-mandarin/.test(unText), 'unassigned panel has no course/language selector text');
    ok(await pageB.evaluate(() => document.querySelectorAll('#cloud-slot select').length === 0), 'unassigned student has no selector control');
    ok(!(await pageB.locator('body').innerText()).includes('b-eng-' + stamp), 'unassigned student progress hidden');
    const unSync = await apiSync(pageB, 'cantonese-foundations');
    ok(unSync.status === 403 && unSync.text.includes('no class assigned'), 'unassigned student API returns 403 no class assigned');
    await pageB.click('#cloud-slot button:has-text("Sign out")');
    await pageB.waitForSelector('#cloud-slot input[placeholder="Username"]', { timeout: 15000 });
    await studentLogin(pageB, userB, passB, 'unassigned');
    ok((await pageB.locator('#cloud-slot').innerText()).includes('No class assigned'), 'ended enrolment account still signs in to unassigned message');
    // Teacher assigns B to Mandarin class -> English page shows assigned edition message.
    await teacherAssign(userB, mandarinClass.id);
    await pageB.reload({ waitUntil: 'load' });
    await pageB.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().editionMismatch === true, null, { timeout: 20000 });
    ok((await pageB.locator('#cloud-slot').innerText()).includes('Mandarin Edition'), 'assigned edition message shows after assignment');
    await teacherAssign(userB, englishClass.id);
    await pageB.reload({ waitUntil: 'load' });
    await pageB.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    ok(await pageB.evaluate(() => Cloud.access().courseId === 'cantonese-foundations'), 'Student B active again after returning to English class');

    // ---------- Teacher dashboard UI ----------
    const tctx = await teacherContext(browser);
    const tp = await tctx.newPage();
    const pageErrors = [];
    tp.on('pageerror', (e) => pageErrors.push('PAGEERR ' + e.message));
    tp.on('console', (m) => { if (m.type() === 'error') pageErrors.push('CONSOLE ' + m.text().slice(0, 200)); });
    await tp.goto(BASE + '/classroom/progress.html', { waitUntil: 'load' });
    await tp.waitForFunction(() => document.querySelectorAll('#class-rows tr').length >= 3, null, { timeout: 20000 });
    const classBody0 = await tp.locator('#class-rows').innerText();
    ok(classBody0.includes('Mandarin UI ' + stamp) && classBody0.includes('yue-for-mandarin-01') && classBody0.includes('/courses/mandarin/'),
      'dashboard shows class course edition and path: ' + classBody0.slice(0, 200));
    ok(classBody0.includes('English (default)') && classBody0.includes('cantonese-foundations'), 'dashboard shows default English class edition');
    // Create class via UI and rename via prompt.
    const uiClassName = 'French-free ' + stamp;
    const uiClass = 'Class UI ' + stamp;
    await tp.fill('#create-class input[name="name"]', uiClass);
    await tp.selectOption('#new-class-course', 'cantonese-foundations');
    await tp.click('#create-class button[type="submit"]');
    await tp.waitForFunction((n) => document.getElementById('class-rows').innerText.includes(n), uiClass, { timeout: 15000 });
    await tp.waitForFunction(() => /Created class/.test(document.getElementById('create-class-status').textContent || ''), null, { timeout: 10000 });
    const rowUi = tp.locator('#class-rows tr', { hasText: uiClass });
    ok((await rowUi.innerText()).includes('/student/') && (await rowUi.innerText()).includes('0 active / 0 total'),
      'UI-created class displays edition path and enrolment counts');
    tp.once('dialog', async (d) => { await d.accept('Class UI Renamed ' + stamp); });
    await rowUi.locator('button', { hasText: 'Rename' }).click();
    await tp.waitForFunction((n) => document.getElementById('class-rows').innerText.includes(n), 'Class UI Renamed ' + stamp, { timeout: 15000 });
    const renamed = tp.locator('#class-rows tr', { hasText: 'Class UI Renamed ' + stamp });
    ok((await renamed.innerText()).includes('cantonese-foundations'), 'renamed class retains immutable course edition');
    // Archive then reactivate via UI.
    tp.once('dialog', async (d) => { await d.accept(); });
    await renamed.locator('button', { hasText: 'Archive' }).click();
    await tp.waitForFunction((n) => Array.from(document.querySelectorAll('#class-rows tr')).some((tr) => tr.innerText.includes(n) && tr.innerText.includes('archived')), 'Class UI Renamed ' + stamp, { timeout: 15000 });
    const archived = tp.locator('#class-rows tr', { hasText: 'Class UI Renamed ' + stamp });
    await archived.locator('button', { hasText: 'Reactivate' }).click();
    await tp.waitForFunction((n) => Array.from(document.querySelectorAll('#class-rows tr')).some((tr) => tr.innerText.includes(n) && tr.innerText.includes('active')), 'Class UI Renamed ' + stamp, { timeout: 15000 });
    ok(true, 'dashboard archive and reactivate class controls work');

    // Create student via UI with class selection.
    const userC = 'clsc' + stamp;
    const passC = 'PassC-' + stamp + '!';
    created.push(userC);
    await tp.fill('#create-student input[name="username"]', userC);
    await tp.fill('#create-student input[name="display_name"]', 'Student C ' + stamp);
    await tp.fill('#create-student input[name="password"]', passC);
    const selectOptions = await tp.locator('#create-student-class option').allTextContents();
    ok(selectOptions.some((x) => x.includes('Mandarin UI ' + stamp) && x.includes('yue-for-mandarin-01')), 'create student form lists class with course edition');
    await tp.selectOption('#create-student-class', String(mandarinClass.id));
    await tp.click('#create-student button[type="submit"]');
    await tp.waitForFunction((n) => document.getElementById('create-status').textContent.includes('Created'), null, { timeout: 20000 });
    await tp.waitForFunction((u) => document.getElementById('manage-rows').innerText.includes(u), userC, { timeout: 20000 });
    const rowC = tp.locator('#manage-rows tr', { hasText: userC });
    let rowCText = await rowC.innerText();
    ok(rowCText.includes('Mandarin UI ' + stamp) && rowCText.includes('yue-for-mandarin-01') && rowCText.includes('active'),
      'created student row shows selected class and edition: ' + rowCText.slice(0, 180));
    const classesAfterCreate = await teacherClasses();
    const mClass = classesAfterCreate.classes.find((c) => c.id === mandarinClass.id);
    ok(mClass.active_students === 1 && mClass.enrolments === 2 || mClass.active_students >= 1,
      'class enrolment count updated: ' + JSON.stringify({ active: mClass.active_students, total: mClass.enrolments }));

    // Class-specific manage/progress filter controls.
    await tp.selectOption('#manage-class', String(mandarinClass.id));
    await tp.waitForFunction((u) => {
      const rows = document.querySelectorAll('#manage-rows tr');
      return rows.length >= 1 && rows[0].innerText.includes(u);
    }, userC, { timeout: 15000 });
    const filteredStudents = await tp.locator('#manage-rows').innerText();
    ok(filteredStudents.includes(userC) && !filteredStudents.includes('Student A ' + stamp), 'class-specific student view filters roster: ' + filteredStudents.slice(0, 160));
    await tp.selectOption('#progress-class', String(mandarinClass.id));
    await tp.waitForTimeout(600);
    const progressTextM = await tp.locator('#rows').innerText();
    ok(progressTextM.includes('Student C ' + stamp) && progressTextM.includes('Mandarin UI ' + stamp) && progressTextM.includes('yue-for-mandarin-01'),
      'class-specific progress view shows class roster and course edition');
    await tp.selectOption('#progress-class', '');
    await tp.selectOption('#progress-course', 'cantonese-foundations');
    await tp.waitForTimeout(600);
    const progressTextE = await tp.locator('#rows').innerText();
    ok(progressTextE.includes('Student A ' + stamp) && progressTextE.includes('cantonese-foundations') && progressTextE.includes('English (default)'),
      'historical per-course progress view shows Student A English progress and active class: ' + progressTextE.slice(0, 220));

    // Assign/move and end enrolment through dashboard row controls.
    await tp.selectOption('#manage-class', String(mandarinClass.id));
    await tp.waitForFunction((u) => document.getElementById('manage-rows').innerText.includes(u), userC, { timeout: 15000 });
    const rowC2 = tp.locator('#manage-rows tr', { hasText: userC });
    await rowC2.locator('select.assign-class').selectOption(String(englishClass.id));
    await rowC2.locator('button', { hasText: 'Assign class' }).click();
    await tp.waitForFunction((u) => {
      const rows = Array.from(document.querySelectorAll('#manage-rows tr'));
      return !rows.some((tr) => tr.innerText.includes(u));
    }, userC, { timeout: 15000 }).catch(() => {});
    await tp.selectOption('#manage-class', '');
    await tp.waitForFunction((u) => document.getElementById('manage-rows').innerText.includes(u), userC, { timeout: 15000 });
    rowCText = await tp.locator('#manage-rows tr', { hasText: userC }).innerText();
    ok(rowCText.includes('English UI ' + stamp) && rowCText.includes('cantonese-foundations'), 'dashboard assign/transfer moves student class');
    tp.once('dialog', async (d) => { await d.accept(); });
    await tp.locator('#manage-rows tr', { hasText: userC }).locator('button', { hasText: 'End enrolment' }).click();
    await tp.waitForFunction((u) => Array.from(document.querySelectorAll('#manage-rows tr')).some((tr) => tr.innerText.includes(u) && tr.innerText.includes('Unassigned')), userC, { timeout: 15000 });
    rowCText = await tp.locator('#manage-rows tr', { hasText: userC }).innerText();
    ok(rowCText.includes('Unassigned') && rowCText.includes('active'), 'dashboard end enrolment leaves account active and unassigned');
    const classesAfterEnd = await teacherClasses();
    const eClass = classesAfterEnd.classes.find((c) => c.id === englishClass.id);
    ok(eClass.enrolments >= 2 && eClass.active_students < eClass.enrolments, 'ended enrolment retained in historical total count: ' + JSON.stringify({ active: eClass.active_students, total: eClass.enrolments }));
    // Unassigned filter view.
    await tp.selectOption('#manage-filter', 'active');
    await tp.selectOption('#manage-class', 'none');
    await tp.waitForFunction((u) => document.getElementById('manage-rows').innerText.includes(u), userC, { timeout: 15000 });
    ok((await tp.locator('#manage-rows').innerText()).includes('Unassigned'), 'unassigned class filter lists unassigned account');
    ok(pageErrors.filter((x) => /PAGEERR/.test(x)).length === 0, 'no teacher page errors: ' + pageErrors.join(' | '));
    ok(errsA.filter((x) => /PAGEERR/.test(x)).length === 0, 'no Student A page errors: ' + errsA.join(' | '));
    ok(checks >= 40, 'browser checks complete: ' + checks);

    await tctx.close(); await ctxA.close(); await ctxA2.close(); await ctxB.close();
    console.log('CLASS_ENROLMENT_BROWSER_OK checks=' + checks);
  } finally {
    for (const u of created) {
      try { await rawTeacher('POST', '/api/teacher/enrolments?' + new URLSearchParams({ username: u, action: 'end' }), '', { Origin: BASE }); } catch (_) {}
      await teacherDisable(u);
    }
    for (const cid of createdClasses) {
      try {
        const all = await teacherClasses();
        const c = all.classes.find((x) => x.id === cid);
        if (c && c.status === 'active') {
          try {
            const r = await rawTeacher('POST', '/api/teacher/classes/manage?' + new URLSearchParams({ action: 'archive', class_id: String(cid) }), '', { Origin: BASE });
          } catch (_) {}
        }
      } catch (_) {}
    }
    await browser.close();
  }
})().catch((e) => { console.error('CLASS_ENROLMENT_BROWSER_FAILED', e && e.stack || e); process.exit(1); });
