#!/usr/bin/env node
/* TEACHER-UI-01 desktop/mobile browser acceptance against the isolated preview.
 * Default target: https://127.0.0.1:9503 (loopback isolated Caddy -> 9501).
 * Never touches production; teacher password is read from a private file and
 * is never printed. The preview database is the disposable 1000-student
 * synthetic fixture.
 */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const https = require('https');

const BASE = process.env.TUI_PREVIEW_BASE || 'https://127.0.0.1:9503';
const TEACHER_FILE = process.env.TUI_PREVIEW_TEACHER_FILE || '/var/tmp/glon-teacher-ui-01-preview/private-teacher.txt';
const FALLBACK_BASE = process.env.TUI_FALLBACK_BASE || BASE;
const FALLBACK_TEACHER_FILE = process.env.TUI_FALLBACK_TEACHER_FILE || TEACHER_FILE;
const EVIDENCE = process.env.TUI_EVIDENCE_DIR || path.resolve(__dirname, '../../docs/design/teacher-ui-01/evidence');
const teacherPw = fs.readFileSync(TEACHER_FILE, 'utf8').trim();
const fallbackTeacherPw = fs.readFileSync(FALLBACK_TEACHER_FILE, 'utf8').trim();
const stamp = Date.now().toString(36).slice(-6);
const username = 'uib' + stamp;
const username2 = 'uib' + stamp + 'x';
const display1 = 'UI Browser ' + stamp;
const display2 = 'UI Browser Renamed ' + stamp;
const tempPass = 'TempUI-' + stamp + '!';

fs.mkdirSync(EVIDENCE, { recursive: true });

function rawApi(method, apiPath, body, headers) {
  return new Promise((resolve, reject) => {
    const u = new URL(BASE + apiPath);
    const h = Object.assign({
      Authorization: 'Basic ' + Buffer.from('teacher:' + teacherPw).toString('base64'),
      Origin: BASE,
    }, headers || {});
    let data = null;
    if (body !== undefined && body !== null && body !== '') {
      data = typeof body === 'string' ? body : JSON.stringify(body);
      if (!h['Content-Type']) h['Content-Type'] = 'application/x-www-form-urlencoded';
      h['Content-Length'] = Buffer.byteLength(data);
    } else {
      h['Content-Length'] = '0';
    }
    const req = https.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search, method,
      headers: h, rejectUnauthorized: false,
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

async function teacherHash(password) {
  const r = await rawApi('POST', '/api/teacher/hash', new URLSearchParams({ password }).toString(),
    { 'Content-Type': 'application/x-www-form-urlencoded' });
  assert.equal(r.status, 200, JSON.stringify(r.body));
  return r.body;
}

async function createStudent(user, display, classId, password) {
  const h = await teacherHash(password);
  const q = new URLSearchParams({ username: user, display_name: display, class_id: String(classId) }).toString();
  const r = await rawApi('POST', '/api/teacher/students?' + q,
    new URLSearchParams({ salt: h.salt, hash: h.hash }).toString(),
    { 'Content-Type': 'application/x-www-form-urlencoded' });
  assert.equal(r.status, 201, JSON.stringify(r.body));
  return r.body;
}

async function createClass(name, courseId) {
  const q = new URLSearchParams({ name, course_id: courseId }).toString();
  const r = await rawApi('POST', '/api/teacher/classes?' + q, '');
  assert.equal(r.status, 201, JSON.stringify(r.body));
  return r.body;
}

function attachErrors(page, errors) {
  page.on('pageerror', (e) => errors.push('PAGEERR ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('CONSOLE ' + m.text().slice(0, 240)); });
}

function dialogController(page) {
  const state = { plan: null, log: [] };
  page.on('dialog', async (d) => {
    const plan = state.plan || { accept: true };
    state.plan = null;
    state.log.push({ type: d.type(), message: d.message(), defaultValue: d.defaultValue() });
    if (plan.accept === false) await d.dismiss();
    else await d.accept(plan.value !== undefined ? plan.value : (d.type() === 'prompt' ? d.defaultValue() : undefined));
  });
  return state;
}

async function waitText(page, selector, regex, timeout = 15000) {
  await page.waitForFunction(({ sel, src, flags }) => {
    const el = document.querySelector(sel);
    return !!el && new RegExp(src, flags).test(el.textContent || '');
  }, { sel: selector, src: regex.source, flags: regex.flags }, { timeout });
}

async function main() {
  const meta = JSON.parse(fs.readFileSync('/var/tmp/glon-teacher-ui-01-preview/synthetic-meta.json', 'utf8'));
  const classesRes = await rawApi('GET', '/api/teacher/classes');
  assert.equal(classesRes.status, 200);
  const classes = classesRes.body.classes.filter((c) => c.status === 'active');
  assert(classes.length >= 2, 'need at least two active classes');
  const classA = classes.find((c) => c.course_id === 'cantonese-foundations') || classes[0];
  const classB = classes.find((c) => c.course_id !== classA.course_id) || classes.find((c) => c.id !== classA.id);
  assert(classA && classB && classA.id !== classB.id);

  const createdStudent = await createStudent(username, display1, classA.id, 'InitPass-' + stamp + '!');
  const longUsername = 'uilong' + stamp;
  const longDisplay = '界'.repeat(20) + 'X'.repeat(36);
  const createdLong = await createStudent(longUsername, longDisplay, classA.id, 'LongPass-' + stamp + '!');
  const disposableClassName = 'UI Browser Class ' + stamp;
  const createdClass = await createClass(disposableClassName, 'cantonese-foundations');
  const uiClassName = 'UI Form Class ' + stamp;
  const statsRes = await rawApi('GET', '/api/teacher/students?status=active&per_page=1&page=1');
  assert.equal(statsRes.status, 200);
  const stats = statsRes.body;

  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--enable-precise-memory-info'] });
  const errors = [];
  const metrics = {};
  try {
    // ---- Desktop acceptance ------------------------------------------------
    const dctx = await browser.newContext({
      ignoreHTTPSErrors: true,
      httpCredentials: { username: 'teacher', password: teacherPw },
      viewport: { width: 1440, height: 950 },
    });
    const page = await dctx.newPage();
    attachErrors(page, errors);
    const dialogs = dialogController(page);

    const t0 = Date.now();
    await page.goto(BASE + '/classroom/teacher.html', { waitUntil: 'networkidle' });
    await waitText(page, '#overview-status', /Classroom summary loaded/, 20000);
    metrics['overviewNetworkIdleMs'] = Date.now() - t0;
    assert((await page.locator('.sidenav button').count()) === 4, 'four sections');
    assert(/^\d+$/.test((await page.locator('#ov-active-students').innerText()).trim()));
    assert.equal(Number((await page.locator('#ov-active-students').innerText()).trim()), stats.active, 'overview active count matches API');
    assert.equal(Number((await page.locator('#ov-other-accounts').innerText()).trim()), stats.total - stats.active, 'overview other count matches API');
    await page.screenshot({ path: path.join(EVIDENCE, 'desktop-overview.png'), fullPage: true });

    await page.click('.sidenav button[data-section="students"]');
    await waitText(page, '#students-status', /Showing/);
    assert.equal(await page.locator('#students-rows tr').count(), 25, 'default page size 25');
    assert.equal(await page.locator('#students-rows button.manage-btn').count(), 25, 'one Manage button per row');
    const activeBadges = await page.locator('#students-rows .badge').allInnerTexts();
    assert(activeBadges.every((x) => x.trim() === 'active'), 'active filter hides archived/quarantined');
    await page.screenshot({ path: path.join(EVIDENCE, 'desktop-students.png'), fullPage: true });

    // Pagination and page-size choices.
    const firstPageFirstUser = await page.locator('#students-rows tr').first().locator('td').nth(1).innerText();
    await page.click('#students-next');
    await waitText(page, '#students-page-info', /Page 2 of/);
    await waitText(page, '#students-status', /Showing 26/);
    const secondPageFirstUser = await page.locator('#students-rows tr').first().locator('td').nth(1).innerText();
    assert.notEqual(firstPageFirstUser, secondPageFirstUser, 'page 2 rows differ');
    const secondPageDisplay = await page.locator('#students-rows tr').first().locator('td').nth(0).innerText();
    await page.locator('#students-rows button.manage-btn').first().click();
    await page.waitForFunction(() => {
      const p = document.querySelector('#student-panel');
      return p && !p.hidden && p.classList.contains('open');
    });
    assert((await page.locator('#student-panel-title').innerText()).trim() === secondPageDisplay.trim(), 'page 2 Manage opens the selected student');
    await page.click('#student-panel-close');
    await page.waitForFunction(() => document.querySelector('#student-panel').hidden);
    await page.selectOption('#student-per-page', '100');
    await waitText(page, '#students-status', /Showing 1–100/);
    assert.equal(await page.locator('#students-rows tr').count(), 100, '100-row page');
    await page.selectOption('#student-per-page', '50');
    await waitText(page, '#students-status', /Showing 1–50/);
    assert.equal(await page.locator('#students-rows tr').count(), 50, '50-row page');
    await page.selectOption('#student-per-page', '25');
    await waitText(page, '#students-status', /Showing 1–25/);

    // Sort via column header and mobile sort controls.
    await page.click('.sort-btn[data-sort="display_name"]');
    await waitText(page, '#students-page-info', /Page 1 of/);
    await page.waitForFunction(() => {
      const th = document.querySelector('.sort-btn[data-sort="display_name"]').closest('th');
      return th && th.getAttribute('aria-sort') === 'ascending';
    });
    await page.click('.sort-btn[data-sort="display_name"]');
    await page.waitForFunction(() => {
      const th = document.querySelector('.sort-btn[data-sort="display_name"]').closest('th');
      return th && th.getAttribute('aria-sort') === 'descending';
    });

    // Filters and search.
    await page.selectOption('#student-status-filter', 'inactive');
    await waitText(page, '#students-status', /Showing/);
    const inactiveBadges = await page.locator('#students-rows .badge').allInnerTexts();
    assert(inactiveBadges.length > 0 && inactiveBadges.every((x) => x.trim() !== 'active'), 'inactive filter shows quarantined/archived only');
    await page.selectOption('#student-status-filter', 'active');
    await waitText(page, '#students-status', /Showing/);
    const classBValue = String(classB.id);
    await page.selectOption('#student-class-filter', classBValue);
    await waitText(page, '#students-status', /Showing/);
    const classCells = await page.locator('#students-rows tr').evaluateAll((rows) => rows.map((r) => r.children[3].textContent));
    assert(classCells.every((x) => x.includes(classB.name)), 'class filter applies');
    await page.selectOption('#student-course-filter', classB.course_id);
    await waitText(page, '#students-status', /Showing/);
    await page.click('#student-clear-filters');
    await waitText(page, '#students-status', /Showing 1–25/);
    assert.equal(await page.inputValue('#student-search'), '');
    assert.equal(await page.inputValue('#student-status-filter'), 'active');
    await page.fill('#student-search', username);
    await page.press('#student-search', 'Enter');
    await waitText(page, '#students-status', /of 1 matching/);
    assert.equal(await page.locator('#students-rows tr').count(), 1);
    assert((await page.locator('#students-rows tr').innerText()).includes(display1));

    // Open student detail panel and exercise all management sections.
    await page.click('#students-rows button.manage-btn');
    await page.waitForFunction(() => {
      const p = document.querySelector('#student-panel');
      return p && !p.hidden && p.classList.contains('open');
    });
    const panelText = await page.locator('#student-panel').innerText();
    for (const h of ['Account details', 'Reset password', 'Account status', 'Primary class', 'Supplementary self-study access']) {
      assert(panelText.includes(h), 'panel section ' + h);
    }
    await page.screenshot({ path: path.join(EVIDENCE, 'desktop-student-panel.png'), fullPage: true });

    // Edit display name (no username change => no confirm).
    await page.fill('#edit-display-name', display2);
    await page.click('#student-panel button:has-text("Save details")');
    await waitText(page, '#panel-status', /Account details updated/);
    await page.waitForFunction((d) => {
      const p = document.querySelector('#student-panel');
      return p && p.textContent.includes(d);
    }, display2);
    assert((await page.locator('#students-rows tr').innerText()).includes(display2), 'list refreshed after edit');

    // Edit username (disruptive => confirm).
    await page.fill('#edit-username', username2);
    dialogs.plan = { accept: true };
    await page.click('#student-panel button:has-text("Save details")');
    await waitText(page, '#panel-status', /Account details updated/);
    assert(dialogs.log[dialogs.log.length - 1].type === 'confirm');
    assert(/Change the login username/.test(dialogs.log[dialogs.log.length - 1].message));
    await page.waitForFunction((u) => (document.querySelector('#student-panel-sub') || {}).textContent.includes(u), username2);
    assert.equal(dialogs.plan, null);
    await page.fill('#student-search', username2);
    await page.press('#student-search', 'Enter');
    await waitText(page, '#students-status', /of 1 matching/);

    // Password reset validation + confirmed reset.
    await page.fill('#reset-password', 'short');
    await page.click('#reset-password-btn');
    await waitText(page, '#panel-status', /8–128 bytes/);
    await page.fill('#reset-password', tempPass);
    dialogs.plan = { accept: true };
    await page.click('#reset-password-btn');
    await waitText(page, '#panel-status', /Temporary password set/);
    assert(/temporary password/i.test(dialogs.log[dialogs.log.length - 1].message));
    assert(!(await page.locator('body').innerText()).includes(tempPass), 'temporary password never rendered');

    // Disable account; active default hides it; inactive filter reveals it.
    dialogs.plan = { accept: true };
    await page.click('#toggle-status-btn');
    await waitText(page, '#panel-status', /Account disabled/);
    await page.waitForFunction((u) => (document.querySelector('#student-panel-sub') || {}).textContent.includes('quarantined'), username2);
    await page.click('#student-panel-close');
    await page.waitForFunction(() => document.querySelector('#student-panel').hidden);
    await page.fill('#student-search', username2);
    await page.press('#student-search', 'Enter');
    await waitText(page, '#students-status', /of 0 matching/);
    assert((await page.locator('#students-rows').innerText()).includes('No students match'));
    await page.selectOption('#student-status-filter', 'inactive');
    await waitText(page, '#students-status', /of 1 matching/);
    assert((await page.locator('#students-rows .badge').innerText()).trim() === 'quarantined');
    await page.click('#students-rows button.manage-btn');
    await page.waitForFunction(() => !document.querySelector('#student-panel').hidden);
    dialogs.plan = { accept: true };
    await page.click('#toggle-status-btn');
    await waitText(page, '#panel-status', /Account enabled/);
    await page.waitForFunction(() => (document.querySelector('#student-panel-sub') || {}).textContent.includes('active'));
    await page.click('#student-panel-close');
    await page.waitForFunction(() => document.querySelector('#student-panel').hidden);

    // Back to active filter and reopen the student.
    await page.selectOption('#student-status-filter', 'active');
    await waitText(page, '#students-status', /of 1 matching/);
    await page.click('#students-rows button.manage-btn');
    await page.waitForFunction(() => !document.querySelector('#student-panel').hidden);

    // Primary class assignment (disruptive confirm), then supplementary grant/revoke.
    await page.selectOption('#assign-class-select', String(classB.id));
    dialogs.plan = { accept: true };
    await page.click('#assign-class-btn');
    await waitText(page, '#panel-status', /Primary class updated/);
    assert(/Change .* primary class/.test(dialogs.log[dialogs.log.length - 1].message));
    await page.waitForFunction((name) => (document.querySelector('#student-panel-body') || {}).textContent.includes(name), classB.name);

    const grantCourse = classA.course_id;
    const grantLabel = grantCourse === 'cantonese-foundations' ? 'Cantonese Foundations' : 'Mandarin Edition';
    await page.selectOption('#supplementary-grant-select', grantCourse);
    dialogs.plan = { accept: true };
    await page.click('#supplementary-grant-btn');
    await waitText(page, '#panel-status', /Supplementary access granted/);
    await page.waitForFunction((lbl) => {
      const el = document.querySelector('#supplementary-list');
      return el && el.textContent.includes(lbl) && el.querySelector('button');
    }, grantLabel);
    await page.screenshot({ path: path.join(EVIDENCE, 'desktop-student-panel-actions.png'), fullPage: true });
    dialogs.plan = { accept: true };
    await page.click('#supplementary-list .grant-item:has-text("' + grantLabel + '") button');
    await waitText(page, '#panel-status', /revoked/);
    await page.waitForFunction((lbl) => {
      const el = document.querySelector('#supplementary-list');
      return el && !el.textContent.includes(lbl) || (el && el.textContent.includes('No supplementary grants'));
    }, grantLabel);

    // End enrolment (confirm) and reassign to original class.
    dialogs.plan = { accept: true };
    await page.click('#end-enrolment-btn');
    await waitText(page, '#panel-status', /Enrolment ended/);
    await page.waitForFunction(() => (document.querySelector('#student-panel-body') || {}).textContent.includes('Unassigned'));
    await page.selectOption('#assign-class-select', String(classA.id));
    dialogs.plan = { accept: true };
    await page.click('#assign-class-btn');
    await waitText(page, '#panel-status', /Primary class updated/);
    await page.click('#student-panel-close');
    await page.waitForFunction(() => document.querySelector('#student-panel').hidden);

    // Classes section: existing disposable class, rename, archive/reactivate;
    // create another through the UI form.
    await page.click('.sidenav button[data-section="classes"]');
    await waitText(page, '#classes-status', /classes/);
    const classRow = page.locator('#class-rows tr', { hasText: disposableClassName });
    await classRow.waitFor();
    dialogs.plan = { accept: true, value: 'UI Renamed Class ' + stamp };
    await classRow.locator('button', { hasText: 'Rename' }).click();
    assert.equal(dialogs.log[dialogs.log.length - 1].type, 'prompt');
    const renamedRow = page.locator('#class-rows tr', { hasText: 'UI Renamed Class ' + stamp });
    await renamedRow.waitFor();
    dialogs.plan = { accept: true };
    await renamedRow.locator('button', { hasText: 'Archive' }).click();
    await page.waitForFunction((name) => {
      const row = [...document.querySelectorAll('#class-rows tr')].find((tr) => tr.textContent.includes(name));
      return row && row.textContent.includes('archived');
    }, 'UI Renamed Class ' + stamp);
    dialogs.plan = { accept: true };
    await page.locator('#class-rows tr', { hasText: 'UI Renamed Class ' + stamp }).locator('button', { hasText: 'Reactivate' }).click();
    await page.waitForFunction((name) => {
      const row = [...document.querySelectorAll('#class-rows tr')].find((tr) => tr.textContent.includes(name));
      return row && row.querySelector('button') && [...row.querySelectorAll('button')].some((b) => b.textContent === 'Archive');
    }, 'UI Renamed Class ' + stamp);
    await page.click('#sec-classes details summary');
    await page.fill('#new-class-name', uiClassName);
    const editionValues = await page.locator('#new-class-course option').evaluateAll((opts) => opts.map((o) => o.value));
    await page.selectOption('#new-class-course', editionValues[0]);
    await page.click('#create-class button[type="submit"]');
    await waitText(page, '#create-class-status', /Created class/);
    await page.locator('#class-rows tr', { hasText: uiClassName }).waitFor();
    await page.screenshot({ path: path.join(EVIDENCE, 'desktop-classes.png'), fullPage: true });

    // Progress section: paging, search, filter and per-page controls.
    await page.click('.sidenav button[data-section="progress"]');
    await waitText(page, '#progress-status', /Showing/);
    const pRows = await page.locator('#progress-rows tr').count();
    assert(pRows > 0 && pRows <= 25, 'progress default 25 rows');
    await page.fill('#progress-search', 'stu0001');
    await page.press('#progress-search', 'Enter');
    await waitText(page, '#progress-status', /of 1 active students/);
    assert.equal(await page.locator('#progress-rows tr').count(), 1);
    await page.fill('#progress-search', '');
    await page.press('#progress-search', 'Enter');
    await waitText(page, '#progress-status', /Showing 1–25/);
    const progressClassValues = await page.locator('#progress-class-filter option').evaluateAll((opts) => opts.map((o) => o.value).filter(Boolean));
    await page.selectOption('#progress-class-filter', progressClassValues[0]);
    await waitText(page, '#progress-status', /Showing/);
    await page.selectOption('#progress-per-page', '50');
    await page.waitForFunction(() => /Showing 1–/.test((document.querySelector('#progress-status') || {}).textContent || '') && document.querySelectorAll('#progress-rows tr').length <= 50);
    await page.screenshot({ path: path.join(EVIDENCE, 'desktop-progress.png'), fullPage: true });

    // Browser performance/memory observations at the 1000-student preview.
    metrics.pageMetrics = await page.evaluate(() => {
      const nav = performance.getEntriesByType('navigation')[0] || {};
      const res = performance.getEntriesByType('resource').filter((r) => r.name.includes('/api/teacher/'));
      const heap = performance.memory || {};
      return {
        userAgent: navigator.userAgent,
        viewport: { width: innerWidth, height: innerHeight },
        domNodes: document.getElementsByTagName('*').length,
        jsHeapUsedBytes: heap.usedJSHeapSize || null,
        jsHeapTotalBytes: heap.totalJSHeapSize || null,
        jsHeapLimitBytes: heap.jsHeapSizeLimit || null,
        navigationDurationMs: Math.round(nav.duration || 0),
        teacherApiResources: res.map((r) => ({ name: r.name.replace(location.origin, ''), durationMs: Math.round(r.duration), transferSize: r.transferSize })),
      };
    });
    metrics.syntheticPopulation = meta.count;
    await dctx.close();

    // ---- Classic fallback dashboard remains available ----------------------
    const fctx = await browser.newContext({
      ignoreHTTPSErrors: true,
      httpCredentials: { username: 'teacher', password: fallbackTeacherPw },
      viewport: { width: 1280, height: 900 },
    });
    const fp = await fctx.newPage();
    attachErrors(fp, errors);
    await fp.goto(FALLBACK_BASE + '/classroom/progress.html', { waitUntil: 'domcontentloaded' });
    await fp.waitForSelector('#manage-rows tr', { timeout: 20000 });
    await waitText(fp, '#manage-status', /Showing|active|students/i, 15000);
    assert((await fp.title()).includes('teacher progress'));
    assert((await fp.locator('#manage-rows tr').count()) > 0, 'classic dashboard student rows render');
    metrics.fallbackBase = FALLBACK_BASE;
    metrics.fallbackRows = await fp.locator('#manage-rows tr').count();
    await fp.screenshot({ path: path.join(EVIDENCE, 'desktop-fallback-progress.png') });
    await fctx.close();

    // ---- Mobile responsive acceptance --------------------------------------
    const mctx = await browser.newContext({
      ignoreHTTPSErrors: true,
      httpCredentials: { username: 'teacher', password: teacherPw },
      viewport: { width: 390, height: 844 }, isMobile: true, deviceScaleFactor: 2,
    });
    const mp = await mctx.newPage();
    attachErrors(mp, errors);
    const mdialogs = dialogController(mp);
    await mp.goto(BASE + '/classroom/teacher.html#students', { waitUntil: 'networkidle' });
    await waitText(mp, '#students-status', /Showing/, 20000);
    assert.equal(await mp.locator('#students-rows tr').count(), 25);
    const layout = await mp.evaluate(() => {
      const thead = document.querySelector('#students-table thead');
      const row = document.querySelector('#students-rows tr');
      const btn = document.querySelector('#students-rows .manage-btn');
      const tableWrap = document.querySelector('#students-table').closest('.table-wrap');
      return {
        theadDisplay: getComputedStyle(thead).display,
        rowDisplay: getComputedStyle(row).display,
        btnVisible: !!(btn && btn.offsetWidth && btn.offsetHeight),
        horizontalOverflow: document.documentElement.scrollWidth - window.innerWidth,
        tableWrapBorder: getComputedStyle(tableWrap).borderTopWidth,
        navWrap: getComputedStyle(document.querySelector('.sidenav')).display,
      };
    });
    assert.equal(layout.theadDisplay, 'none', 'mobile hides table header');
    assert.equal(layout.rowDisplay, 'block', 'mobile rows are cards');
    assert(layout.btnVisible, 'mobile Manage button visible');
    assert(layout.horizontalOverflow <= 2, 'no horizontal page overflow: ' + layout.horizontalOverflow);
    metrics.mobileLayout = layout;
    await mp.screenshot({ path: path.join(EVIDENCE, 'mobile-students.png') });

    await mp.fill('#student-search', username2);
    await mp.press('#student-search', 'Enter');
    await waitText(mp, '#students-status', /of 1 matching/);
    await mp.click('#students-rows button.manage-btn');
    await mp.waitForFunction(() => {
      const p = document.querySelector('#student-panel');
      return p && !p.hidden && p.classList.contains('open');
    });
    const mobilePanel = await mp.evaluate(() => {
      const p = document.querySelector('#student-panel').getBoundingClientRect();
      return { width: Math.round(p.width), height: Math.round(p.height), viewportWidth: window.innerWidth };
    });
    assert(mobilePanel.width >= mobilePanel.viewportWidth - 2, 'mobile panel full width');
    await mp.screenshot({ path: path.join(EVIDENCE, 'mobile-student-panel.png'), fullPage: false });
    await mp.click('#student-panel-close');
    await mp.waitForFunction(() => document.querySelector('#student-panel').hidden);

    // Long unbroken Unicode name at a narrow 320px viewport: no horizontal
    // page widening; the row wraps and the detail panel remains reachable.
    await mp.setViewportSize({ width: 320, height: 720 });
    await mp.fill('#student-search', longUsername);
    await mp.press('#student-search', 'Enter');
    await waitText(mp, '#students-status', /of 1 matching/);
    await waitText(mp, '#students-rows', new RegExp('界'));
    const longLayout = await mp.evaluate(() => {
      const row = document.querySelector('#students-rows tr');
      const cell = row.children[0];
      const viewport = window.innerWidth;
      const r = row.getBoundingClientRect();
      return {
        viewport,
        docOverflow: document.documentElement.scrollWidth - viewport,
        bodyOverflow: document.body.scrollWidth - viewport,
        rowRight: Math.round(r.right),
        rowDisplay: getComputedStyle(row).display,
        cellScroll: cell.scrollWidth,
        cellClient: cell.clientWidth,
        textLen: cell.textContent.length,
      };
    });
    assert(longLayout.docOverflow <= 2 && longLayout.bodyOverflow <= 2, 'long Unicode name must not widen mobile page: ' + JSON.stringify(longLayout));
    assert(longLayout.rowRight <= longLayout.viewport + 1, 'long student row stays inside viewport: ' + JSON.stringify(longLayout));
    assert(longLayout.rowDisplay === 'block', 'mobile long-name row remains a card');
    assert(longLayout.cellScroll <= longLayout.cellClient + 2, 'long name wraps inside its cell: ' + JSON.stringify(longLayout));
    metrics.longNameMobile = longLayout;
    await mp.screenshot({ path: path.join(EVIDENCE, 'mobile-long-unicode-name.png') });

    await mp.click('#students-rows button.manage-btn');
    await mp.waitForFunction(() => {
      const p = document.querySelector('#student-panel');
      return p && !p.hidden && p.classList.contains('open');
    });
    await mp.waitForTimeout(350);
    const longPanel = await mp.evaluate(() => {
      const panel = document.querySelector('#student-panel').getBoundingClientRect();
      const close = document.querySelector('#student-panel-close').getBoundingClientRect();
      const title = document.querySelector('#student-panel-title');
      return {
        panelLeft: Math.round(panel.left),
        panelRight: Math.round(panel.right),
        panelWidth: Math.round(panel.width),
        viewportWidth: window.innerWidth,
        closeLeft: Math.round(close.left),
        closeRight: Math.round(close.right),
        closeTop: Math.round(close.top),
        closeVisible: !!document.querySelector('#student-panel-close').offsetWidth,
        docOverflow: document.documentElement.scrollWidth - window.innerWidth,
        titleScroll: title.scrollWidth,
        titleClient: title.clientWidth,
      };
    });
    assert(longPanel.closeVisible && longPanel.closeLeft >= 0 && longPanel.closeRight <= longPanel.viewportWidth + 1, 'panel close button remains reachable: ' + JSON.stringify(longPanel));
    assert(longPanel.panelLeft >= -1 && longPanel.panelRight <= longPanel.viewportWidth + 1, 'panel stays on-screen: ' + JSON.stringify(longPanel));
    assert(longPanel.docOverflow <= 2, 'opening panel with long Unicode name does not widen page: ' + JSON.stringify(longPanel));
    metrics.longNamePanelMobile = longPanel;
    await mp.screenshot({ path: path.join(EVIDENCE, 'mobile-long-unicode-name-panel.png') });
    await mp.click('#student-panel-close');
    await mctx.close();

    assert.equal(errors.filter((x) => x.startsWith('PAGEERR')).length, 0, JSON.stringify(errors));
    assert.equal(errors.filter((x) => x.startsWith('CONSOLE')).length, 0, JSON.stringify(errors));
    metrics.errors = errors;
    metrics.dialogsObserved = dialogs.log.length;
    metrics.disposableStudent = createdStudent.id;
    metrics.disposableLongStudent = createdLong.id;
    metrics.disposableClass = createdClass.id;
    fs.writeFileSync(path.join(EVIDENCE, 'browser-metrics.json'), JSON.stringify(metrics, null, 2) + '\n');
    console.log('BROWSER_METRICS ' + JSON.stringify(metrics, null, 2));
    console.log('TEACHER_UI_BROWSER_OK');
  } finally {
    await browser.close();
  }
}

main().catch((e) => { console.error('TEACHER_UI_BROWSER_FAILED:', e && e.stack || e); process.exit(1); });
