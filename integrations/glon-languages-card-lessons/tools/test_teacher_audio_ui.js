const { chromium } = require('playwright');
const assert = require('assert');
const { spawn, execFileSync } = require('child_process');
const fs = require('fs');
const https = require('https');
const path = require('path');

const REPO = path.resolve(__dirname, '../../..');
const PREVIEW = '/var/tmp/glon-fsi-vocab-01-preview';
const CADDY = process.env.GLON_CADDY || '/home/graham/.local/bin/caddy';
const CERT = '/var/tmp/glon-fsi-intermediate-preview/cert.pem';
const KEY = '/var/tmp/glon-fsi-intermediate-preview/key.pem';
const UI_PORT = 9583;
const API_PORT = 9593;
const PREVIEW_PATH = '/experimental/vocabulary-01';
const BASE = process.env.GLON_VOCAB_BASE || `https://127.0.0.1:${UI_PORT}${PREVIEW_PATH}`;
const USE_EXTERNAL = !!process.env.GLON_VOCAB_BASE;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function getJson(url) {
  return new Promise((resolve, reject) => {
    const req = https.get(url, {
      rejectUnauthorized: false,
      headers: { Authorization: 'Basic ' + Buffer.from('teacher:test').toString('base64') },
    }, (res) => {
      let body = '';
      res.on('data', (d) => { body += d; });
      res.on('end', () => {
        if (res.statusCode !== 200) return reject(new Error('HTTP ' + res.statusCode));
        try { resolve(JSON.parse(body)); } catch (e) { reject(e); }
      });
    });
    req.on('error', reject);
    req.setTimeout(3000, () => req.destroy(new Error('timeout')));
  });
}

async function waitReady(url, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  let lastErr = null;
  while (Date.now() < deadline) {
    try {
      const data = await getJson(url);
      if (data && data.ok !== false) return;
    } catch (e) {
      lastErr = e;
    }
    await sleep(150);
  }
  throw new Error('service did not become ready: ' + (lastErr && lastErr.message));
}

function makeFixture() {
  const root = fs.mkdtempSync('/var/tmp/glon-teacher-audio-ui-');
  const sharedDir = path.join(root, 'shared-preview');
  fs.mkdirSync(path.join(sharedDir, 'student'), { recursive: true });
  fs.writeFileSync(path.join(sharedDir, 'student', 'index.html'),
    '<!doctype html><title>shared preview</title><script>try{localStorage.setItem("glon-l3-profiles-v1","shared-value")}catch(_){}</script><h1>SHARED_PREVIEW_OK</h1>');
  const prDir = path.join(root, 'pronunciation-review');
  const audioDir = path.join(root, 'audio');
  fs.mkdirSync(prDir, { recursive: true });
  fs.mkdirSync(audioDir, { recursive: true });
  for (const fn of ['record.html', 'index.html', 'selection.json']) {
    fs.copyFileSync(path.join(REPO, 'integrations/glon-languages-card-lessons/vocabulary/pronunciation-review', fn),
      path.join(prDir, fn));
  }
  fs.copyFileSync(path.join(PREVIEW, 'lexicon.json'), path.join(root, 'lexicon.json'));
  fs.copyFileSync(path.join(PREVIEW, 'audio/manifest.json'), path.join(audioDir, 'manifest.json'));
  for (const fn of ['version.js', 'register-sw.js', 'sw.js']) {
    fs.copyFileSync(path.join(PREVIEW, fn), path.join(root, fn));
  }
  const pathTestDir = path.join(root, 'path-test');
  fs.mkdirSync(pathTestDir, { recursive: true });
  fs.writeFileSync(path.join(pathTestDir, 'index.html'),
    '<!doctype html><title>path isolation</title><script src="../version.js"></script><script src="../register-sw.js"></script><h1>PATH_TEST_OK</h1>');
  for (const fn of fs.readdirSync(path.join(PREVIEW, 'audio'))) {
    if (fn.endsWith('.wav')) {
      fs.symlinkSync(path.join(PREVIEW, 'audio', fn), path.join(audioDir, fn));
    }
  }
  const teacherHash = execFileSync(CADDY, ['hash-password', '--plaintext', 'test'], { encoding: 'utf8' }).trim();
  const cantoHash = execFileSync(CADDY, ['hash-password', '--plaintext', 'test'], { encoding: 'utf8' }).trim();
  const caddyfile = path.join(root, 'Caddyfile');
  fs.writeFileSync(caddyfile, `{
    admin off
    auto_https off
    servers {
        protocols h1 h2
    }
}
https://127.0.0.1:${UI_PORT} {
    tls ${CERT} ${KEY}
    redir /experimental/vocabulary-01 /experimental/vocabulary-01/evaluation/ permanent
    redir /experimental/vocabulary-01/ /experimental/vocabulary-01/evaluation/ permanent
    handle /experimental/vocabulary-01/pronunciation-review/api/recording/* {
        uri strip_prefix /experimental/vocabulary-01
        request_header -X-Glon-Recording-Auth
        basic_auth {
            teacher ${teacherHash}
        }
        reverse_proxy 127.0.0.1:${API_PORT} {
            header_up X-Glon-Recording-Auth "teacher"
        }
    }
    handle /experimental/vocabulary-01/pronunciation-review/api/* {
        uri strip_prefix /experimental/vocabulary-01
        basic_auth {
            canto ${cantoHash}
            teacher ${teacherHash}
        }
        reverse_proxy 127.0.0.1:${API_PORT}
    }
    handle /experimental/vocabulary-01/* {
        uri strip_prefix /experimental/vocabulary-01
        basic_auth {
            canto ${cantoHash}
            teacher ${teacherHash}
        }
        root * ${root}
        file_server
        encode gzip
    }
    handle {
        basic_auth {
            canto ${cantoHash}
            teacher ${teacherHash}
        }
        root * ${sharedDir}
        file_server
        encode gzip
    }
}
`);
  const apiLog = fs.openSync(path.join(root, 'api.log'), 'w');
  const caddyLog = fs.openSync(path.join(root, 'caddy.log'), 'w');
  const api = spawn('python3', ['-u',
    path.join(REPO, 'integrations/glon-languages-card-lessons/vocabulary/pronunciation-review/server.py'),
    '--root', root, '--host', '127.0.0.1', '--port', String(API_PORT)],
    { stdio: ['ignore', apiLog, apiLog] });
  const caddy = spawn(CADDY, ['run', '--config', caddyfile, '--adapter', 'caddyfile'],
    { stdio: ['ignore', caddyLog, caddyLog] });
  return { root, api, caddy };
}

async function stopFixture(fx) {
  if (!fx) return;
  for (const p of [fx.caddy, fx.api]) {
    if (p && !p.killed) {
      try { p.kill('SIGTERM'); } catch (_) {}
    }
  }
  await sleep(250);
  for (const p of [fx.caddy, fx.api]) {
    if (p && p.exitCode === null) {
      try { p.kill('SIGKILL'); } catch (_) {}
    }
  }
  try { fs.rmSync(fx.root, { recursive: true, force: true }); } catch (_) {}
}

async function runChecks() {
  const browser = await chromium.launch({ headless: true, args: [
    '--no-sandbox', '--ignore-certificate-errors',
    '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
    '--autoplay-policy=no-user-gesture-required'
  ] });
  try {
    const ctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'teacher', password: 'test' }, viewport: { width: 1360, height: 900 } });
    const page = await ctx.newPage();
    const errs = [];
    page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 220)); });
    page.on('pageerror', e => errs.push('PAGEERR ' + e.message));
    await page.goto(BASE + '/pronunciation-review/record.html', { waitUntil: 'networkidle' });
    await page.waitForFunction(() => document.getElementById('current-han').textContent.trim().length > 0, null, { timeout: 10000 });
    const recordHtml = await page.content();
    assert(!recordHtml.includes('160.30.240.168') && !/:9481\b/.test(recordHtml), 'record page must not expose raw IP/high port');
    console.log('initial:', await page.locator('#queue-pos').innerText(), '|', await page.locator('#current-han').innerText(), '|', await page.locator('#current-gloss').innerText());
    assert.equal(await page.locator('#current-han').innerText(), '勤力');
    assert.equal(await page.locator('#jyutping-input').inputValue(), 'kan4 lik6');
    assert.equal(await page.locator('#current-gloss').innerText(), 'hard-working');
    assert((await page.locator('#current-lexid').innerText()).includes('w:勤力'));
    for (const label of ['Record', 'Stop', 'Listen', 'Re-record', 'Save']) {
      assert(await page.getByRole('button', { name: new RegExp(label) }).count() > 0, 'missing control ' + label);
    }
    const stats0 = await page.locator('#stats').innerText();
    assert(/8\s+MISSING IN SCOPE/i.test(stats0), stats0);

    // Record -> Stop -> Listen -> Re-record -> Stop
    await page.locator('#btn-record').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording'), null, { timeout: 5000 });
    await page.waitForTimeout(700);
    await page.locator('#btn-stop').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording ready'), null, { timeout: 8000 });
    const src1 = await page.locator('#playback').getAttribute('src');
    console.log('recording ready:', await page.locator('#record-meta').innerText(), 'src', (src1 || '').slice(0, 20));
    assert((src1 || '').startsWith('blob:'));
    assert(await page.locator('#btn-listen').isEnabled());
    await page.locator('#btn-listen').click();
    await page.waitForTimeout(150);
    await page.locator('#btn-rerecord').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording'), null, { timeout: 5000 });
    await page.waitForTimeout(800);
    await page.locator('#btn-stop').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording ready'), null, { timeout: 8000 });

    // Correct pronunciation before saving.
    await page.locator('#jyutping-input').fill('kan4 lik5');
    assert(await page.locator('#jyutping-input').evaluate(e => e.classList.contains('changed')));
    await page.locator('#btn-save').click();
    await page.waitForFunction(() => document.getElementById('current-han').textContent.trim() === '讀書', null, { timeout: 12000 });
    console.log('after save next:', await page.locator('#queue-pos').innerText(), '|', await page.locator('#current-han').innerText());
    const stats1 = await page.locator('#stats').innerText();
    console.log('stats after save:', stats1.replace(/\n/g, ' '));
    assert(/7\s+MISSING IN SCOPE/i.test(stats1));
    assert(/1\s+DRAFTS PENDING APPROVAL/i.test(stats1));
    const draftCard = page.locator('#drafts .draft-card').first();
    assert((await draftCard.innerText()).includes('勤力'));
    assert((await draftCard.innerText()).toLowerCase().includes('pronunciation corrected'));
    assert((await draftCard.innerText()).includes('kan4 lik5'));
    await draftCard.locator('[data-draft-listen]').click();
    await page.waitForTimeout(350);
    // Approve draft -> published.
    await draftCard.locator('[data-approve]').click();
    await page.waitForFunction(() => /1\s+APPROVED/i.test(document.getElementById('stats').innerText), null, { timeout: 10000 });
    const stats2 = await page.locator('#stats').innerText();
    console.log('stats after approve:', stats2.replace(/\n/g, ' '));
    assert(/7\s+MISSING IN SCOPE/i.test(stats2));
    assert(/0\s+DRAFTS PENDING APPROVAL/i.test(stats2));
    assert(/1\s+APPROVED/i.test(stats2));
    assert((await page.locator('#approved').innerText()).includes('勤力'));
    const publishedButton = page.locator('#approved [data-published-listen]').first();
    const publishedHref = await publishedButton.getAttribute('data-published-listen');
    assert(publishedHref.startsWith('../audio/'), publishedHref);
    const publishedPath = await publishedButton.evaluate((el) => new URL(el.getAttribute('data-published-listen'), location.href).pathname);
    assert(publishedPath.includes(PREVIEW_PATH + '/audio/'), publishedPath);
    const publishedStatus = await page.evaluate(async (u) => (await fetch(u)).status, publishedHref);
    assert.equal(publishedStatus, 200);

    // Record next (讀書), save draft, then use draft Re-record to discard and reselect it.
    await page.locator('#btn-record').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording'), null, { timeout: 5000 });
    await page.waitForTimeout(800);
    await page.locator('#btn-stop').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording ready'), null, { timeout: 8000 });
    await page.locator('#btn-save').click();
    await page.waitForFunction(() => document.getElementById('current-han').textContent.trim() === '畢唔到業', null, { timeout: 12000 });
    const stats3 = await page.locator('#stats').innerText();
    assert(/6\s+MISSING IN SCOPE/i.test(stats3));
    assert(/1\s+DRAFTS PENDING APPROVAL/i.test(stats3));
    await page.locator('#drafts .draft-card [data-rerecord-draft]').click();
    await page.waitForFunction(() => document.getElementById('current-han').textContent.trim() === '讀書', null, { timeout: 10000 });
    const statsRerecord = await page.locator('#stats').innerText();
    console.log('stats after draft re-record:', statsRerecord.replace(/\n/g, ' '));
    assert(/7\s+MISSING IN SCOPE/i.test(statsRerecord));
    assert(/0\s+DRAFTS PENDING APPROVAL/i.test(statsRerecord));
    assert(await page.locator('#btn-record').isEnabled());

    // Save 讀書 again, then discard the draft -> returns to queue.
    await page.locator('#btn-record').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording'), null, { timeout: 5000 });
    await page.waitForTimeout(800);
    await page.locator('#btn-stop').click();
    await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording ready'), null, { timeout: 8000 });
    await page.locator('#btn-save').click();
    await page.waitForFunction(() => document.getElementById('current-han').textContent.trim() === '畢唔到業', null, { timeout: 12000 });
    assert(/6\s+MISSING IN SCOPE/i.test(await page.locator('#stats').innerText()));
    await page.locator('#drafts .draft-card [data-discard]').click();
    await page.waitForFunction(() => /7\s+MISSING IN SCOPE/i.test(document.getElementById('stats').innerText), null, { timeout: 10000 });
    const stats4 = await page.locator('#stats').innerText();
    assert(/0\s+DRAFTS PENDING APPROVAL/i.test(stats4));
    console.log('stats after discard:', stats4.replace(/\n/g, ' '));
    console.log('desktop logs', errs);
    assert.equal(errs.filter(x => /PAGEERR|Error/.test(x)).length, 0);

    // Mobile layout + microphone smoke (Android user agent, touch).
    const mctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'teacher', password: 'test' }, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
      userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36' });
    const mp = await mctx.newPage();
    await mp.goto(BASE + '/pronunciation-review/record.html', { waitUntil: 'networkidle' });
    await mp.waitForFunction(() => document.getElementById('current-han').textContent.trim().length > 0, null, { timeout: 10000 });
    const overflow = await mp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    console.log('mobile overflow px:', overflow);
    assert(overflow <= 1, 'horizontal overflow ' + overflow);
    await mp.locator('#btn-record').tap();
    await mp.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording'), null, { timeout: 5000 });
    await mp.waitForTimeout(800);
    await mp.locator('#btn-stop').tap();
    await mp.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording ready'), null, { timeout: 8000 });
    assert(await mp.locator('#btn-save').isEnabled());
    console.log('mobile recording ready:', await mp.locator('#record-meta').innerText());

    // Path isolation: the experimental path must not overwrite shared preview
    // storage at /student/, while /student/ continues serving shared preview.
    await mp.goto(BASE.replace(PREVIEW_PATH, '') + '/student/', { waitUntil: 'networkidle' });
    assert((await mp.locator('h1').innerText()).includes('SHARED_PREVIEW_OK'));
    await mp.evaluate(() => localStorage.setItem('glon-l3-profiles-v1', 'shared-value'));
    await mp.goto(BASE + '/path-test/', { waitUntil: 'networkidle' });
    await mp.evaluate(() => localStorage.setItem('glon-l3-profiles-v1', 'experimental-value'));
    const scopedKeys = await mp.evaluate(() => Object.keys(localStorage));
    assert(scopedKeys.some((k) => k.startsWith('glon-scope:experimental_vocabulary-01:glon-l3-profiles-v1')), JSON.stringify(scopedKeys));
    await mp.waitForTimeout(500);
    const regs = await mp.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).map(r => r.scope));
    console.log('service worker scopes:', regs);
    assert(regs.some((sc) => sc.endsWith('/experimental/vocabulary-01/')), JSON.stringify(regs));
    assert(!regs.some((sc) => new URL(sc).pathname === '/'), JSON.stringify(regs));
    await mp.goto(BASE.replace(PREVIEW_PATH, '') + '/student/', { waitUntil: 'networkidle' });
    assert.equal(await mp.evaluate(() => localStorage.getItem('glon-l3-profiles-v1')), 'shared-value');
    await mp.goto(BASE + '/path-test/', { waitUntil: 'networkidle' });
    assert.equal(await mp.evaluate(() => localStorage.getItem('glon-l3-profiles-v1')), 'experimental-value');
    console.log('path isolation: shared /student/ preserved; experimental storage and SW scope isolated');
  } finally {
    await browser.close();
  }
}

(async () => {
  let fixture = null;
  try {
    if (!USE_EXTERNAL) {
      fixture = makeFixture();
      await waitReady(BASE + '/pronunciation-review/api/recording/state', 15000);
    }
    await runChecks();
    console.log('TEACHER_AUDIO_UI_OK');
  } catch (e) {
    if (fixture) {
      const log = path.join(fixture.root, 'api.log');
      if (fs.existsSync(log)) console.error('API LOG:\n' + fs.readFileSync(log, 'utf8').slice(-2000));
    }
    console.error('FAILED', e && e.stack || e);
    process.exitCode = 1;
  } finally {
    await stopFixture(fixture);
  }
})();
