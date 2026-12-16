#!/usr/bin/env node
/* Integrated-premium browser acceptance for GL-LANGUAGES-MANDARIN-03.
 * Exercises the actual /courses/mandarin/ edition under the Pilot-12 isolated
 * preview: teacher grant, Simplified-Chinese account UI, real four-lesson
 * course/audio/narration, full lesson completion, server sync under the
 * Mandarin course, unchanged English progress, concurrent devices, offline
 * study/sync, revoke/regrant, shared-device privacy across editions,
 * self-service password change and teacher temporary-password recovery.
 */
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const https = require('https');

const BASE = (process.env.CLASS_PREVIEW_BASE || 'https://127.0.0.1:9499').replace(/\/$/, '');
const TEACHER_FILE = process.env.CLASS_PREVIEW_TEACHER_FILE || '/var/tmp/glon-class-enrolment-01-preview/private-teacher.txt';
const EVIDENCE_DIR = process.env.CLASS_MANDARIN_EVIDENCE || '';
const teacherPw = fs.readFileSync(TEACHER_FILE, 'utf8').trim();
const stamp = Date.now().toString(36).slice(-6);
const user = 'marui' + stamp;
const pass = 'MarUI-' + stamp + '!';
const display = 'Mar UI ' + stamp;
const user2 = 'maruib' + stamp;
const pass2 = 'MarUB-' + stamp + '!';
const display2 = 'Mar UB ' + stamp;
const COURSE = 'yue-for-mandarin-01';
const LESSON1 = 'mandarin-01-day-01';
const LESSON2 = 'mandarin-02-day-01';
let checks = 0;
function ok(cond, msg) { if (!cond) throw new Error('ASSERT: ' + msg); checks++; console.log('PASS:', msg); }

function rawRequest(method, path, opts = {}) {
  return new Promise((resolve, reject) => {
    const u = new URL(BASE + path);
    const h = Object.assign({}, opts.headers || {});
    if (opts.teacher) h.Authorization = 'Basic ' + Buffer.from('teacher:' + teacherPw).toString('base64');
    else if (opts.student) h.Authorization = 'Basic ' + Buffer.from('canto:test').toString('base64');
    if (opts.teacher) h.Origin = BASE;
    let body = null;
    if (opts.form !== undefined && opts.form !== null) {
      body = typeof opts.form === 'string' ? opts.form : new URLSearchParams(opts.form).toString();
      h['Content-Type'] = 'application/x-www-form-urlencoded';
      h['Content-Length'] = Buffer.byteLength(body);
    }
    const req = https.request({ hostname: u.hostname, port: u.port, path: u.pathname + u.search, method, headers: h, rejectUnauthorized: false }, (res) => {
      const chunks = [];
      res.on('data', (d) => chunks.push(d));
      res.on('end', () => {
        const buf = Buffer.concat(chunks);
        resolve({ status: res.statusCode, headers: res.headers, buffer: buf, text: buf.toString('utf8') });
      });
    });
    req.on('error', reject);
    if (body !== null) req.write(body);
    req.end();
  });
}
function rawTeacher(method, path, params, form) {
  const q = params ? ('?' + new URLSearchParams(params)) : '';
  return rawRequest(method, path + q, { teacher: true, form: form === undefined ? null : form }).then((r) => {
    let body = r.text;
    try { body = body ? JSON.parse(body) : null; } catch (_) {}
    return { status: r.status, body, raw: r.text };
  });
}
async function createStudent(username, displayName, password) {
  const h = await rawTeacher('POST', '/api/teacher/hash', null, new URLSearchParams({ password }));
  assert.equal(h.status, 200, JSON.stringify(h));
  const r = await rawTeacher('POST', '/api/teacher/students', { username, display_name: displayName },
    new URLSearchParams({ salt: h.body.salt, hash: h.body.hash }));
  assert.equal(r.status, 201, JSON.stringify(r));
  return r.body;
}
async function grantMandarin(username) {
  const r = await rawTeacher('POST', '/api/teacher/supplementary', { username, action: 'grant', course_id: COURSE }, '');
  assert.equal(r.status, 201, 'grant Mandarin: ' + JSON.stringify(r));
  return r.body;
}
async function revokeMandarin(username) {
  return await rawTeacher('POST', '/api/teacher/supplementary', { username, action: 'revoke', course_id: COURSE }, '');
}
async function cleanup() {
  for (const u of [user, user2]) {
    try { await revokeMandarin(u); } catch (_) {}
    try { await rawTeacher('POST', '/api/teacher/manage', { username: u, action: 'disable' }, ''); } catch (_) {}
  }
}

function studentContext(browser, extra = {}) {
  return browser.newContext(Object.assign({
    ignoreHTTPSErrors: true,
    viewport: { width: 1280, height: 900 },
    httpCredentials: { username: 'canto', password: 'test' },
    serviceWorkers: 'block'
  }, extra));
}
async function waitCloud(page) {
  await page.waitForFunction(() => window.Cloud && window.Cloud.access, null, { timeout: 20000 });
}
async function loginOn(page, path, username, password, waitSignedIn = true) {
  await page.goto(BASE + path, { waitUntil: 'load' });
  await waitCloud(page);
  const alreadyState = await page.evaluate(() => {
    const a = window.Cloud.access();
    return { signedIn: a.signedIn, mustChangePassword: a.mustChangePassword, locked: a.locked };
  });
  if (alreadyState.signedIn || (alreadyState.mustChangePassword && !waitSignedIn)) return;
  await page.locator('#cloud-slot input[autocomplete="username"]').waitFor({ timeout: 15000 });
  await page.locator('#cloud-slot input[autocomplete="username"]').fill(username);
  await page.locator('#cloud-slot input[type="password"]').fill(password);
  await Promise.all([
    page.waitForNavigation({ waitUntil: 'load' }).catch(() => {}),
    page.locator('#cloud-slot form button').click()
  ]);
  await waitCloud(page);
  if (waitSignedIn) {
    await page.waitForFunction(() => window.Cloud.access().signedIn === true, null, { timeout: 20000 });
    await page.waitForFunction(() => {
      const s = window.Cloud.status ? window.Cloud.status() : '';
      return s.includes('Cloud progress loaded') || s.includes('已加载云端进度');
    }, null, { timeout: 20000 });
  } else {
    await page.waitForFunction(() => {
      const a = window.Cloud.access();
      return a.mustChangePassword === true || a.signedIn === true;
    }, null, { timeout: 20000 });
  }
  await page.waitForTimeout(500);
}
async function logoutOn(page) {
  await page.locator('#cloud-slot button', { hasText: /退出登录|Sign out/ }).click();
  await page.waitForFunction(() => window.Cloud && window.Cloud.access && window.Cloud.access().signedIn === false, null, { timeout: 10000 });
  await page.waitForTimeout(300);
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
async function waitSynced(page) {
  await page.evaluate(() => Cloud.syncNow());
  await page.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 25000 });
  await page.waitForTimeout(250);
}
async function cardInfo(frame) {
  return await frame.evaluate(() => {
    const root = document.querySelector('#glon-root');
    if (!root) return { missing: true };
    const q = (s) => { const el = root.querySelector(s); return el ? el.textContent.trim() : ''; };
    return {
      progress: q('.progress'),
      teacher: q('.teacher'),
      target: q('.target'),
      jyutping: q('.jyutping'),
      bar: q('.narration-bar'),
      barButtons: [...root.querySelectorAll('.narration-bar button')].map((b) => ({
        text: b.textContent.trim(), aria: b.getAttribute('aria-label'), target: b.hasAttribute('data-narration-target')
      })),
      text: root.innerText,
      audios: [...root.querySelectorAll('[data-glon-event="audio-play"]')].map((e) => e.getAttribute('data-glon-value')),
      buttons: [...root.querySelectorAll('button')].map((b) => ({ text: b.textContent.trim(), ev: b.getAttribute('data-glon-event') })),
      complete: !!root.querySelector('.card.complete'),
    };
  });
}
async function advance(page, frame) {
  const info = await cardInfo(frame);
  if (info.complete) return;
  if (info.buttons.some((b) => b.ev === 'next')) {
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="next"]').click());
  } else if (info.buttons.some((b) => b.ev === 'reveal')) {
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
    await page.waitForTimeout(120);
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="next"]').click());
  } else {
    const okClick = await frame.evaluate(() => {
      const b = [...document.querySelectorAll('#glon-root button')].find((x) => /继续/.test(x.textContent));
      if (b) { b.click(); return true; }
      return false;
    });
    assert(okClick, 'advance control present on ' + info.progress + ' ' + info.text.slice(0, 120));
  }
  await page.waitForTimeout(110);
}
async function assembleBuild(page, frame, tokens) {
  for (const token of tokens) {
    const clicked = await frame.evaluate((surface) => {
      const tile = [...document.querySelectorAll('#glon-root .build-bank .build-tile')]
        .find((el) => el.dataset.buildSurface === surface);
      if (!tile) return false;
      tile.click(); return true;
    }, token);
    assert(clicked, 'build tile present: ' + token);
    await page.waitForTimeout(50);
  }
  const feedback = await frame.locator('#glon-root .build-feedback').innerText();
  assert(feedback.includes('✓ 顺序正确。'), 'build order accepted: ' + feedback);
}
async function openMandarinLesson(page, lessonId) {
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().waitFor({ timeout: 15000 });
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(1100);
  const frame = page.frames().find((f) => f.url().includes('/courses/mandarin/preview.html') && f.url().includes(lessonId));
  assert(frame, 'Mandarin lesson iframe opened: ' + lessonId);
  await frame.locator('#goals-screen').waitFor({ timeout: 15000 });
  return frame;
}

async function completeLesson1(page, frame) {
  const goals = await frame.locator('#goals-screen').innerText();
  for (const zh of ['会话目标', '语法目标', '用粤语打招呼', '开始']) ok(goals.includes(zh), 'Mandarin goals Simplified Chinese: ' + zh);
  for (const en of ['Conversational Goals', 'Grammar Goals', 'Start']) ok(!goals.includes(en), 'Mandarin goals no English: ' + en);
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(400);
  const builds = {
    19: { tokens: ['我', '叫', '小明'], target: '我叫小明。' },
    26: { tokens: ['我', '係', '香港人'], target: '我係香港人。' },
    33: { tokens: ['我', '識講', '少少', '廣東話'], target: '我識講少少廣東話。' },
  };
  const englishUI = ['New expression', 'Listen first', 'Recall from the English cue', 'Explanation',
    'Build the sentence', 'Use these words', 'Show the answer', 'Show the sentence',
    'I remembered it', 'Character exploration', 'Lesson complete', 'Start again',
    'Conversational Goals', 'Grammar Goals', 'Lesson goals', 'Ready',
    'Teaching narration', 'Replay all', 'Play narration'];
  let sawBuild = 0;
  for (let n = 1; n <= 40; n++) {
    await frame.locator('#glon-root .card').first().waitFor({ timeout: 6000 });
    let info = await cardInfo(frame);
    ok(info.progress === `卡片 ${n} / 40`, `Mandarin lesson card ${n}/40`);
    ok(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), `Mandarin card ${n} narration bar Simplified Chinese`);
    for (const en of englishUI) assert(!info.text.includes(en), `card ${n} untranslated English UI: ${en}`);
    if ([1, 14, 27, 35].includes(n)) ok(info.teacher === '讲解', `Mandarin card ${n} label Simplified (讲解)`);
    if (n === 40) ok(info.teacher === '复习', 'Mandarin review card label Simplified (复习)');
    if (builds[n]) {
      ok(info.teacher === '组装句子。', `Mandarin build card ${n} label Simplified`);
      await assembleBuild(page, frame, builds[n].tokens);
      sawBuild++;
      await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
      await page.waitForTimeout(160);
      info = await cardInfo(frame);
      ok(info.target === builds[n].target, `Mandarin build card ${n} target revealed: ${builds[n].target}`);
    }
    if (n === 1) {
      // Card 2 is introduced next; before advancing also confirm dark mode toggle.
      await frame.locator('#settings-btn').click();
      const settings = await frame.locator('#settings').innerText();
      ok(settings.includes('普通话讲解') && settings.includes('粤语示范') && settings.includes('深色模式'), 'Mandarin lesson settings Simplified Chinese');
      await frame.locator('#theme-toggle').check();
      await page.waitForTimeout(150);
      ok(await frame.evaluate(() => document.documentElement.getAttribute('data-theme') === 'dark'), 'Mandarin lesson dark mode applies');
      await frame.locator('#theme-toggle').uncheck();
      await frame.locator('#settings-done').click();
      await page.waitForTimeout(100);
    }
    if (n === 2) {
      ok(info.target === '你好' && info.jyutping === 'nei5 hou2', 'Mandarin card 2 real target and Jyutping');
      ok(info.bar.includes('重听粤语'), 'Mandarin card 2 offers independent Cantonese replay');
      const before = page.url();
      const targetReq = page.waitForRequest((r) => r.url().includes('fsi-01-01-1.wav'), { timeout: 3500 }).catch(() => null);
      const narrationBefore = await frame.evaluate(() => (window.narrationAudio && window.narrationAudio.src) || '');
      let newNarrationRequests = 0;
      const listener = (r) => { if (/\/courses\/mandarin\/audio\/nar-zh-/.test(r.url())) newNarrationRequests++; };
      page.on('request', listener);
      await frame.locator('#glon-root [data-narration-target]').click();
      const req = await targetReq;
      await page.waitForTimeout(350);
      page.off('request', listener);
      ok(!!req, 'independent Cantonese replay requested shared Cantonese recording fsi-01-01-1.wav');
      const currentAudio = await frame.evaluate(() => (window.currentAudio && window.currentAudio.dataset.rid) || '');
      ok(currentAudio === '你好' || currentAudio === '', 'Cantonese replay uses shared target audio control');
      ok(newNarrationRequests === 0, 'independent Cantonese replay does not request Mandarin narration (new requests=' + newNarrationRequests + ')');
      ok(before === page.url(), 'lesson media replay stays in lesson');
    }
    if (n !== 40) await advance(page, frame);
  }
  ok(sawBuild === 3, 'Mandarin lesson 1 exercised all three build cards');
  await advance(page, frame);
  await frame.locator('#glon-root .card.complete').waitFor({ timeout: 6000 });
  const complete = await frame.locator('#glon-root .card.complete').innerText();
  ok(complete.includes('完成本课') && complete.includes('40 张卡片'), 'Mandarin completion screen Simplified Chinese');
  ok(!complete.includes('Lesson complete') && !complete.includes('Start again'), 'Mandarin completion screen no English');
  await page.waitForTimeout(700);
  await frame.locator('#exit-btn').click();
  await page.waitForFunction(() => document.getElementById('lesson-stage').classList.contains('hidden') && !document.body.classList.contains('lesson-open'), null, { timeout: 8000 });
  await page.waitForTimeout(350);
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  let ctxA = null, ctxB = null, ctxSW = null;
  const pageErrors = [];
  try {
    fs.mkdirSync(EVIDENCE_DIR || '/tmp', { recursive: true });
    const createdA = await createStudent(user, display, pass);
    await createStudent(user2, display2, pass2);
    ok(createdA.class_id > 0, 'teacher created student with primary English class');

    // ---- static Mandarin edition + accepted narration metadata/audio ----
    const manifestResp = await rawRequest('GET', '/courses/mandarin/audio/manifest.json', { student: true });
    ok(manifestResp.status === 200, 'integrated Mandarin audio manifest served at /courses/mandarin/');
    const manifest = JSON.parse(manifestResp.text);
    const metaResp = await rawRequest('GET', '/courses/mandarin/deploy-meta.json', { student: true });
    const meta = JSON.parse(metaResp.text);
    ok(meta.courseId === COURSE && meta.editionPath === '/courses/mandarin/' && meta.lessons.length === 4,
      'integrated Mandarin deploy-meta identifies real /courses/mandarin/ four-lesson edition');
    ok(manifest.entries.length === 253 && manifest.narration.instructionVoice === 'zh-CN-XiaoxiaoNeural' &&
       manifest.narration.instructionRate === '-5%' && manifest.narration.instructionFormat === 'audio-24khz-48kbitrate-mono-mp3' &&
       manifest.narration.mandarinUniqueClips === 173 && manifest.narration.cantoneseUniqueClips === 53,
      'accepted Mandarin narration voice/rate/format and 173 clips + 53 shared Cantonese clips preserved');
    const curResp = await rawRequest('GET', '/courses/mandarin/student/curriculum.json', { student: true });
    const curriculum = JSON.parse(curResp.text);
    ok(curriculum.course.id === COURSE && curriculum.units[0].lessons.length === 4,
      'four existing Mandarin lessons served at /courses/mandarin/');
    let audio200 = 0, audioBad = [];
    for (let i = 0; i < manifest.entries.length; i += 16) {
      const batch = manifest.entries.slice(i, i + 16);
      const results = await Promise.all(batch.map((e) => rawRequest('GET', '/courses/mandarin/' + e.url, { student: true })));
      results.forEach((r, j) => {
        if (r.status === 200 && r.buffer.length > 0) audio200++;
        else audioBad.push(batch[j].url + ':' + r.status);
      });
    }
    ok(audio200 === 253 && audioBad.length === 0,
      'all 253 manifest audio files (80 shared Cantonese + 173 Mandarin narration) served: ' + audio200);

    // ---- Device A: English primary, teacher grant, navigate without re-sign-in ----
    ctxA = await studentContext(browser);
    const pageA = await ctxA.newPage();
    pageA.on('pageerror', (e) => pageErrors.push('A ' + e.message));
    await loginOn(pageA, '/student/', user, pass);
    let a = await pageA.evaluate(() => Cloud.access());
    ok(a.signedIn && a.courseId === 'cantonese-foundations' && a.supplementaryCourses.length === 0,
      'primary-only student starts with simple English access');
    const engLesson = 'mar-eng-' + stamp;
    const engQueue = await addLocalLesson(pageA, 'cantonese-foundations', engLesson, 4);
    ok(engQueue.keys.includes('cantonese-foundations\u0000' + engLesson), 'English primary progress queued before Mandarin grant');
    await waitSynced(pageA);
    ok((await serverSync(pageA, 'cantonese-foundations')).text.includes(engLesson), 'English primary progress synced');

    await grantMandarin(user);
    await pageA.reload({ waitUntil: 'load' });
    await waitCloud(pageA);
    await pageA.waitForFunction(() => window.Cloud.access().signedIn === true &&
      window.Cloud.access().supplementaryCourses.length === 1, null, { timeout: 20000 });
    await pageA.waitForTimeout(400);
    a = await pageA.evaluate(() => Cloud.access());
    ok(a.primaryCourseId === 'cantonese-foundations' && a.courseId === 'cantonese-foundations' &&
       a.supplementaryCourses[0].courseId === COURSE && a.supplementaryCourses[0].editionPath === '/courses/mandarin/' &&
       a.authorisedCourses.length === 2, 'teacher grant adds supplementary Mandarin while primary stays English');
    const engPanel = await pageA.locator('#cloud-slot').innerText();
    ok(engPanel.includes('Authorised courses: 2') && engPanel.includes('Supplementary self-study: Mandarin Edition') &&
       engPanel.includes('/courses/mandarin/'), 'English cloud panel presents teacher-authorised Mandarin link');
    const mandarinLink = pageA.locator('#cloud-slot .cloud-courses a[href="/courses/mandarin/"]');
    ok(await mandarinLink.count() === 1, 'supplementary navigation link targets actual /courses/mandarin/');
    await Promise.all([
      pageA.waitForURL(/\/courses\/mandarin\/student\//, { timeout: 20000 }),
      mandarinLink.click()
    ]);
    await pageA.waitForLoadState('load');
    await waitCloud(pageA);
    await pageA.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageA.waitForTimeout(450);
    ok(pageA.url().includes('/courses/mandarin/student/'), 'navigation opens actual /courses/mandarin/ edition without signing in again');
    const tutLink = pageA.locator('header a.tutorial-access[href="tutorial.html"]');
    ok(await tutLink.count() === 1 && (await tutLink.innerText()).trim() === '教程' && await tutLink.isVisible(),
      'Mandarin header exposes visible Simplified-Chinese 教程 tutorial link');
    const tutResp = await rawRequest('GET', '/courses/mandarin/student/tutorial.html', { student: true });
    await Promise.all([pageA.waitForNavigation({ waitUntil: 'load' }), tutLink.click()]);
    ok(pageA.url().includes('/courses/mandarin/student/tutorial.html') && tutResp.status === 200 &&
       tutResp.text.includes('入门教程') && tutResp.text.includes('lang="zh-Hans"') &&
       (await pageA.locator('html').getAttribute('lang')) === 'zh-Hans',
      'Mandarin tutorial link opens the working Simplified-Chinese tutorial page');
    await pageA.goBack({ waitUntil: 'load' });
    await waitCloud(pageA);
    await pageA.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageA.waitForTimeout(500);
    a = await pageA.evaluate(() => Cloud.access());
    ok(a.signedIn && a.courseId === COURSE && a.primaryCourseId === 'cantonese-foundations' &&
       a.profileId && a.supplementaryCourses.length === 1, 'Mandarin page reuses same account/session without re-login');
    const zhPanel = await pageA.locator('#cloud-slot').innerText();
    ok(zhPanel.includes('已登录：' + display) && zhPanel.includes('已授权课程：2') &&
       zhPanel.includes('主修班级：英语（默认） — 粤语基础（英语课堂）') &&
       zhPanel.includes('补充自学：普通话使用者学粤语（当前）') &&
       zhPanel.includes('退出登录') && zhPanel.includes('账户设置'),
      'Mandarin edition account panel is Simplified Chinese and marks current supplementary edition');
    const badge = await pageA.locator('#account-badge').innerText();
    ok(badge.includes('已登录：' + display) && badge.includes('已保存到你的账户'), 'Mandarin account badge Simplified Chinese');
    const homeText = await pageA.locator('body').innerText();
    for (const zh of ['普通话使用者学粤语', '学习', '复习', '继续学习', '课程单元',
      '第一课：问候和自我介绍', '第二课：姓氏与住处', '第三课：称呼与道歉', '第四课：请求重复与表达能力']) {
      ok(homeText.includes(zh), 'Mandarin home Simplified UI: ' + zh);
    }
    for (const en of ['Sign in to study', 'Continue learning', 'Daily Review', 'Learner name']) {
      ok(!homeText.includes(en), 'Mandarin home no English student UI: ' + en);
    }
    ok(await pageA.locator('[data-lesson-id]').count() === 4, 'Mandarin home lists four real lessons');
    if (EVIDENCE_DIR) await pageA.screenshot({ path: EVIDENCE_DIR + '/mandarin-home-account-zh.png', fullPage: true });

    // ---- Complete real Mandarin lesson 1 through the player ----
    const requests = [];
    const failedRequests = [];
    pageA.on('request', (r) => requests.push(r.url()));
    pageA.on('requestfailed', (r) => failedRequests.push(r.url() + ' ' + (r.failure() && r.failure().errorText)));
    const frame = await openMandarinLesson(pageA, LESSON1);
    await completeLesson1(pageA, frame);
    if (EVIDENCE_DIR) await pageA.screenshot({ path: EVIDENCE_DIR + '/mandarin-lesson-1-complete-zh.png', fullPage: true });
    const narReqs = requests.filter((u) => /\/courses\/mandarin\/audio\/nar-zh-[0-9a-f]{10}\.mp3/.test(u));
    const cantoReqs = requests.filter((u) => /\/courses\/mandarin\/audio\/(?:fsi|word|canto)[^/]*\.(?:wav|mp3)/.test(u));
    ok(new Set(narReqs.map((u) => u.split('?')[0])).size >= 35, 'real Mandarin narration MP3s loaded during lesson 1: ' + new Set(narReqs).size);
    ok(cantoReqs.length >= 1, 'shared Cantonese target recordings loaded during lesson 1');
    ok(!requests.some((u) => /nar-en-/.test(u)), 'no English narration requested in Mandarin edition');
    ok(failedRequests.filter((u) => /\/courses\/mandarin\/audio\//.test(u)).length === 0,
      'no Mandarin/shared audio request failed during lesson 1');

    // Wait for cloud upload of lesson completion/SRS.
    await waitSynced(pageA);
    await pageA.waitForTimeout(300);
    const localA = await pageA.evaluate(() => {
      const p = Learner.getActive();
      const mand = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      const eng = (p.courses || []).find((x) => x.courseId === 'cantonese-foundations');
      return {
        profileId: p.id,
        courseIds: (p.courses || []).map((x) => x.courseId),
        mandarinCompleted: !!(mand && mand.lessonProgress && mand.lessonProgress['mandarin-01-day-01'] && mand.lessonProgress['mandarin-01-day-01'].completed),
        mandarinReview: !!(mand && mand.lessonProgress && mand.lessonProgress['mandarin-01-day-01'] && mand.lessonProgress['mandarin-01-day-01'].reviewEnrolled),
        mandarinSrs: Object.keys(p.items || {}).filter((k) => k.startsWith('yue-for-mandarin-01:')).length,
        englishKeys: Object.keys((eng && eng.lessonProgress) || {}),
        englishSrs: Object.keys(p.items || {}).filter((k) => k.startsWith('cantonese-foundations:')).length,
      };
    });
    ok(localA.mandarinCompleted && localA.mandarinReview, 'actual Mandarin lesson 1 completion recorded with review enrollment');
    ok(localA.mandarinSrs > 0, 'Mandarin SRS keys created under yue-for-mandarin-01: ' + localA.mandarinSrs);
    ok(localA.englishKeys.includes(engLesson), 'English primary progress remains in its own course row');
    const syncM = await serverSync(pageA, COURSE);
    const syncE = await serverSync(pageA, 'cantonese-foundations');
    ok(syncM.status === 200 && syncM.text.includes('mandarin-01-day-01') && syncM.text.includes('yue-for-mandarin-01:'),
      'Mandarin lesson completion and SRS synced under yue-for-mandarin-01');
    ok(syncE.status === 200 && syncE.text.includes(engLesson) && !syncE.text.includes('mandarin-01-day-01') && !syncE.text.includes('yue-for-mandarin-01:'),
      'English primary server progress unchanged and excludes Mandarin');
    const tp = await rawTeacher('GET', '/api/teacher/progress', { course: COURSE });
    ok(tp.status === 200 && tp.body.students.some((s) => s.username === user && s.display_name === display && s.started >= 1 && s.completed >= 1),
      'teacher historical course progress view shows completed Mandarin lesson: ' +
      JSON.stringify({ status: tp.status, row: (tp.body.students || []).find((s) => s.username === user) }));

    // Navigate back from Mandarin to English without re-signing in.
    const backLink = pageA.locator('#cloud-slot .cloud-courses a[href="/student/"]');
    ok(await backLink.count() === 1, 'Mandarin panel links back to primary English class edition');
    await backLink.waitFor({ state: 'visible', timeout: 10000 });
    await Promise.all([pageA.waitForNavigation({ waitUntil: 'load' }), backLink.click()]);
    await waitCloud(pageA);
    await pageA.waitForFunction(() => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === 'cantonese-foundations', null, { timeout: 20000 });
    await pageA.waitForFunction(() => document.querySelector('#cloud-slot').innerText.includes('Authorised courses: 2'), null, { timeout: 15000 });
    const backPanel = await pageA.locator('#cloud-slot').innerText();
    ok(backPanel.includes('Authorised courses: 2') && backPanel.includes('Cantonese Foundations') &&
       backPanel.includes('/courses/mandarin/'), 'navigation returns to primary English page while still signed in');

    // ---- Device B: restore on Mandarin edition, concurrent devices ----
    ctxB = await studentContext(browser);
    const pageB = await ctxB.newPage();
    pageB.on('pageerror', (e) => pageErrors.push('B ' + e.message));
    await loginOn(pageB, '/courses/mandarin/student/', user, pass);
    let b = await pageB.evaluate(() => Cloud.access());
    ok(b.signedIn && b.courseId === COURSE && b.primaryCourseId === 'cantonese-foundations' &&
       b.supplementaryCourses.length === 1, 'second device signed in on Mandarin supplementary edition');
    const restoredB = await pageB.evaluate(() => {
      const p = Learner.getActive();
      const mand = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      const eng = (p.courses || []).find((x) => x.courseId === 'cantonese-foundations');
      return {
        profileId: p.id,
        completed: !!(mand && mand.lessonProgress && mand.lessonProgress['mandarin-01-day-01'] && mand.lessonProgress['mandarin-01-day-01'].completed),
        englishKeys: Object.keys((eng && eng.lessonProgress) || {}),
        srs: Object.keys(p.items || {}).filter((k) => k.startsWith('yue-for-mandarin-01:')).length,
      };
    });
    ok(restoredB.completed && restoredB.srs > 0, 'fresh device restores Mandarin lesson completion and SRS from server');
    ok(restoredB.englishKeys.length === 0, 'Mandarin page syncs its current course only (English progress not mixed into Mandarin profile)');
    ok(restoredB.profileId && restoredB.profileId !== localA.profileId, 'fresh device creates its own account-scoped local profile');

    // Concurrent devices: A English + B Mandarin writes sync independently.
    const engSecond = 'mar-eng-dev-' + stamp;
    const manSecond = 'mar-man-dev-' + stamp;
    await addLocalLesson(pageA, 'cantonese-foundations', engSecond, 5);
    await addLocalLesson(pageB, COURSE, manSecond, 6);
    await Promise.all([
      pageA.evaluate(() => Cloud.syncNow()),
      pageB.evaluate(() => Cloud.syncNow())
    ]);
    await pageA.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 25000 });
    await pageB.waitForFunction(() => Cloud.pendingCount() === 0, null, { timeout: 25000 });
    const concurrentA = await serverSync(pageA, 'cantonese-foundations');
    const concurrentB = await serverSync(pageB, COURSE);
    ok(concurrentA.status === 200 && concurrentA.text.includes(engSecond) && !concurrentA.text.includes(manSecond),
      'concurrent Device A English progress stays separate from Mandarin');
    ok(concurrentB.status === 200 && concurrentB.text.includes(manSecond) && concurrentB.text.includes('mandarin-01-day-01') &&
       !concurrentB.text.includes(engSecond), 'concurrent Device B Mandarin progress stays separate from English');

    // ---- Offline study/sync + revoke/regrant pending preservation ----
    // Open a real Mandarin lesson 2, sync its start, then advance while offline
    // so the offline study progress itself must queue and later upload.
    const frameB = await openMandarinLesson(pageB, LESSON2);
    await frameB.locator('#goals-start').click();
    await pageB.waitForTimeout(350);
    await waitSynced(pageB);
    await ctxB.setOffline(true);
    await pageB.waitForTimeout(150);
    await advance(pageB, frameB); // card 2
    await pageB.waitForTimeout(250);
    const offlinePending = await pageB.evaluate(() => ({
      pending: Cloud.pendingCount(), keys: Cloud.pendingKeys(),
      lesson: (() => { const p = Learner.getActive(); const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01'); return c && c.lessonProgress && c.lessonProgress['mandarin-02-day-01']; })(),
    }));
    ok(offlinePending.keys.some((k) => k === COURSE + '\u0000' + LESSON2), 'offline Mandarin study queues Mandarin lesson pending key: ' + JSON.stringify(offlinePending.keys));
    ok(offlinePending.lesson && offlinePending.lesson.started && !offlinePending.lesson.completed, 'offline Mandarin lesson progress retained locally');
    const bId = b.id;
    const pendingSaved = await pageB.evaluate((id) => localStorage.getItem('glon-cloud-pending-v1:' + id), bId);
    ok(pendingSaved && pendingSaved.includes(LESSON2), 'offline Mandarin pending persisted in account-scoped storage');

    // Back online: server sync receives offline study progress, English unchanged.
    await ctxB.setOffline(false);
    await pageB.waitForTimeout(800);
    await waitSynced(pageB);
    const offlineSync = await serverSync(pageB, COURSE);
    ok(offlineSync.status === 200 && offlineSync.text.includes(LESSON2), 'offline Mandarin study syncs to yue-for-mandarin-01 when reconnected');
    const engBeforeRevoke = await serverSync(pageA, 'cantonese-foundations');
    ok(engBeforeRevoke.text.includes(engSecond) && !engBeforeRevoke.text.includes(LESSON2), 'English progress unchanged after offline Mandarin sync');

    // Create fresh offline pending on Device B, then teacher revokes Mandarin.
    await ctxB.setOffline(true);
    await pageB.waitForTimeout(150);
    const manOffline = 'mar-man-offline-' + stamp;
    const qOff = await addLocalLesson(pageB, COURSE, manOffline, 7);
    ok(qOff.keys.includes(COURSE + '\u0000' + manOffline), 'second offline Mandarin pending queued');
    await pageB.waitForTimeout(750);
    const rev = await revokeMandarin(user);
    ok(rev.status === 200, 'teacher revokes supplementary Mandarin access');
    await ctxB.setOffline(false);
    await pageB.reload({ waitUntil: 'load' });
    await waitCloud(pageB);
    await pageB.waitForFunction(() => window.Cloud.access().editionMismatch === true, null, { timeout: 20000 });
    b = await pageB.evaluate(() => Cloud.access());
    ok(!b.signedIn && b.editionMismatch && b.courseId === '', 'revoked Mandarin edition locks page and preserves course context');
    const zhLocked = await pageB.locator('body').innerText();
    ok(zhLocked.includes('课程版本') && zhLocked.includes('/student/') && zhLocked.includes('退出登录'), 'revoked Mandarin page shows Simplified Chinese edition-lock message');
    const preservedCount = await pageB.evaluate(() => Cloud.preservedPendingCount());
    ok(preservedCount >= 1, 'revoked Mandarin page preserves unsynchronised pending count');
    const pendingRevoked = await pageB.evaluate((id) => localStorage.getItem('glon-cloud-pending-v1:' + id), bId);
    ok(pendingRevoked && pendingRevoked.includes(manOffline), 'unsynchronised offline Mandarin pending preserved after revoke');
    const revokedRead = await serverSync(pageB, COURSE);
    ok(revokedRead.status === 403, 'server rejects revoked student read/sync for yue-for-mandarin-01 with 403');
    const revokedWrite = await pageB.evaluate(async (course) => {
      const s = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json());
      const r = await fetch('/api/lesson?' + new URLSearchParams({ lesson: 'revoked-write', course, started: '1', completed: '0', slide: '1', version: '0' }),
        { method: 'PUT', credentials: 'same-origin', cache: 'no-store', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf || '' }, body: JSON.stringify({ items: {}, history: [] }) });
      return { status: r.status, text: await r.text() };
    }, COURSE);
    ok(revokedWrite.status === 403, 'server rejects revoked student write for yue-for-mandarin-01 with 403: ' + revokedWrite.text);
    ok(await pageB.evaluate((lesson) => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return !!(c && c.lessonProgress && c.lessonProgress[lesson]);
    }, manOffline), 'revoked Mandarin local progress retained under its course');

    // Regrant via teacher API: previous progress restored and pending drains.
    await grantMandarin(user);
    await pageB.reload({ waitUntil: 'load' });
    await waitCloud(pageB);
    await pageB.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageB.waitForFunction((lesson) => !Cloud.pendingKeys().some((k) => k.endsWith('\u0000' + lesson)), manOffline, { timeout: 25000 }).catch(() => {});
    await pageB.waitForTimeout(1000);
    const regrantSync = await serverSync(pageB, COURSE);
    ok(regrantSync.status === 200 && regrantSync.text.includes(LESSON2) && regrantSync.text.includes(manSecond) &&
       regrantSync.text.includes(manOffline) && !regrantSync.text.includes(engSecond),
      'regrant restores Mandarin progress and uploads preserved offline pending only to Mandarin course');
    ok(await pageB.evaluate(() => Cloud.pendingCount() === 0), 'preserved offline Mandarin pending drained after regrant');
    const finalEng = await serverSync(pageA, 'cantonese-foundations');
    ok(finalEng.status === 200 && finalEng.text.includes(engSecond) && !finalEng.text.includes(manOffline),
      'English primary progress unaffected throughout offline/revoke/regrant flow');

    // ---- Shared-device privacy across editions ----
    // Sign out A on Mandarin edition; signed-out page exposes no lessons/progress.
    await logoutOn(pageB);
    const signedOutBody = await pageB.locator('body').innerText();
    ok(signedOutBody.includes('登录后学习') && signedOutBody.includes('云账户'), 'Mandarin signed-out page shows Simplified Chinese privacy lock');
    ok(!signedOutBody.includes('第一课：问候和自我介绍') && !signedOutBody.includes(display),
      'Mandarin signed-out page hides lessons and previous learner name');
    ok(await pageB.evaluate(() => {
      const p = Learner.getActive();
      const c = p && (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return !(c && c.lessonProgress && c.lessonProgress['mandarin-01-day-01']);
    }), 'signed-out Mandarin page has no active profile progress visible');

    // Grant second student Mandarin too and sign in on the same Mandarin page.
    await grantMandarin(user2);
    // A wrong-password login shows a Simplified Chinese authentication error.
    await pageB.goto(BASE + '/courses/mandarin/student/', { waitUntil: 'load' });
    await waitCloud(pageB);
    await pageB.locator('#cloud-slot input[autocomplete="username"]').waitFor({ timeout: 15000 });
    await pageB.locator('#cloud-slot input[autocomplete="username"]').fill(user2);
    await pageB.locator('#cloud-slot input[type="password"]').fill('wrong-' + pass2);
    await pageB.locator('#cloud-slot form button').click();
    await pageB.waitForFunction(() => document.querySelector('#cloud-slot .cloud-status') &&
      document.querySelector('#cloud-slot .cloud-status').textContent.includes('用户名或密码不正确'), null, { timeout: 10000 });
    ok((await pageB.locator('#cloud-slot .cloud-status').innerText()).includes('用户名或密码不正确'),
      'Mandarin authentication error localized to Simplified Chinese');
    await pageB.locator('#cloud-slot input[type="password"]').fill(pass2);
    await Promise.all([
      pageB.waitForNavigation({ waitUntil: 'load' }).catch(() => {}),
      pageB.locator('#cloud-slot form button').click()
    ]);
    await waitCloud(pageB);
    await pageB.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageB.waitForTimeout(450);
    const privB = await pageB.evaluate(() => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      const completed = Object.values((c && c.lessonProgress) || {}).filter((x) => x && x.completed).length;
      return { name: p.name, profileId: p.id, completed, body: document.body.innerText };
    });
    ok(privB.name === display2 && privB.profileId !== restoredB.profileId && privB.completed === 0,
      'second student on same Mandarin device gets a fresh profile with no previous progress');
    ok(!privB.body.includes(display) && (privB.body.includes('已登录：' + display2) || privB.body.includes('登录后学习')),
      'shared Mandarin device does not expose previous student name/progress');
    ok(await pageA.evaluate(() => Cloud.pendingCount() === 0), 'other device session remains healthy while second student signs in here');

    // Log A back in on Mandarin: own progress restored, B data not shown.
    await logoutOn(pageB);
    await loginOn(pageB, '/courses/mandarin/student/', user, pass);
    const backA = await pageB.evaluate(() => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return { name: p.name, completed: !!(c && c.lessonProgress && c.lessonProgress['mandarin-01-day-01'] && c.lessonProgress['mandarin-01-day-01'].completed) };
    });
    ok(backA.name === display && backA.completed, 'returning student on shared Mandarin device restores own lesson completion');
    const bodyAfterA = await pageB.locator('body').innerText();
    ok(!bodyAfterA.includes(display2), 'returning student does not see second student identity');

    // ---- Password self-service + temporary-password recovery on Mandarin page ----
    await pageB.locator('#cloud-settings-btn').click();
    const settingsText = await pageB.locator('#cloud-ui').innerText();
    ok(settingsText.includes('账户设置') && settingsText.includes('修改密码') &&
       settingsText.includes('当前密码') && settingsText.includes('新密码（8–128 字节）') &&
       settingsText.includes('确认新密码'), 'Mandarin account settings/password panel Simplified Chinese');
    await pageB.fill('#cloud-current-password', pass);
    await pageB.fill('#cloud-new-password', 'NewPass-' + stamp + '!');
    await pageB.fill('#cloud-confirm-password', 'OtherPass-' + stamp + '!');
    await pageB.locator('#cloud-ui .cloud-password-form button[type="submit"]').click();
    await pageB.waitForFunction(() => document.querySelector('#cloud-ui .pw-message') &&
      document.querySelector('#cloud-ui .pw-message').textContent.includes('两次输入的新密码不一致'), null, { timeout: 10000 });
    ok(true, 'Mandarin password confirmation mismatch error localized');
    const newPass = 'Recovered-' + stamp + '!';
    await pageB.fill('#cloud-current-password', pass);
    await pageB.fill('#cloud-new-password', newPass);
    await pageB.fill('#cloud-confirm-password', newPass);
    await pageB.locator('#cloud-ui .cloud-password-form button[type="submit"]').click();
    await pageB.waitForFunction(() => {
      const s = document.querySelector('#cloud-ui .cloud-status');
      return s && s.textContent.includes('密码已修改');
    }, null, { timeout: 15000 });
    ok(true, 'Mandarin self-service password change succeeds with Simplified Chinese status');
    await logoutOn(pageB);
    await loginOn(pageB, '/courses/mandarin/student/', user, newPass);
    ok(await pageB.evaluate(() => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return !!(c && c.lessonProgress && c.lessonProgress['mandarin-01-day-01'] && c.lessonProgress['mandarin-01-day-01'].completed);
    }), 'new self-chosen password logs in on Mandarin and restores progress');

    // Teacher temporary-password reset: forced-change UI Chinese, grant/progress preserved.
    await logoutOn(pageB);
    const tempPass = 'Temp-' + stamp + '!';
    const h = await rawTeacher('POST', '/api/teacher/hash', null, new URLSearchParams({ password: tempPass }));
    const reset = await rawTeacher('POST', '/api/teacher/manage', { username: user, action: 'reset' },
      new URLSearchParams({ salt: h.body.salt, hash: h.body.hash }));
    ok(reset.status === 200, 'teacher resets password to temporary password while Mandarin grant active');
    await loginOn(pageB, '/courses/mandarin/student/', user, tempPass, false);
    await pageB.waitForFunction(() => window.Cloud.access().mustChangePassword === true, null, { timeout: 20000 });
    const forcedText = await pageB.locator('#cloud-ui').innerText();
    ok(forcedText.includes('修改临时密码') && forcedText.includes('继续学习前必须选择新密码。') &&
       forcedText.includes('当前密码') && forcedText.includes('退出登录'), 'Mandarin temporary-password forced change UI Simplified Chinese');
    const forcedBody = await pageB.locator('body').innerText();
    ok(forcedBody.includes('修改临时密码') && forcedBody.includes('你已登录') &&
       !forcedBody.includes('登录后学习'),
      'Mandarin forced-change panel says signed in / change temporary password, not signed out');
    ok(!forcedBody.includes('第一课：问候和自我介绍'), 'temporary-password state hides Mandarin lesson content/progress');
    const finalPass = 'Final-' + stamp + '!';
    await pageB.fill('#cloud-current-password', tempPass);
    await pageB.fill('#cloud-new-password', finalPass);
    await pageB.fill('#cloud-confirm-password', finalPass);
    await Promise.all([
      pageB.waitForNavigation({ waitUntil: 'load' }).catch(() => {}),
      pageB.locator('#cloud-ui .cloud-password-form button[type="submit"]').click()
    ]);
    await waitCloud(pageB);
    await pageB.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageB.waitForTimeout(500);
    const recovered = await pageB.evaluate(() => {
      const p = Learner.getActive();
      const c = (p.courses || []).find((x) => x.courseId === 'yue-for-mandarin-01');
      return {
        must: Cloud.access().mustChangePassword,
        supp: Cloud.access().supplementaryCourses.length,
        completed: !!(c && c.lessonProgress && c.lessonProgress['mandarin-01-day-01'] && c.lessonProgress['mandarin-01-day-01'].completed),
      };
    });
    ok(!recovered.must && recovered.supp === 1 && recovered.completed,
      'temporary-password recovery preserves supplementary grant, Mandarin completion and session');
    ok((await serverSync(pageB, COURSE)).status === 200, 'Mandarin sync works after temporary-password recovery');
    const recoveredEng = await serverSync(pageB, 'cantonese-foundations');
    ok(recoveredEng.status === 200 && recoveredEng.text.includes(engSecond) && !recoveredEng.text.includes(manOffline),
      'English primary progress unaffected by password recovery');

    // ---- Integrated service-worker cache path/scope isolation check ----
    ctxSW = await studentContext(browser, { serviceWorkers: 'allow' });
    const pageSW = await ctxSW.newPage();
    pageSW.on('pageerror', (e) => pageErrors.push('SW ' + e.message));
    await loginOn(pageSW, '/student/', user, finalPass);
    await pageSW.evaluate(async () => { if ('serviceWorker' in navigator) await navigator.serviceWorker.ready; });
    await pageSW.goto(BASE + '/courses/mandarin/student/', { waitUntil: 'load' });
    await waitCloud(pageSW);
    await pageSW.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageSW.evaluate(async () => { if ('serviceWorker' in navigator) await navigator.serviceWorker.ready; });
    await pageSW.waitForTimeout(600);
    await pageSW.reload({ waitUntil: 'load' });
    await waitCloud(pageSW);
    await pageSW.waitForFunction((c) => window.Cloud.access().signedIn === true && window.Cloud.access().courseId === c, COURSE, { timeout: 20000 });
    await pageSW.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 12000 });
    // Open real lesson 1 to populate the path-scoped offline cache with
    // Mandarin narration and shared Cantonese target audio.
    const frameSW = await openMandarinLesson(pageSW, LESSON1);
    await frameSW.locator('#goals-start').click();
    await pageSW.waitForTimeout(1400);
    await frameSW.locator('#advance-btn, [data-glon-event="next"]').first().click().catch(() => {});
    await pageSW.waitForTimeout(900);
    await frameSW.locator('#exit-btn').click();
    await pageSW.waitForFunction(() => document.getElementById('lesson-stage').classList.contains('hidden'), null, { timeout: 8000 });
    await pageSW.waitForTimeout(500);
    const swInfo = await pageSW.evaluate(async () => {
      const regs = 'serviceWorker' in navigator ? await navigator.serviceWorker.getRegistrations() : [];
      const keys = 'caches' in window ? await caches.keys() : [];
      const mandarinScope = regs.find((r) => r.scope.endsWith('/courses/mandarin/'));
      const cacheNames = keys.filter((k) => k.indexOf('glon-path-courses_mandarin-') === 0);
      let cachedMandarinAudio = 0, cachedSharedCanto = 0, narrationUrl = '', cantoUrl = '';
      if (cacheNames.length) {
        const c = await caches.open(cacheNames[0]);
        const reqs = await c.keys();
        for (const r of reqs) {
          if (/\/courses\/mandarin\/audio\/nar-zh-[0-9a-f]{10}\.mp3/.test(r.url)) {
            cachedMandarinAudio++;
            if (!narrationUrl) narrationUrl = r.url;
          }
          if (/\/courses\/mandarin\/audio\/(?:fsi|word|canto)[^/]*\.(?:wav|mp3)/.test(r.url)) {
            cachedSharedCanto++;
            if (!cantoUrl) cantoUrl = r.url;
          }
        }
      }
      return {
        scopes: regs.map((r) => r.scope), cacheNames,
        mandarinScope: mandarinScope ? mandarinScope.scope : '',
        cachedMandarinAudio, cachedSharedCanto, narrationUrl, cantoUrl,
        controller: navigator.serviceWorker.controller ? navigator.serviceWorker.controller.scriptURL : ''
      };
    });
    ok(swInfo.mandarinScope.endsWith('/courses/mandarin/'), 'Mandarin edition registers path-scoped service worker at /courses/mandarin/');
    ok(swInfo.controller.endsWith('/courses/mandarin/sw.js'), 'Mandarin page is controlled by the Mandarin service worker');
    ok(swInfo.cacheNames.length >= 1 && swInfo.cacheNames.every((k) => k.indexOf('glon-path-courses_mandarin-') === 0),
      'Mandarin service worker cache is path-scoped and separate from English cache: ' + JSON.stringify(swInfo.cacheNames));
    ok(swInfo.scopes.some((s) => new URL(s).pathname === '/'), 'root English service worker registration retained alongside Mandarin scope');
    ok(swInfo.cachedMandarinAudio >= 1 && swInfo.cachedSharedCanto >= 1,
      'Mandarin path-scoped cache holds narration + shared Cantonese audio: ' + JSON.stringify({ nar: swInfo.cachedMandarinAudio, canto: swInfo.cachedSharedCanto }));
    await ctxSW.setOffline(true);
    const offlineAudio = await pageSW.evaluate(async ({ nar, canto }) => {
      const get = async (u) => {
        try { const r = await fetch(u); const b = await r.arrayBuffer(); return { status: r.status, bytes: b.byteLength }; }
        catch (e) { return { status: 0, error: String(e) }; }
      };
      return { nar: await get(nar), canto: await get(canto) };
    }, { nar: swInfo.narrationUrl, canto: swInfo.cantoUrl });
    await ctxSW.setOffline(false);
    ok(offlineAudio.nar.status === 200 && offlineAudio.nar.bytes > 500 && offlineAudio.canto.status === 200 && offlineAudio.canto.bytes > 500,
      'cached Mandarin narration and shared Cantonese audio replay offline through the path-scoped service worker: ' + JSON.stringify(offlineAudio));

    ok(pageErrors.length === 0, 'no page errors across Mandarin account flows: ' + pageErrors.join(' | '));
    console.log('CLASS_MANDARIN_BROWSER_OK checks=' + checks);
  } finally {
    await cleanup();
    await browser.close();
  }
})().catch((e) => { console.error('CLASS_MANDARIN_BROWSER_FAILED', e && e.stack || e); process.exit(1); });
