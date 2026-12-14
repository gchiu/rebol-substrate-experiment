#!/usr/bin/env node
// Browser check: the existing preview host/player runs both 78-card sections
// in separate page loads (fresh runtime each) with no host/runtime changes.
const fs = require('fs');
const { chromium } = require('playwright');

const BASE = process.env.GLON_VOCAB_BASE || 'https://preview.canto.tungjung.nz/experimental/vocabulary-01';
const SECTIONS = process.env.GLON_VOCAB_SECTIONS || '/tmp/vocab-01a-sections';
const strip = s => s.replace(/^\s*narrate\s+\[[^\]]*\]\s*$/gm, '');

async function state(page) {
  return await page.evaluate(() => {
    const root = document.querySelector('#glon-root');
    const prog = (root.querySelector('.progress')?.textContent || '').match(/(\d+)\s*\/\s*(\d+)/);
    return {
      total: prog ? Number(prog[2]) : 0,
      complete: !!root.querySelector('.card.complete'),
      next: !!root.querySelector('[data-glon-event="next"]'),
      reveal: !!root.querySelector('[data-glon-event="reveal"]'),
    };
  });
}
async function runSection(page, name, expectedTotal) {
  const src = strip(fs.readFileSync(SECTIONS + '/' + name, 'utf8'));
  const b64 = Buffer.from(src, 'utf8').toString('base64');
  const url = BASE + '/preview.html?lessonId=' + encodeURIComponent('section-test-' + name) +
    '#bundle=' + encodeURIComponent(b64);
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForTimeout(800);
  await page.locator('#glon-root .card').first().waitFor({ timeout: 10000 });
  let st = await state(page);
  if (st.total !== expectedTotal) throw new Error(name + ' total ' + st.total + ' != ' + expectedTotal);
  for (let guard = 0; guard < expectedTotal + 10; guard++) {
    st = await state(page);
    if (st.complete) break;
    if (st.next) await page.locator('#glon-root [data-glon-event="next"]').first().click();
    else if (st.reveal) {
      await page.locator('#glon-root [data-glon-event="reveal"]').first().click();
      await page.waitForTimeout(60);
      await page.locator('#glon-root [data-glon-event="next"]').first().click();
    } else throw new Error('stuck in ' + name);
    await page.waitForTimeout(45);
  }
  st = await state(page);
  if (!st.complete) throw new Error(name + ' did not complete');
  console.log(name + ': completed ' + expectedTotal + ' cards via unmodified preview host');
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const ctx = await browser.newContext({
    ignoreHTTPSErrors: true,
    httpCredentials: { username: 'canto', password: 'test' },
    viewport: { width: 1280, height: 900 },
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 200)); });
  page.on('pageerror', e => errors.push('PAGEERR ' + e.message));
  await runSection(page, 'section1.glon', 50);
  await runSection(page, 'section2.glon', 28);
  if (errors.length) throw new Error('runtime errors: ' + JSON.stringify(errors));
  console.log('78 cards delivered across two sections; SECTIONAL_BROWSER_OK');
  await browser.close();
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
