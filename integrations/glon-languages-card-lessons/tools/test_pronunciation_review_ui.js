const { chromium } = require('playwright');
const assert = require('assert');
const BASE = process.env.GLON_VOCAB_BASE || 'https://preview.canto.tungjung.nz/experimental/vocabulary-01';
(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'canto', password: 'test' }, viewport: { width: 1360, height: 950 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 200)); });
  page.on('pageerror', e => errs.push('PAGEERR ' + e.message));
  await page.goto(BASE + '/pronunciation-review/', { waitUntil: 'networkidle' });
  await page.waitForSelector('details.group', { timeout: 10000 });
  const reviewHtml = await page.content();
  assert(!reviewHtml.includes('160.30.240.168') && !/:9481\b/.test(reviewHtml), 'review page must not expose raw IP/high port');
  assert((await page.locator('a[href$="record.html"]').count()) >= 1, 'recording link on review page');
  const groups = page.locator('details.group');
  const count = await groups.count();
  console.log('rendered groups', count);
  assert(count === 64, 'expected 64 groups, got ' + count);
  const stats = await page.locator('#stats').innerText();
  console.log('stats:', stats.replace(/\n/g, ' ').slice(0, 250));
  assert(stats.includes('209') && stats.includes('281') && stats.includes('64'));
  // Open the top group (already open) and inspect an entry.
  const first = groups.first();
  assert((await first.locator('summary').innerText()).includes('咁'));
  const entriesCount = await first.locator('.entry').count();
  console.log('top group entries', entriesCount);
  assert(entriesCount > 0);
  const entry = first.locator('.entry').first();
  const zhDiff = await entry.locator('.zh .diff').allInnerTexts();
  const jyutDiff = await entry.locator('.jyut .diff').allInnerTexts();
  const baseDiff = await entry.locator('.base-unit.diff').allInnerTexts();
  const audio = entry.locator('audio');
  console.log('first entry zhDiff', zhDiff, 'jyutDiff', jyutDiff, 'baseDiff', baseDiff, 'audio', await audio.getAttribute('src'));
  assert(zhDiff.includes('咁'));
  assert(jyutDiff.includes('gam2'));
  assert(baseDiff.join(' ').includes('gam3'));
  const audioSrc = await audio.getAttribute('src') || '';
  assert(audioSrc.startsWith('../audio/'), audioSrc);
  const resolvedAudio = await audio.evaluate((el) => new URL(el.getAttribute('src'), location.href).pathname);
  if (new URL(BASE).pathname !== '/') {
    assert(resolvedAudio.startsWith(new URL(BASE).pathname.replace(/\/$/, '') + '/audio/'), resolvedAudio);
  }
  // Ensure non-diff contextual tokens are not highlighted (highlight only differing syllables).
  const allJyut = await entry.locator('.jyut').locator('span.diff').count();
  assert(allJyut === jyutDiff.length);
  // Check entry 209 sample exists via search in all groups; inspect specific entry by expanding all.
  await page.locator('#expand-all').click();
  await page.waitForTimeout(200);
  const targetEntry = page.locator('.entry', { has: page.locator('.zh', { hasText: '雖然我返工好忙' }) }).first();
  assert(await targetEntry.count(), 'expected flagged prototype sentence entry');
  const tJyutDiff = await targetEntry.locator('.jyut .diff').allInnerTexts();
  const tBaseDiff = await targetEntry.locator('.base-unit.diff').allInnerTexts();
  console.log('target entry diff', tJyutDiff, tBaseDiff);
  assert(tJyutDiff.includes('teng1') && tBaseDiff.join(' ').includes('ting1'));
  // Landing page link.
  await page.goto(BASE + '/evaluation/', { waitUntil: 'networkidle' });
  const link = await page.locator('a[href$="pronunciation-review/"]').count();
  assert(link >= 1);
  assert((await page.locator('a[href$="record.html"]').count()) >= 1, 'recording link on evaluation page');
  console.log('logs', errs);
  assert.equal(errs.filter(x => /PAGEERR|Error/.test(x)).length, 0);
  await browser.close();
  console.log('PRONUNCIATION_REVIEW_UI_OK');
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
