#!/usr/bin/env node
/* GL-LANG-OPS-JAN27 regression test for GL-LANGUAGES-CROSS-COURSE-QUARANTINE-01.

   A returning student with legacy item keys in both editions switches between
   the Mandarin and English editions. Correct behaviour: no cross-course
   lesson PUT, no 400 from /api/lesson, an empty quarantine list and no
   "rejected save(s) quarantined" message.

     REPLICA_EDGE_PORT=9671 TEACHER_PASS_FILE=... node quarantine_regression.js [--expect-defect]

   Default: asserts the correct behaviour (fails on the current client).
   --expect-defect: asserts that the known defect reproduces (shows the test
   detects it); exit 0 when it does.
   Runs against an isolated replica only (learn.tungjung.nz mapped to 127.0.0.1).
*/
const { chromium } = require('playwright');
const fs = require('fs');
const https = require('https');

const PORT = process.env.REPLICA_EDGE_PORT || '9671';
const BASE = `https://learn.tungjung.nz:${PORT}`;
const teacherPw = fs.readFileSync(process.env.TEACHER_PASS_FILE, 'utf8').trim();
const EXPECT_DEFECT = process.argv.includes('--expect-defect');
const CYCLES = Number(process.env.CYCLES || 3);
const stamp = Date.now().toString(36).slice(-6);
const user = 'qreg' + stamp, pass = 'QReg-' + stamp + '-pw';
const EN = 'cantonese-foundations', ZH = 'yue-for-mandarin-01';

function call(method, path, body, headers) {
  return new Promise((resolve, reject) => {
    const req = https.request({ host: '127.0.0.1', port: PORT, servername: 'learn.tungjung.nz', path, method,
      headers: Object.assign({ Host: 'learn.tungjung.nz' }, body != null ? { 'Content-Length': Buffer.byteLength(body) } : {}, headers || {}), rejectUnauthorized: false }, (res) => {
      let raw = ''; res.on('data', (d) => { raw += d; });
      res.on('end', () => { let j = null; try { j = JSON.parse(raw); } catch (_) {} resolve({ status: res.statusCode, body: j, headers: res.headers }); });
    });
    req.on('error', reject);
    if (body != null) req.write(body);
    req.end();
  });
}
const T = { Authorization: 'Basic ' + Buffer.from('teacher:' + teacherPw).toString('base64'), Origin: 'https://learn.tungjung.nz' };
const FORM = { 'Content-Type': 'application/x-www-form-urlencoded' };
const teacher = (m, p, form) => call(m, p, form == null ? null : new URLSearchParams(form).toString(), Object.assign({}, T, form == null ? {} : FORM));

function legacyState(lesson, now) {
  const key = lesson + ':c1';                       // legacy lessonId:card key (pre course-scoped SRS)
  return { items: { [key]: { reading: { interval: 1, ease100: 250, reps: 1, due: now + 86400000, lapses: 0 } } },
           history: [{ id: key + '-1', ts: now, itemKey: key, modality: 'reading', rating: 3, interval: 1, due: now + 86400000 }],
           lesson: { best: '1/1', reviewEnrolled: true } };
}

(async () => {
  // 1. student with Mandarin supplementary access and legacy rows in both editions
  const h = await teacher('POST', '/api/teacher/hash', { password: pass });
  if (h.status !== 200) throw new Error('hash ' + JSON.stringify(h.status) + ' ' + JSON.stringify(h.body));
  let r = await teacher('POST', '/api/teacher/students?' + new URLSearchParams({ username: user, display_name: 'Quarantine regression' }), { salt: h.body.salt, hash: h.body.hash });
  if (r.status !== 201) throw new Error('create ' + JSON.stringify(r));
  r = await teacher('POST', '/api/teacher/supplementary?' + new URLSearchParams({ action: 'grant', username: user, course_id: ZH }), {});
  if (![200, 201].includes(r.status)) throw new Error('grant ' + JSON.stringify(r));
  const login = await call('POST', '/api/login', new URLSearchParams({ username: user, password: pass }).toString(), FORM);
  const cookie = (login.headers['set-cookie'] || [''])[0].split(';')[0];
  const csrf = login.body.csrf, now = Date.now();
  for (const [course, lesson] of [[EN, 'api-en-1'], [ZH, 'mandarin-01-day-01']]) {
    const q = new URLSearchParams({ lesson, course, started: 1, completed: 0, slide: 1, version: 0 });
    r = await call('PUT', '/api/lesson?' + q, JSON.stringify(legacyState(lesson, now)), { Cookie: cookie, 'X-CSRF-Token': csrf, 'Content-Type': 'application/json' });
    if (r.status !== 200) throw new Error('seed ' + lesson + ' ' + JSON.stringify(r));
  }

  // 2. browser: Mandarin edition first, then switch back and forth
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', `--host-resolver-rules=MAP learn.tungjung.nz 127.0.0.1`] });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, serviceWorkers: 'block' });
  await ctx.addCookies([{ name: cookie.split('=')[0], value: cookie.split('=').slice(1).join('='), domain: 'learn.tungjung.nz', path: '/', secure: true, httpOnly: true }]);
  const page = await ctx.newPage();
  const puts = [];
  page.on('response', async (res) => {
    const u = new URL(res.url());
    if (u.pathname === '/api/lesson' && res.request().method() === 'PUT') {
      puts.push({ lesson: u.searchParams.get('lesson'), course: u.searchParams.get('course'), status: res.status() });
    }
  });
  const editions = [['/courses/mandarin/student/', ZH], ['/student/', EN]];
  const visit = async (path) => {
    await page.goto(BASE + path, { waitUntil: 'load' });
    await page.waitForFunction(() => window.Cloud && Cloud.access && Cloud.access().signedIn === true, null, { timeout: 20000 });
    await page.waitForTimeout(3500);                // initial sync, migration and debounced flush
  };
  for (let i = 0; i < CYCLES; i++) for (const [path] of editions) await visit(path);
  const quarantine = await page.evaluate(() => { try { return JSON.parse(localStorage.getItem('glon-cloud-quarantine-v1') || '[]'); } catch (_) { return ['unreadable']; } });
  const status = (await page.locator('#cloud-slot').innerText().catch(() => '')).replace(/\s+/g, ' ');
  await browser.close();

  // 3. verdict
  const lessonsOf = { [EN]: new Set(['api-en-1']), [ZH]: new Set(['mandarin-01-day-01']) };
  const cross = puts.filter((p) => lessonsOf[p.course] && !lessonsOf[p.course].has(p.lesson) && !String(p.lesson).startsWith('__srs'));
  const rejected = puts.filter((p) => p.status === 400 || p.status === 413);
  const keys = quarantine.map((q) => q.key);
  const msg = /quarantined|隔离/.test(status);
  const summary = { user, cycles: CYCLES, puts: puts.length, cross_course_puts: cross, rejected_puts: rejected.length,
                    quarantine_entries: quarantine.length, distinct_quarantine_keys: [...new Set(keys)], quarantine_message_shown: msg,
                    status_excerpt: status.slice(0, 160) };
  console.log(JSON.stringify(summary, null, 1));
  const correct = cross.length === 0 && rejected.length === 0 && quarantine.length === 0 && !msg;
  if (EXPECT_DEFECT) {
    const reproduced = !correct;
    console.log(reproduced ? 'QUARANTINE_DEFECT_REPRODUCED' : 'QUARANTINE_DEFECT_NOT_REPRODUCED');
    process.exit(reproduced ? 0 : 1);
  }
  console.log(correct ? 'QUARANTINE_REGRESSION_PASS' : 'QUARANTINE_REGRESSION_FAIL');
  process.exit(correct ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(2); });
