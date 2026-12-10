const { chromium } = require('playwright');
const BASE = process.env.S7_BASE || 'https://160.30.240.168:9456';
const BASIC = process.env.S7_BASIC_USER ? { username: process.env.S7_BASIC_USER, password: process.env.S7_BASIC_PASS || '' } : null;
const A = { u: process.env.S7_USER_A, p: process.env.S7_PASS_A };
const B = { u: process.env.S7_USER_B, p: process.env.S7_PASS_B };
const KEY = 'cantonese-foundations:expr:s7-switch-' + Date.now();
async function login(page, u, p) {
  await page.goto(BASE + '/student/', { waitUntil: 'domcontentloaded' });
  await page.evaluate(async ({ u, p }) => {
    const r = await fetch('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ username: u, password: p }).toString() });
    if (!r.ok) throw new Error('login ' + r.status);
  }, { u, p });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.Cloud && window.Learner && window.__schedule, null, { timeout: 20000 });
  await page.waitForFunction(() => !!localStorage.getItem('glon-cloud-profile-v1:' + JSON.parse(localStorage.getItem('glon-cloud-student-v1') || '0')), null, { timeout: 2000 }).catch(() => {});
  await page.waitForFunction(() => window.Cloud.pendingCount() === 0, null, { timeout: 20000 }).catch(() => {});
}
async function logout(page) {
  await page.evaluate(async () => {
    const s = await (await fetch('/api/session')).json();
    if (s && s.csrf) await fetch('/api/logout', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'X-CSRF-Token': s.csrf }, body: '' });
  });
  await page.waitForTimeout(300);
}
async function addEvent(page) {
  await page.evaluate((key) => {
    const L = window.Learner, ps = L.loadProfiles();
    const sid = localStorage.getItem('glon-cloud-student-v1') || '';
    const id = localStorage.getItem('glon-cloud-profile-v1:' + sid);
    const p = ps.find((x) => x.id === id) || L.getActive() || ps[ps.length - 1];
    L.review(p, key, 'recall', 2, L.nowDay(), window.__schedule);
    L.saveProfiles(ps);
  }, KEY);
}
async function events(page, key) {
  return page.evaluate(async (key) => {
    let after = '', rows = [];
    for (;;) {
      const r = await fetch('/api/sync?course=cantonese-foundations&after=' + encodeURIComponent(after));
      const d = await r.json(); rows.push(...(d.rows || []));
      if (d.done || !d.next) break; after = d.next;
    }
    const out = [];
    for (const row of rows) for (const h of (row.state && row.state.history) || []) if (h.itemKey === key) out.push(h);
    return out;
  }, key);
}
(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, serviceWorkers: 'block', ...(BASIC ? { httpCredentials: BASIC } : {}) });
  const page = await ctx.newPage();
  await login(page, A.u, A.p);
  await page.waitForTimeout(2500);
  await page.route('**/api/lesson?**', async (route) => { if (route.request().method() === 'PUT') { await route.abort(); return; } await route.continue(); });
  await addEvent(page);
  await page.evaluate(() => { window.__f = window.Cloud.flush(); });
  await page.evaluate(() => window.__f).catch(() => {});
  await page.waitForTimeout(400);
  const beforeSwitch = await page.evaluate(() => ({ pending: window.Cloud.pendingCount(), keys: window.Cloud.pendingKeys() }));
  await logout(page);
  await login(page, B.u, B.p);
  await page.waitForTimeout(1500);
  const afterSwitch = await page.evaluate(() => ({ pending: window.Cloud.pendingCount(), status: window.Cloud.status() }));
  const bEvents = await events(page, KEY);
  await logout(page);
  await page.unroute('**/api/lesson?**');
  await login(page, A.u, A.p);
  await page.waitForTimeout(2500);
  const backPending = await page.evaluate(() => ({ pending: window.Cloud.pendingCount(), keys: window.Cloud.pendingKeys() }));
  await page.evaluate(() => { window.__f2 = window.Cloud.flush(); });
  await page.evaluate(() => window.__f2);
  await page.waitForFunction(() => window.Cloud.pendingCount() === 0, null, { timeout: 20000 });
  const aEvents = await events(page, KEY);
  console.log(JSON.stringify({ beforeSwitch, afterSwitch, bEvents: bEvents.length, backPending, aEvents: aEvents.length, aUnique: new Set(aEvents.map((e) => e.id)).size }, null, 1));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
