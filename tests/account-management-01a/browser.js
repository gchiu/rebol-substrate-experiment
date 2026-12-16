#!/usr/bin/env node
/* Isolated-preview browser acceptance for GL-LANGUAGES-ACCOUNT-MANAGEMENT-01.
 * Runs against the separate preview at ACCT_PREVIEW_BASE (default loopback
 * 9499 on the isolated Pilot-12 class-enrolment preview); never targets
 * production. Teacher credential is read from a private file and never printed.
 * Test accounts are disabled in the preview DB.
 */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const https = require('https');

const BASE = process.env.ACCT_PREVIEW_BASE || process.env.CLASS_PREVIEW_BASE || 'https://127.0.0.1:9499';
const TEACHER_FILE = process.env.ACCT_PREVIEW_TEACHER_FILE || process.env.CLASS_PREVIEW_TEACHER_FILE || '/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt';
const LOG_DIR = process.env.ACCT_PREVIEW_LOG_DIR || '/var/tmp/glon-class-enrolment-01-preview';
const teacherPw = fs.readFileSync(TEACHER_FILE, 'utf8').trim();
const stamp = Date.now().toString(36).slice(-6);
const users = {
  normal: 'uiacct' + stamp + 'n',
  reset: 'uiacct' + stamp + 'r',
  other: 'uiacct' + stamp + 'o',
};
const pass = {
  normalOrig: 'OrigPass-' + stamp + '!',
  normalNew: 'NewPass-' + stamp + '!',
  resetOrig: 'ResetOrig-' + stamp + '!',
  resetTemp: 'TempPass-' + stamp + '!',
  resetFinal: 'FinalPass-' + stamp + '!',
  otherOrig: 'OtherPass-' + stamp + '!',
};

function rawApi(method, path, body, headers) {
  return new Promise((resolve, reject) => {
    const u = new URL(BASE + path);
    const h = Object.assign({ Authorization: 'Basic ' + Buffer.from('teacher:' + teacherPw).toString('base64') }, headers || {});
    let data = null;
    if (body !== undefined && body !== null) {
      data = typeof body === 'string' ? body : JSON.stringify(body);
      if (!h['Content-Type']) h['Content-Type'] = 'application/json';
      h['Content-Length'] = Buffer.byteLength(data);
    }
    const req = https.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search, method,
      headers: h, rejectUnauthorized: false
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
    if (data !== null) req.write(data);
    req.end();
  });
}

async function teacherCreate(username, display, password) {
  const st = await rawApi('POST', '/api/teacher/hash', new URLSearchParams({ password }).toString(),
    { 'Content-Type': 'application/x-www-form-urlencoded', Origin: BASE });
  assert.equal(st.status, 200, JSON.stringify(st.body));
  const q = new URLSearchParams({ username, display_name: display }).toString();
  const r = await rawApi('POST', '/api/teacher/students?' + q,
    new URLSearchParams({ salt: st.body.salt, hash: st.body.hash }).toString(),
    { 'Content-Type': 'application/x-www-form-urlencoded', Origin: BASE });
  assert.equal(r.status, 201, JSON.stringify(r.body));
}
async function teacherDisable(username) {
  try {
    await rawApi('POST', '/api/teacher/manage?' + new URLSearchParams({ username, action: 'disable' }).toString(),
      '', { 'Content-Type': 'application/x-www-form-urlencoded', Origin: BASE });
  } catch (_) {}
}

async function waitCloud(page, signedIn) {
  await page.waitForFunction((want) => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === want,
    signedIn, { timeout: 20000 });
}

async function seedProgress(page, lesson) {
  const out = await page.evaluate(async (lesson) => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    if (!s || !s.csrf) return { status: 0, error: 'no session csrf' };
    const state = {
      prefs: { dailyNew: 10 },
      items: {
        [lesson + ':vocab:v1:0']: {
          reading: { interval: 1, ease100: 250, reps: 1, due: 1790000000, lapses: 0,
            history: [{ ts: 1790000000, rating: 3 }] }
        }
      },
      history: [{ ts: 1790000000, itemKey: lesson + ':vocab:v1', modality: 'reading',
        rating: 3, interval: 1, due: 1790000000 }],
      lesson: { best: null, reviewEnrolled: true }
    };
    const q = new URLSearchParams({ lesson, course: 'cantonese-foundations', started: 1,
      completed: 0, slide: 4, version: 0 });
    const r = await fetch('/api/lesson?' + q.toString(), {
      method: 'PUT', credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf },
      body: JSON.stringify(state)
    });
    return { status: r.status, text: await r.text() };
  }, lesson);
  assert.equal(out.status, 200, JSON.stringify(out));
}

async function fetchSync(page) {
  return await page.evaluate(async () => {
    const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
    const r = await fetch('/api/sync?after=', {
      credentials: 'same-origin', cache: 'no-store',
      headers: { 'X-CSRF-Token': (s && s.csrf) || '' }
    });
    return { status: r.status, text: await r.text(), session: s };
  });
}

async function studentLogin(page, username, password) {
  await page.goto(BASE + '/student/', { waitUntil: 'networkidle' });
  await page.waitForSelector('#cloud-ui input[placeholder="Username"]', { timeout: 20000 });
  await page.fill('#cloud-ui input[placeholder="Username"]', username);
  await page.fill('#cloud-ui input[placeholder="Password"]', password);
  await page.click('#cloud-ui button:has-text("Sign in")');
}

async function teacherContext(browser) {
  const ctx = await browser.newContext({
    ignoreHTTPSErrors: true,
    httpCredentials: { username: 'teacher', password: teacherPw },
    viewport: { width: 1280, height: 900 }
  });
  return ctx;
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox'] });
  const created = [];
  try {
    // Prepare test accounts through the teacher API (isolated preview store).
    await teacherCreate(users.normal, 'UI Normal ' + stamp, pass.normalOrig);
    await teacherCreate(users.reset, 'UI Reset ' + stamp, pass.resetOrig);
    await teacherCreate(users.other, 'UI Other ' + stamp, pass.otherOrig);
    created.push(users.normal, users.reset, users.other);

    // ---- Student account settings: validation + self-service change ------
    const sctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1280, height: 900 } });
    const sp = await sctx.newPage();
    const pageErrors = [];
    sp.on('pageerror', (e) => pageErrors.push('PAGEERR ' + e.message));
    sp.on('console', (m) => { if (m.type() === 'error') pageErrors.push('CONSOLE ' + m.text().slice(0, 200)); });
    await studentLogin(sp, users.normal, pass.normalOrig);
    await sp.waitForSelector('#account-badge.state-synced', { timeout: 20000 });
    await waitCloud(sp, true);
    const normalId = await sp.evaluate(() => Cloud.access().id);
    assert(normalId);
    await seedProgress(sp, 'ui-lesson-normal-' + stamp);
    // Confirm existing progress is visible through the API and rendered state is active.
    const sync0 = await fetchSync(sp);
    assert.equal(sync0.status, 200, sync0.text.slice(0, 120));
    assert(sync0.text.includes('ui-lesson-normal-' + stamp), sync0.text.slice(0, 200));

    // Open Account settings and exercise client-side validation messages.
    await sp.click('#cloud-settings-btn');
    await sp.waitForSelector('#cloud-current-password', { timeout: 5000 });
    assert((await sp.locator('.cloud-password-panel').innerText()).includes('Change password'));
    await sp.click('.cloud-password-form button[type="submit"]');
    assert((await sp.locator('.pw-message').innerText()).includes('Enter your current password'));
    await sp.fill('#cloud-current-password', pass.normalOrig);
    await sp.fill('#cloud-new-password', 'short');
    await sp.fill('#cloud-confirm-password', 'short');
    await sp.click('.cloud-password-form button[type="submit"]');
    assert((await sp.locator('.pw-message').innerText()).includes('8-128 bytes'));
    await sp.fill('#cloud-new-password', pass.normalNew);
    await sp.fill('#cloud-confirm-password', pass.normalNew + 'x');
    await sp.click('.cloud-password-form button[type="submit"]');
    assert((await sp.locator('.pw-message').innerText()).includes('do not match'));
    await sp.fill('#cloud-new-password', pass.normalOrig);
    await sp.fill('#cloud-confirm-password', pass.normalOrig);
    await sp.click('.cloud-password-form button[type="submit"]');
    assert((await sp.locator('.pw-message').innerText()).includes('different from your current password'));
    await sp.fill('#cloud-new-password', pass.normalNew);
    await sp.fill('#cloud-confirm-password', pass.normalNew);
    await sp.click('.cloud-password-form button[type="submit"]');
    await sp.waitForFunction(() => /Password changed/.test((document.querySelector('.cloud-status') || {}).textContent || ''), null, { timeout: 15000 });
    assert((await sp.locator('#account-badge').innerText()).includes('UI Normal ' + stamp));
    await waitCloud(sp, true);
    // Existing session and remote progress/SRS preserved; offline verifier removed.
    const sync1 = await fetchSync(sp);
    assert.equal(sync1.status, 200, sync1.text.slice(0, 120));
    assert(sync1.text.includes('ui-lesson-normal-' + stamp));
    const offlineAfter = await sp.evaluate((id) => localStorage.getItem('glon-offline-auth-v1:' + id), normalId);
    assert.equal(offlineAfter, null, 'offline verifier removed after password change');

    // Sign out hides progress; another student cannot see A's progress/name;
    // old password rejected in UI, new password logs in.
    await sp.click('#cloud-ui button:has-text("Sign out")');
    await sp.waitForSelector('#cloud-ui input[placeholder="Username"]', { timeout: 10000 });
    await sp.waitForFunction(() => ((document.querySelector('#main-panel') || {}).innerText || '').includes('Sign in to study'), null, { timeout: 10000 });
    assert((await sp.locator('#main-panel').innerText()).includes('Sign in to study'));
    assert(!(await sp.locator('body').innerText()).includes('UI Normal ' + stamp));
    await sp.fill('#cloud-ui input[placeholder="Username"]', users.normal);
    await sp.fill('#cloud-ui input[placeholder="Password"]', pass.normalOrig);
    await sp.click('#cloud-ui button:has-text("Sign in")');
    await sp.waitForFunction(() => /invalid username or password/i.test((document.querySelector('.cloud-status') || {}).textContent || ''), null, { timeout: 10000 });
    await sp.fill('#cloud-ui input[placeholder="Password"]', pass.normalNew);
    await sp.click('#cloud-ui button:has-text("Sign in")');
    await sp.waitForSelector('#account-badge.state-synced', { timeout: 20000 });
    await waitCloud(sp, true);

    // Second account on the same browser context: only its own account scope.
    await sp.click('#cloud-ui button:has-text("Sign out")');
    await sp.waitForSelector('#cloud-ui input[placeholder="Username"]', { timeout: 10000 });
    await sp.fill('#cloud-ui input[placeholder="Username"]', users.other);
    await sp.fill('#cloud-ui input[placeholder="Password"]', pass.otherOrig);
    await sp.click('#cloud-ui button:has-text("Sign in")');
    await sp.waitForSelector('#account-badge.state-synced', { timeout: 20000 });
    await waitCloud(sp, true);
    assert.equal(await sp.evaluate(() => Cloud.access().signedIn), true);
    assert(!(await sp.locator('body').innerText()).includes('UI Normal ' + stamp));
    const keys = await sp.evaluate(() => Object.keys(localStorage));
    assert(keys.some((k) => k === 'glon-l3-profiles-v1:' + normalId), 'A local scope preserved separately');
    assert.equal(pageErrors.filter((x) => /PAGEERR/.test(x)).length, 0, JSON.stringify(pageErrors));

    // ---- Admin reset via teacher UI + forced change at next login ---------
    const rctx = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1280, height: 900 } });
    const rp = await rctx.newPage();
    const rErrors = [];
    rp.on('pageerror', (e) => rErrors.push('PAGEERR ' + e.message));
    await studentLogin(rp, users.reset, pass.resetOrig);
    await rp.waitForSelector('#account-badge.state-synced', { timeout: 20000 });
    await waitCloud(rp, true);
    await seedProgress(rp, 'ui-lesson-reset-' + stamp);
    const resetId = await rp.evaluate(() => Cloud.access().id);
    assert(resetId);

    // Make an unsynchronised local progress change and hold its upload. It
    // must survive the admin reset, the forced-change login/screen, and the
    // post-change reload, then upload and merge with the server copy.
    const pendingLesson = 'ui-pending-reset-' + stamp;
    const pendingKeyName = 'glon-cloud-pending-v1:' + resetId;
    await rp.route('**/api/lesson**', (route) => route.fulfill({
      status: 503, contentType: 'text/plain', body: 'upload held for pending-progress test'
    }));
    const queued = await rp.evaluate((lesson) => {
      const p = Learner.getActive();
      const course = 'cantonese-foundations';
      let c = (p.courses || []).find((x) => x.courseId === course);
      if (!c) { c = { courseId: course, enrolled: true, lessonProgress: {} }; p.courses = p.courses || []; p.courses.push(c); }
      if (!c.lessonProgress) c.lessonProgress = {};
      c.lessonProgress[lesson] = { started: true, completed: false, lastSlide: 7, best: null, reviewEnrolled: false };
      Learner.saveProfile(p);
      return { pending: Cloud.pendingCount(), keys: Cloud.pendingKeys() };
    }, pendingLesson);
    assert(queued.pending > 0 && queued.keys.some((k) => k.endsWith('\u0000' + pendingLesson)), JSON.stringify(queued));
    await rp.waitForTimeout(900);
    const storedPendingBefore = await rp.evaluate((k) => localStorage.getItem(k), pendingKeyName);
    assert(storedPendingBefore && storedPendingBefore.includes(pendingLesson), String(storedPendingBefore));

    const tctx = await teacherContext(browser);
    const tp = await tctx.newPage();
    await tp.goto(BASE + '/classroom/progress.html', { waitUntil: 'networkidle' });
    await tp.waitForFunction(() => /Showing|active|Loading/.test(document.getElementById('manage-status').textContent || ''), null, { timeout: 15000 });
    const resetDisplay = 'UI Reset ' + stamp;
    await tp.waitForFunction((d) => Array.from(document.querySelectorAll('#manage-rows tr')).some((tr) => tr.innerText.includes(d)), resetDisplay, { timeout: 15000 });
    const row = tp.locator('#manage-rows tr', { hasText: resetDisplay });
    assert((await row.innerText()).includes('active'));
    let promptText = '';
    tp.once('dialog', async (d) => {
      promptText = d.message();
      await d.accept(pass.resetTemp);
    });
    await row.locator('button', { hasText: 'Reset password' }).click();
    await tp.waitForFunction(() => /Temporary password set/.test(document.getElementById('manage-status').textContent || ''), null, { timeout: 15000 });
    assert(/Temporary password/.test(promptText), promptText.slice(0, 120));
    assert(/revoked.*must change/i.test(await tp.locator('#manage-status').innerText()));
    assert(!(await tp.locator('body').innerText()).includes(pass.resetOrig));
    assert(!(await tp.locator('body').innerText()).includes(pass.resetTemp));

    // Existing student session is revoked; reload locks the old tab.
    await rp.reload({ waitUntil: 'networkidle' });
    await rp.waitForSelector('#cloud-ui input[placeholder="Username"]', { timeout: 15000 });
    await rp.waitForFunction(() => ((document.querySelector('#main-panel') || {}).innerText || '').includes('Sign in to study'), null, { timeout: 15000 });
    assert((await rp.locator('#main-panel').innerText()).includes('Sign in to study'));
    // Temporary password login shows the forced-change screen and hides progress.
    await studentLogin(rp, users.reset, pass.resetTemp);
    await rp.waitForSelector('#cloud-current-password', { timeout: 20000 });
    await waitCloud(rp, false);
    assert.equal(await rp.evaluate(() => Cloud.access().mustChangePassword), true);
    const storedPendingForced = await rp.evaluate((k) => localStorage.getItem(k), pendingKeyName);
    assert(storedPendingForced && storedPendingForced.includes(pendingLesson),
      'pending local progress kept during forced-change screen: ' + storedPendingForced);
    assert((await rp.locator('.cloud-password-panel').innerText()).includes('Change temporary password'));
    const forcedMainText = await rp.locator('#main-panel').innerText();
    assert(forcedMainText.includes('Change temporary password') && forcedMainText.includes('You are signed in'),
      'forced-change main panel must say signed in, not signed out: ' + forcedMainText.slice(0, 200));
    assert(!forcedMainText.includes('Sign in to study'), 'forced-change main panel must not say Sign in to study');
    assert((await rp.locator('#account-badge').innerText()).includes('Signed in as'));
    assert.equal((await rp.locator('#unit-list').innerText()).trim(), '');
    assert(!(await rp.locator('#cloud-ui').innerText()).includes('Saved to your account'));
    const forcedApi = await rp.evaluate(async () => {
      const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
      const r = await fetch('/api/sync?after=', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-CSRF-Token': s.csrf || '' } });
      return { status: r.status, text: await r.text(), flag: s.student && s.student.must_change_password };
    });
    assert.equal(forcedApi.status, 403, JSON.stringify(forcedApi));
    assert(forcedApi.text.includes('password change required'));
    assert(forcedApi.flag === 1 || forcedApi.flag === true);

    // Forced form validation, then new password -> progress restored.
    await rp.fill('#cloud-current-password', pass.resetTemp);
    await rp.fill('#cloud-new-password', pass.resetFinal);
    await rp.fill('#cloud-confirm-password', pass.resetFinal + 'x');
    await rp.click('.cloud-password-form button[type="submit"]');
    assert((await rp.locator('.pw-message').innerText()).includes('do not match'));
    await rp.fill('#cloud-confirm-password', pass.resetFinal);
    await rp.unroute('**/api/lesson**');
    await rp.click('.cloud-password-form button[type="submit"]');
    await rp.waitForSelector('#account-badge.state-synced', { timeout: 20000 });
    await waitCloud(rp, true);
    await rp.waitForFunction(() => window.Cloud && window.Cloud.pendingCount() === 0, null, { timeout: 20000 });
    assert.equal(await rp.evaluate(() => Cloud.access().mustChangePassword), false);
    const postChangeMain = await rp.locator('#main-panel').innerText();
    assert(!postChangeMain.includes('Sign in to study') && !postChangeMain.includes('Change temporary password'));
    let sync2 = await fetchSync(rp);
    for (let i = 0; i < 40 && !sync2.text.includes(pendingLesson); i++) {
      await rp.waitForTimeout(250);
      sync2 = await fetchSync(rp);
    }
    assert.equal(sync2.status, 200);
    assert(sync2.text.includes('ui-lesson-reset-' + stamp), 'progress/SRS preserved after forced change');
    assert(sync2.text.includes(pendingLesson), 'unsynchronised local progress uploaded after forced change');
    assert.equal(await rp.evaluate((id) => localStorage.getItem('glon-offline-auth-v1:' + id), resetId), null);
    // Temporary password no longer works; final password works (API check).
    const oldTempLogin = await rawApi('POST', '/api/login',
      new URLSearchParams({ username: users.reset, password: pass.resetTemp }).toString(),
      { 'Content-Type': 'application/x-www-form-urlencoded', Origin: BASE });
    assert.equal(oldTempLogin.status, 401);
    const finalLogin = await rawApi('POST', '/api/login',
      new URLSearchParams({ username: users.reset, password: pass.resetFinal }).toString(),
      { 'Content-Type': 'application/x-www-form-urlencoded', Origin: BASE });
    assert.equal(finalLogin.status, 200);
    assert.equal(rErrors.filter((x) => /PAGEERR/.test(x)).length, 0, JSON.stringify(rErrors));
    await tctx.close(); await sctx.close(); await rctx.close();

    // Logs/Caddy access log must not contain any test password values.
    for (const logPath of [LOG_DIR + '/server.log',
                           LOG_DIR + '/access.log']) {
      if (!fs.existsSync(logPath)) continue;
      const raw = fs.readFileSync(logPath, 'utf8');
      for (const secret of [pass.normalOrig, pass.normalNew, pass.resetOrig, pass.resetTemp, pass.resetFinal, pass.otherOrig]) {
        assert(!raw.includes(secret), 'password leaked in ' + logPath);
      }
    }
    console.log('ACCOUNT_MANAGEMENT_UI_OK');
  } finally {
    for (const u of created) await teacherDisable(u);
    await browser.close();
  }
})().catch((e) => { console.error('FAILED', e && e.stack || e); process.exit(1); });
