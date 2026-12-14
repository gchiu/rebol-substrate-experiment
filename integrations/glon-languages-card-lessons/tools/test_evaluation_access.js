const { chromium } = require('playwright');
const assert = require('assert');
const BASE = process.env.GLON_VOCAB_BASE || 'https://preview.canto.tungjung.nz/experimental/vocabulary-01';
const SHOTS = process.env.GLON_VOCAB_EVIDENCE || null;
async function waitForCard(page, needle) {
  await page.waitForFunction((n) => {
    const f = document.getElementById('lesson-frame');
    try {
      const d = f && f.contentDocument;
      return !!(d && d.body && d.body.innerText.includes(n));
    } catch (_) { return false; }
  }, needle, { timeout: 15000 });
}
(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'canto', password: 'test' }, viewport: { width: 1360, height: 900 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.type() + ': ' + m.text().slice(0, 250)); });
  page.on('pageerror', e => errs.push('PAGEERR: ' + e.message));

  await page.goto(BASE + '/evaluation/', { waitUntil: 'networkidle' });
  const title = await page.locator('h1').innerText();
  assert(title.includes('Vocabulary-first'));
  const htmlText = await page.content();
  assert(!htmlText.includes('160.30.240.168'), 'evaluation page must not expose raw IP');
  assert(!/:9481\b/.test(htmlText), 'evaluation page must not expose non-standard port URL');
  const directLinks = await page.locator('.direct-link').allInnerTexts();
  assert(directLinks.some(x => x.includes('https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/?lesson=fsi-original-25-day-01&track=normal')), 'corrected domain lesson URL');
  const table = await page.locator('table tbody tr').allInnerTexts();
  console.log('audio-gap rows', table.length, table.map(x => x.replace(/\t/g, ' | ')));
  assert.equal(table.length, 8);
  assert((await page.content()).includes('saam1 nin4'));
  const hrefs = await page.locator('.launch').evaluateAll(es => es.map(e => e.getAttribute('href')));
  console.log('launch hrefs', hrefs);
  assert(hrefs[0].includes('track=normal') && hrefs[1].includes('track=fast'));

  // Click Normal direct link
  await page.locator('.launch').first().click();
  await page.waitForURL(/student\/\?lesson=fsi-original-25-day-01&track=normal/);
  await page.waitForTimeout(1600);
  const goals = page.frameLocator('#lesson-frame');
  await goals.getByRole('button', { name: /^Start/ }).first().waitFor({ timeout: 10000 });
  assert.equal(await page.locator('#track-select').inputValue(), 'normal');
  await goals.getByRole('button', { name: /^Start/ }).first().click();
  await waitForCard(page, 'Card 1 / 61');
  let frame = page.frames().find(f => f.url().includes('preview.html'));
  assert(frame.url().includes('lessonId=fsi-original-25-day-01&') || frame.url().includes('lessonId=fsi-original-25-day-01'));
  let txt = await frame.locator('#glon-root').innerText();
  assert(txt.includes('Card 1 / 61'), 'normal direct lesson 61 cards: ' + txt.slice(0, 80));
  const sw = page.locator('#lesson-track-switch');
  assert(await sw.isVisible(), 'track switch visible in lesson');
  assert(await sw.locator('[data-track="normal"]').evaluate(e => e.classList.contains('active')));
  console.log('normal direct link:', txt.split('\n')[0], 'switch visible', await sw.isVisible());
  if (SHOTS) await page.screenshot({ path: SHOTS + '/lesson-normal-track-switch.png' });

  // Switch to Fast via in-lesson switch
  await sw.locator('[data-track="fast"]').click();
  await waitForCard(page, 'Card 1 / 53');
  frame = page.frames().find(f => f.url().includes('preview.html'));
  assert(frame.url().includes('lessonId=fsi-original-25-day-01-fast'), 'fast content id: ' + frame.url().slice(0, 180));
  txt = await frame.locator('#glon-root').innerText();
  assert(txt.includes('Card 1 / 53'), 'fast switch 53 cards: ' + txt.slice(0, 100));
  assert(await sw.locator('[data-track="fast"]').evaluate(e => e.classList.contains('active')));
  console.log('after in-lesson switch to fast:', txt.split('\n')[0], 'track sel', await page.locator('#track-select').inputValue());
  if (SHOTS) await page.screenshot({ path: SHOTS + '/lesson-fast-track-switch.png' });

  // Switch back to Normal via in-lesson switch
  await sw.locator('[data-track="normal"]').click();
  await waitForCard(page, 'Card 1 / 61');
  frame = page.frames().find(f => f.url().includes('preview.html'));
  assert(!frame.url().includes('-fast'), 'normal content id restored');
  txt = await frame.locator('#glon-root').innerText();
  assert(txt.includes('Card 1 / 61'), 'normal switch back 61 cards: ' + txt.slice(0, 100));
  console.log('after in-lesson switch back to normal:', txt.split('\n')[0], 'track sel', await page.locator('#track-select').inputValue());

  // Direct fast link in fresh context-ish navigation
  await page.goto(BASE + '/student/?lesson=fsi-original-25-day-01&track=fast', { waitUntil: 'networkidle' });
  await page.waitForTimeout(1400);
  assert.equal(await page.locator('#track-select').inputValue(), 'fast');
  const goals2 = page.frameLocator('#lesson-frame');
  // May resume saved fast slide or show goals; robust check frame content or Start
  const start2 = goals2.getByRole('button', { name: /^Start/ });
  if (await start2.count() && await start2.first().isVisible().catch(()=>false)) await start2.first().click();
  await waitForCard(page, ' / 53');
  frame = page.frames().find(f => f.url().includes('preview.html'));
  assert(frame.url().includes('lessonId=fsi-original-25-day-01-fast'));
  txt = await frame.locator('#glon-root').innerText();
  assert(/Card \d+ \/ 53/.test(txt), 'direct fast link 53-card lesson: ' + txt.slice(0, 100));
  console.log('fast direct link:', (txt.match(/Card \d+ \/ 53/) || [''])[0]);
  console.log('logs', errs);
  assert.equal(errs.filter(x => /PAGEERR|glon_load|Error/.test(x)).length, 0);
  await browser.close();
  console.log('EVAL_UI_OK');
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
