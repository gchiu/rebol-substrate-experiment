const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const BASE = process.env.GLON_VOCAB_BASE || 'https://preview.canto.tungjung.nz/experimental/vocabulary-01';
async function info(f) {
  return await f.evaluate(() => {
    const root = document.querySelector('#glon-root');
    const prog = (root.querySelector('.progress')?.textContent || '').match(/Card (\d+) \/ (\d+)/);
    return {
      cur: prog ? +prog[1] : 0, total: prog ? +prog[2] : 0,
      target: root.querySelector('.target')?.innerText || '',
      jyut: root.querySelector('.jyutping')?.innerText || '',
      text: root.innerText.slice(0, 500),
      audio: [...root.querySelectorAll('[data-glon-value]')].map(e => e.getAttribute('data-glon-value')),
      next: !!root.querySelector('[data-glon-event="next"]'),
      reveal: !!root.querySelector('[data-glon-event="reveal"]'),
    };
  });
}
async function gotoCard(f, n) {
  for (let guard = 0; guard < 100; guard++) {
    const st = await info(f);
    if (st.cur === n) return st;
    if (st.next) await f.locator('[data-glon-event="next"]').first().click();
    else if (st.reveal) {
      await f.locator('[data-glon-event="reveal"]').first().click();
      await f.waitForTimeout(80);
      await f.locator('[data-glon-event="next"]').first().click();
    } else throw new Error('stuck at ' + JSON.stringify(st));
    await f.waitForTimeout(120);
  }
  throw new Error('did not reach ' + n);
}
async function openTrack(page, track) {
  await page.goto(BASE + '/student/?lesson=fsi-original-25-day-01&track=' + track, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1200);
  const fl = page.frameLocator('#lesson-frame');
  const start = fl.getByRole('button', { name: /^Start/ });
  if (await start.count() && await start.first().isVisible().catch(()=>false)) await start.first().click();
  else {
    const st = await page.evaluate(() => { const f=document.getElementById('lesson-frame'); try{return f.contentDocument.body.innerText;}catch(_){return '';} });
    if (!/Card \d+ \/ /.test(st)) { await start.first().waitFor({timeout:5000}); await start.first().click(); }
  }
  await page.waitForTimeout(800);
  return page.frames().find(f => f.url().includes('preview.html'));
}
(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'canto', password: 'test' }, viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  const errs = []; const audioReqs = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 220)); });
  page.on('pageerror', e => errs.push('PAGEERR ' + e.message));
  page.on('response', r => { if (/fsi25c-s-7eb64cceb6/.test(r.url())) audioReqs.push({ url: r.url().replace(BASE, ''), status: r.status() }); });

  // Normal track slide 39
  let f = await openTrack(page, 'normal');
  let st = await gotoCard(f, 39);
  assert.equal(st.total, 61);
  await f.locator('[data-glon-event="reveal"]').click();
  await f.waitForTimeout(350);
  st = await info(f);
  console.log('normal 39 target:', st.target);
  console.log('normal 39 jyutping:', st.jyut);
  console.log('normal 39 audio:', st.audio);
  assert.equal(st.target, '有呀，雖然好忙，但係我每日都練習。');
  assert(st.jyut.includes('lin6 zaap6'), 'corrected jyutping lin6 zaap6');
  assert(!/都練。/.test(st.target));
  assert(st.audio.includes('fsi25c-s-7eb64cceb6'), 'new audio resource ');
  // click Listen and verify audio file served
  await f.locator('[data-glon-value="fsi25c-s-7eb64cceb6"]').first().click();
  await page.waitForTimeout(700);
  console.log('audio responses:', audioReqs);
  assert(audioReqs.some(x => x.status === 200 || x.status === 206), 'new audio fetched successfully');

  // Slides 58, 59 short form alignment
  st = await gotoCard(f, 58);
  await f.locator('[data-glon-event="reveal"]').click(); await f.waitForTimeout(350);
  st = await info(f);
  console.log('normal 58 target:', st.target, '| jyutping:', st.jyut);
  assert.equal(st.target, '你咁忙，仲有冇練廣東話呀？');
  assert(st.jyut.includes('lin6 gwong2 dung1 waa2'), '58 short form lin6');
  assert(!st.jyut.includes('lin6 zaap6'), '58 no long form');
  st = await gotoCard(f, 59);
  await f.locator('[data-glon-event="reveal"]').click(); await f.waitForTimeout(350);
  st = await info(f);
  console.log('normal 59 target:', st.target, '| jyutping:', st.jyut);
  assert.equal(st.target, '雖然好忙，但係我每日都練。');
  assert(st.jyut.includes('dou1 lin6') && !st.jyut.includes('lin6 zaap6'), '59 short form lin6 only');

  // Fast track slide 31 (fresh local state so normal's slide position does not resume)
  await page.evaluate(() => localStorage.clear());
  f = await openTrack(page, 'fast');
  st = await gotoCard(f, 31);
  await f.locator('[data-glon-event="reveal"]').click(); await f.waitForTimeout(350);
  st = await info(f);
  console.log('fast 31 target:', st.target);
  console.log('fast 31 jyutping:', st.jyut);
  console.log('fast 31 audio:', st.audio);
  assert.equal(st.total, 53);
  assert.equal(st.target, '有呀，雖然好忙，但係我每日都練習。');
  assert(st.jyut.includes('lin6 zaap6'));
  assert(st.audio.includes('fsi25c-s-7eb64cceb6'));
  console.log('logs', errs);
  assert.equal(errs.filter(x => /PAGEERR|glon_load|Error/.test(x)).length, 0);
  await browser.close();
  console.log('SLIDE39_OK');
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
