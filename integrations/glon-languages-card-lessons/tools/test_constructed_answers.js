const { chromium } = require('playwright');
const assert = require('assert');
const BASE = process.env.GLON_VOCAB_BASE || 'https://preview.canto.tungjung.nz/experimental/vocabulary-01';

async function info(f) {
  return await f.evaluate(() => {
    const root = document.querySelector('#glon-root');
    const prog = (root.querySelector('.progress')?.textContent || '').match(/Card (\d+) \/ (\d+)/);
    return {
      cur: prog ? +prog[1] : 0, total: prog ? +prog[2] : 0,
      target: root.querySelector('.target')?.innerText || '',
      jyut: root.querySelector('.jyutping')?.innerText || '',
      text: root.innerText,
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
      await f.waitForTimeout(70);
      await f.locator('[data-glon-event="next"]').first().click();
    } else throw new Error('stuck at ' + JSON.stringify(st).slice(0, 200));
    await f.waitForTimeout(90);
  }
  throw new Error('did not reach ' + n);
}
async function reveal(f) {
  const st = await info(f);
  if (!st.jyut && st.reveal) {
    await f.locator('[data-glon-event="reveal"]').first().click();
    await f.waitForTimeout(300);
  }
  return await info(f);
}
async function openTrack(page, track) {
  await page.goto(BASE + '/student/?lesson=fsi-original-25-day-01&track=' + track, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1200);
  await page.evaluate(() => localStorage.clear());
  await page.goto(BASE + '/student/?lesson=fsi-original-25-day-01&track=' + track, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1100);
  const fl = page.frameLocator('#lesson-frame');
  const start = fl.getByRole('button', { name: /^Start/ });
  if (await start.count() && await start.first().isVisible().catch(() => false)) await start.first().click();
  await page.waitForTimeout(700);
  return page.frames().find(f => f.url().includes('preview.html'));
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'canto', password: 'test' }, viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 220)); });
  page.on('pageerror', e => errs.push('PAGEERR ' + e.message));

  // Evaluation landing page vocabulary bank table correction.
  await page.goto(BASE + '/evaluation/', { waitUntil: 'networkidle' });
  const rows = await page.locator('table tbody tr').allInnerTexts();
  const gradRow = rows.find(x => x.includes('畢唔到業')) || '';
  console.log('bank row:', gradRow.replace(/\t/g, ' | '));
  assert(gradRow.includes('bat1 m4 dou2 jip6'));
  assert(!gradRow.includes('bat6'));

  let f = await openTrack(page, 'normal');
  let st = await gotoCard(f, 31); // gloss-only vocabulary bank explain card
  console.log('vocab bank card:', st.text.slice(0, 220).replace(/\n/g, ' / '));
  assert(st.text.includes('畢唔到業 (bat1 m4 dou2 jip6)'));
  assert(!/bat6/.test(st.text));

  // Constructed answers: every previously missing word now renders all syllables.
  const checks = [
    [48, '雖然佢識講廣東話，但係佢好怕講。', 'paa3 gong2'],
    [50, '雖然佢好勤力讀書，但係佢畢唔到業。', null],
    [52, '雖然佢已經結咗婚，但係佢仲有好多女朋友。', 'git3 zo2 fan1'],
    [54, '雖然我學咗三年廣東話，但係有時仲係聽唔明。', 'saam1 nin4'],
    [61, '雖然我返工好忙，但係我每晚都聽廣東話。', 'mui5 maan5'],
  ];
  for (const [num, target, needle] of checks) {
    st = await gotoCard(f, num);
    st = await reveal(f);
    console.log('normal ' + num + ' target:', st.target);
    console.log('normal ' + num + ' jyutping:', st.jyut);
    console.log('normal ' + num + ' audio:', st.audio);
    assert.equal(st.target, target);
    if (needle) assert(st.jyut.includes(needle), `${num} missing ${needle}`);
    if (num === 50) {
      assert.equal(st.jyut.trim(), 'seoi1 jin4 keoi5 hou2 kan4 lik6 duk6 syu1 daan6 hai6 keoi5 bat1 m4 dou2 jip6');
      assert(st.audio.includes('fsi25c-s-833d72de75'));
    }
  }

  // Fast track equivalent constructed answer slide 42.
  f = await openTrack(page, 'fast');
  st = await gotoCard(f, 42);
  st = await reveal(f);
  console.log('fast 42 target:', st.target);
  console.log('fast 42 jyutping:', st.jyut);
  assert.equal(st.target, '雖然佢好勤力讀書，但係佢畢唔到業。');
  assert.equal(st.jyut.trim(), 'seoi1 jin4 keoi5 hou2 kan4 lik6 duk6 syu1 daan6 hai6 keoi5 bat1 m4 dou2 jip6');
  assert(st.audio.includes('fsi25c-s-833d72de75'));

  console.log('logs', errs);
  assert.equal(errs.filter(x => /PAGEERR|glon_load|Error/.test(x)).length, 0);
  await browser.close();
  console.log('CONSTRUCTED_ANSWERS_OK');
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
