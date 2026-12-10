const { chromium } = require('playwright');
const BASE = process.env.S7_BASE || 'https://160.30.240.168:9456';
const BASIC = process.env.S7_BASIC_USER ? { username: process.env.S7_BASIC_USER, password: process.env.S7_BASIC_PASS || '' } : null;
const CTX = { ignoreHTTPSErrors: true, serviceWorkers: 'block', ...(BASIC ? { httpCredentials: BASIC } : {}) };
const USER = process.env.S7_USER, PASS = process.env.S7_PASS;
const COURSE = 'cantonese-foundations';
const KEY = COURSE + ':expr:s7-race-item';

async function login(page) {
  await page.goto(BASE + '/student/', { waitUntil: 'domcontentloaded' });
  await page.evaluate(async ({ u, p }) => {
    const r = await fetch('/api/login', {
      method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ username: u, password: p }).toString(),
    });
    if (!r.ok) throw new Error('login ' + r.status);
    return r.json();
  }, { u: USER, p: PASS });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.Cloud && window.Learner && window.__schedule, null, { timeout: 20000 });
  await page.waitForFunction(() => !!localStorage.getItem('glon-cloud-profile-v1'), null, { timeout: 20000 }).catch(() => {});
  await page.waitForFunction(() => window.Cloud.pendingCount() === 0, null, { timeout: 20000 }).catch(() => {});
}

async function addEvent(page, key, rating) {
  await page.evaluate(({ key, rating }) => {
    const L = window.Learner;
    const profiles = L.loadProfiles();
    const id = localStorage.getItem('glon-cloud-profile-v1');
    let p = profiles.find((x) => x.id === id) || profiles[0];
    if (!p) { p = L.newProfile('Probe'); profiles.push(p); localStorage.setItem('glon-cloud-profile-v1', p.id); L.setActive(p.id); }
    L.review(p, key, 'recall', rating, L.nowDay(), window.__schedule);
    L.saveProfiles(profiles);
  }, { key, rating });
}

async function status(page) {
  return page.evaluate(() => ({ pending: window.Cloud.pendingCount(), text: window.Cloud.status() }));
}

async function waitSynced(page, timeout = 30000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    const s = await status(page);
    if (s.pending === 0 && !/pending|retry|conflict/i.test(s.text)) return s;
    await page.waitForTimeout(100);
  }
  throw new Error('not synced: ' + JSON.stringify({ ...(await status(page)), keys: await page.evaluate(() => window.Cloud.pendingKeys()), debug: await page.evaluate(() => window.Cloud.debug), sent: await page.evaluate(() => window.Cloud.debug.lastPayloadSafe), types: await page.evaluate(() => window.Cloud.debug.lastHistType), itemKeys: await page.evaluate(() => { const L=window.Learner, ps=L.loadProfiles(), id=localStorage.getItem('glon-cloud-profile-v1'), pr=ps.find(x=>x.id===id)||ps[0]; const it=pr.items['cantonese-foundations:expr:s7-race-item']; return Object.fromEntries(Object.entries(it).map(([k,v])=>[k,Object.prototype.toString.call(v)])); }) }));
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const results = {};
  const ctx = await browser.newContext({ ...CTX, viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage(); page.on('console', m => { if (m.type()==='warning') console.log('WARN', m.text()); });
  await login(page);
  // 1.5 s artificial latency on every lesson save.
  await page.route('**/api/lesson?**', async (route) => {
    if (route.request().method() === 'PUT') await new Promise((r) => setTimeout(r, 1500));
    await route.continue();
  });
  const before = await status(page);
  // First change starts an upload.
  await addEvent(page, KEY, 2);
  await page.evaluate(() => { window.__flushP = window.Cloud.flush(); });
  await page.waitForTimeout(350);
  // Second change arrives while the first upload is in flight.
  await addEvent(page, KEY, 0);
  const during = await status(page);
  await page.evaluate(() => window.__flushP);
  const after = await waitSynced(page);
  results.race = { before, during, after };
  // A lesson completion that arrives while its row is being uploaded must not
  // be deleted with the acknowledged key.
  await page.evaluate(() => {
    const L = window.Learner, ps = L.loadProfiles();
    const id = localStorage.getItem('glon-cloud-profile-v1');
    const p = ps.find((x) => x.id === id) || ps[0];
    const c = p.courses.find((x) => x.courseId === 'cantonese-foundations') || (p.courses.push({ courseId: 'cantonese-foundations', enrolled: true, lessonProgress: {} }), p.courses[p.courses.length - 1]);
    c.lessonProgress['fsi-01-day-05'] = { started: true, completed: false, lastSlide: 1, best: null, reviewEnrolled: false };
    L.saveProfiles(ps);
  });
  await page.evaluate(() => { window.__lessonFlush = window.Cloud.flush(); });
  await page.waitForTimeout(350);
  await page.evaluate(() => {
    const L = window.Learner, ps = L.loadProfiles();
    const id = localStorage.getItem('glon-cloud-profile-v1');
    const p = ps.find((x) => x.id === id) || ps[0];
    const c = p.courses.find((x) => x.courseId === 'cantonese-foundations');
    c.lessonProgress['fsi-01-day-05'] = { started: true, completed: true, lastSlide: 20, best: '2026-12-09T13:00:00Z', reviewEnrolled: true };
    L.saveProfiles(ps);
  });
  await page.evaluate(() => window.__lessonFlush);
  await waitSynced(page);
  results.lessonRace = await page.evaluate(async () => {
    let after = '', rows = [];
    for (;;) {
      const r = await fetch('/api/sync?course=cantonese-foundations&after=' + encodeURIComponent(after));
      const d = await r.json(); rows.push(...(d.rows || []));
      if (d.done || !d.next) break; after = d.next;
    }
    const x = rows.find((r) => r.lesson === 'fsi-01-day-05');
    return x && { completed: x.completed, slide: x.last_slide };
  });
  // Reload recovery: pending survives browser closure.
  await page.route('**/api/lesson?**', async (route) => {
    if (route.request().method() === 'PUT') { await route.abort(); return; }
    await route.continue();
  });
  await addEvent(page, KEY, 1);
  await page.evaluate(() => window.Cloud.flush());
  await page.waitForTimeout(500);
  results.failedSave = await status(page);
  await page.close();
  const page2 = await ctx.newPage();
  await page2.unroute('**/api/lesson?**');
  await login(page2);
  results.afterReopen = await waitSynced(page2);
  // Cross-device: two contexts, same account, concurrent changes on one row.
  const ctxB = await browser.newContext({ ...CTX, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const pageB = await ctxB.newPage();
  await login(pageB);
  await page2.route('**/api/lesson?**', async (route) => {
    if (route.request().method() === 'PUT') await new Promise((r) => setTimeout(r, 1500));
    await route.continue();
  });
  await pageB.route('**/api/lesson?**', async (route) => {
    if (route.request().method() === 'PUT') await new Promise((r) => setTimeout(r, 1500));
    await route.continue();
  });
  for (let i = 0; i < 3; i++) await addEvent(page2, KEY, 2);
  for (let i = 0; i < 3; i++) await addEvent(pageB, KEY, i === 0 ? 0 : 2);
  await Promise.all([
    page2.evaluate(() => { window.__flushA = window.Cloud.flush(); }),
    pageB.evaluate(() => { window.__flushB = window.Cloud.flush(); }),
  ]);
  await Promise.all([
    page2.evaluate(() => window.__flushA),
    pageB.evaluate(() => window.__flushB),
  ]);
  results.deviceA = await waitSynced(page2);
  results.deviceB = await waitSynced(pageB);
  // Lesson completion on one device, a shorter position on the other.
  await page2.evaluate(({ course }) => {
    const L = window.Learner; const ps = L.loadProfiles();
    const id = localStorage.getItem('glon-cloud-profile-v1');
    const p = ps.find((x) => x.id === id) || ps[0];
    const c = p.courses.find((x) => x.courseId === course) || (p.courses.push({ courseId: course, enrolled: true, lessonProgress: {} }), p.courses[p.courses.length - 1]);
    c.lessonProgress['fsi-01-day-01'] = { started: true, completed: true, lastSlide: 20, best: '2026-12-09T00:00:00Z', reviewEnrolled: true };
    L.saveProfiles(ps);
  }, { course: COURSE });
  await pageB.evaluate(({ course }) => {
    const L = window.Learner; const ps = L.loadProfiles();
    const id = localStorage.getItem('glon-cloud-profile-v1');
    const p = ps.find((x) => x.id === id) || ps[0];
    const c = p.courses.find((x) => x.courseId === course) || (p.courses.push({ courseId: course, enrolled: true, lessonProgress: {} }), p.courses[p.courses.length - 1]);
    c.lessonProgress['fsi-01-day-02'] = { started: true, completed: false, lastSlide: 5, best: null, reviewEnrolled: false };
    L.saveProfiles(ps);
  }, { course: COURSE });
  await Promise.all([page2.evaluate(() => window.Cloud.flush()), pageB.evaluate(() => window.Cloud.flush())]);
  results.lessonA = await waitSynced(page2);
  results.lessonB = await waitSynced(pageB);
  const server = await page2.evaluate(async (course) => {
    let after = '', rows = [];
    for (;;) {
      const r = await fetch('/api/sync?course=' + encodeURIComponent(course) + '&after=' + encodeURIComponent(after));
      const d = await r.json();
      rows.push(...(d.rows || []));
      if (d.done || !d.next) break;
      after = d.next;
    }
    return rows;
  }, COURSE);
  const events = [];
  for (const row of server) {
    for (const h of (row.state && row.state.history) || []) {
      if (h.itemKey === KEY) events.push(h);
    }
  }
  const ids = events.map((e) => e.id);
  results.serverEvents = { total: events.length, unique: new Set(ids).size, again: events.filter((e) => Number(e.rating) === 0).length };
  const lesson = server.find((r) => r.lesson === 'fsi-01-day-01');
  const lesson2 = server.find((r) => r.lesson === 'fsi-01-day-02');
  results.lessonServer = { day01: lesson && { completed: lesson.completed, slide: lesson.last_slide }, day02: lesson2 && { completed: lesson2.completed, slide: lesson2.last_slide } };
  await browser.close();
  console.log(JSON.stringify(results, null, 1));
})().catch((e) => { console.error('FAIL', e); process.exit(1); });
