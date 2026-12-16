// Focused browser/narration acceptance for GL-LANGUAGES-MANDARIN-01A.
// Defaults to the trusted public preview; set GLON_MANDARIN_FIXTURE=1 for the
// internal loopback fixture (not a browser-facing URL).
const { chromium, request } = require('playwright');
const assert = require('assert');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const BASE = process.env.GLON_MANDARIN_BASE || 'https://preview.canto.tungjung.nz/experimental/mandarin-01';
const FIXTURE = process.env.GLON_MANDARIN_FIXTURE === '1';
const EVIDENCE_DIR = process.env.GLON_MANDARIN_EVIDENCE || '/tmp';
const RESULT_FILE = process.env.GLON_MANDARIN_NARRATION_RESULT || '';
const LESSON = 'mandarin-01-day-01';
const COURSE_JSON = path.join(__dirname, '..', 'mandarin', 'course.json');
const COURSE = JSON.parse(fs.readFileSync(COURSE_JSON, 'utf8'));
const LESSONS = COURSE.lessons.map((l) => l.id);

function ctxOptions(viewport = { width: 1280, height: 900 }, blockSW = true) {
  return {
    httpCredentials: { username: 'canto', password: 'test' },
    viewport,
    ...(blockSW ? { serviceWorkers: 'block' } : {}),
    ...(FIXTURE ? { ignoreHTTPSErrors: true } : {}),
  };
}

async function pageFor(browser, opts = {}) {
  const ctx = await browser.newContext(ctxOptions(opts.viewport, opts.blockSW !== false));
  const page = await ctx.newPage();
  page.setDefaultTimeout(12000);
  const logs = [];
  const requests = [];
  const failed = [];
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') logs.push(m.type() + ': ' + m.text().slice(0, 300));
  });
  page.on('pageerror', (e) => logs.push('PAGEERROR: ' + e.message));
  page.on('request', (r) => requests.push(r.url()));
  page.on('requestfailed', (r) => failed.push(r.url() + ' ' + (r.failure() && r.failure().errorText)));
  return { ctx, page, logs, requests, failed };
}

async function openLesson(page, lessonId = LESSON) {
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  assert.equal(await page.locator('[data-lesson-id]').count(), LESSONS.length, 'four Mandarin lessons on home');
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(1500);
  const frame = page.frames().find((f) => f.url().includes('preview.html') && f.url().includes(lessonId));
  assert(frame, 'lesson iframe present: ' + lessonId);
  await frame.locator('#goals-start').waitFor({ timeout: 12000 });
  return frame;
}

async function cardState(frame) {
  return await frame.evaluate(() => {
    const root = document.querySelector('#glon-root');
    const bar = root && root.querySelector('.narration-bar');
    const a = window.narrationAudio;
    return {
      progress: root && root.querySelector('.progress') ? root.querySelector('.progress').textContent.trim() : '',
      answerHidden: !root || !root.querySelector('.recall-card .answer'),
      reveal: !!(root && root.querySelector('#glon-root [data-glon-event="reveal"], [data-glon-event="reveal"]')),
      barText: bar ? bar.innerText : '',
      barTargetReplay: !!(bar && bar.querySelector('[data-narration-target]')),
      narrationSrc: a ? a.src : '',
      narrationRate: a ? a.playbackRate : null,
      narrationPaused: a ? a.paused : null,
      narrationEnded: a ? a.ended : null,
      currentAudioRid: window.currentAudio ? window.currentAudio.dataset.rid : null,
      currentAudioPaused: window.currentAudio ? window.currentAudio.paused : null,
    };
  });
}

async function clickNext(page, frame) {
  await frame.evaluate(() => {
    const n = document.querySelector('#glon-root [data-glon-event="next"]');
    if (!n) throw new Error('no next button');
    n.click();
  });
  await page.waitForTimeout(250);
}

async function apiValidation(apiCtx, result) {
  const manResp = await apiCtx.get(BASE + '/audio/manifest.json');
  assert.equal(manResp.status(), 200, 'audio manifest HTTP 200');
  const manifest = await manResp.json();
  const metaResp = await apiCtx.get(BASE + '/deploy-meta.json');
  assert.equal(metaResp.status(), 200, 'deploy meta HTTP 200');
  const meta = await metaResp.json();
  assert(Array.isArray(meta.lessons) && meta.lessons.length === LESSONS.length, 'deploy meta lists four lessons');
  const metaById = Object.fromEntries(meta.lessons.map((l) => [l.id, l]));

  const entries = Object.fromEntries((manifest.entries || []).map((e) => [e.resourceId, e]));
  const targets = [];
  for (const entry of COURSE.lessons) {
    const sel = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'mandarin', entry.selection), 'utf8'));
    assert.equal(sel.lessonId, entry.id);
    for (const t of sel.targetExpressions) {
      const stripped = t.replace(/[。！？!?]+$/u, '');
      if (stripped.length >= 2) targets.push(stripped);
    }
  }
  const forbiddenChars = new Set('唔該咩係佢邊識講聽謝見廣東話紐蘭晨嘅啲咗喺嚟冇乜'.split(''));
  let zhSegments = 0, yueSegments = 0, totalCards = 0;
  const zhIds = new Set(), yueIds = new Set();
  const perLesson = {};
  for (const entry of COURSE.lessons) {
    const sideResp = await apiCtx.get(BASE + '/narration/' + entry.id + '.json');
    assert.equal(sideResp.status(), 200, 'sidecar HTTP 200: ' + entry.id);
    const side = await sideResp.json();
    assert.equal(side.lessonId, entry.id);
    assert.equal(side.bundleHash, metaById[entry.id].bundleHash, 'sidecar bundleHash matches deploy/meta: ' + entry.id);
    assert.equal(side.cards.length, 40, '40 narrated cards: ' + entry.id);
    assert.deepEqual(side.cards.map((c) => c.slide), Array.from({ length: 40 }, (_, i) => i + 1), 'slides 1..40: ' + entry.id);
    let lz = 0, ly = 0;
    const lzh = new Set(), lyue = new Set();
    for (const card of side.cards) {
      totalCards++;
      assert(card.segments && card.segments.length > 0 && card.segments.length <= 8, 'segments per card 1..8 on ' + entry.id + ' slide ' + card.slide);
      for (const seg of card.segments) {
        assert(['zh', 'yue'].includes(seg.lang), 'only zh/yue narration segments, got ' + seg.lang);
        assert(seg.text && seg.audio, 'segment text/audio present');
        const me = entries[seg.audio];
        assert(me, 'manifest entry for ' + seg.audio);
        assert.equal(me.text, seg.text, 'manifest text matches sidecar for ' + seg.audio);
        assert.equal(me.textHash, crypto.createHash('sha256').update(seg.text, 'utf8').digest('hex'), 'textHash matches ' + seg.audio);
        assert.equal(me.source, 'tts');
        assert.equal(me.provider, 'azure');
        if (seg.lang === 'zh') {
          zhSegments++; lz++; zhIds.add(seg.audio); lzh.add(seg.audio);
          assert(/^nar-zh-[0-9a-f]{10}$/.test(seg.audio), 'Mandarin resource id prefix: ' + seg.audio);
          assert(!/[A-Za-z0-9]/.test(seg.text), 'Mandarin narration has no Latin/digit: ' + seg.text);
          const bad = [...seg.text].filter((ch) => forbiddenChars.has(ch));
          assert.equal(bad.length, 0, 'Mandarin narration has no Cantonese target chars: ' + bad.join('') + ' / ' + seg.text);
          for (const t of targets) assert(!seg.text.includes(t), 'Mandarin narration must not contain Cantonese target ' + t + ': ' + seg.text);
          assert.equal(me.voice, 'zh-CN-XiaoxiaoNeural', 'Mandarin voice');
          assert.equal(me.lang, 'zh', 'Mandarin lang');
          assert.equal(me.rate, '-5%');
          assert.equal(me.kind, 'narration');
          assert(me.bytes > 0, 'Mandarin clip bytes');
          assert(/\.mp3$/.test(me.url), 'Mandarin narration is MP3: ' + me.url);
        } else {
          yueSegments++; ly++; yueIds.add(seg.audio); lyue.add(seg.audio);
          assert.notEqual(seg.audio.startsWith('nar-zh-'), true, 'Cantonese segment is not Mandarin narration');
          assert(String(me.voice || '').startsWith('zh-HK-'), 'Cantonese target voice: ' + me.voice);
        }
      }
    }
    perLesson[entry.id] = { cards: side.cards.length, zhSegments: lz, yueSegments: ly, zhClips: lzh.size, yueClips: lyue.size, bundleHash: side.bundleHash };
  }
  assert.equal(totalCards, 160, '160 narrated cards across four lessons');
  assert.equal(zhSegments, 228, '228 Mandarin segments');
  assert.equal(yueSegments, 83, '83 Cantonese target segments');
  assert.equal(zhIds.size, 173, '173 unique Mandarin narration clips');
  assert.equal(yueIds.size, 53, '53 unique existing Cantonese target clips');
  assert.equal(manifest.entries.length, 253, 'manifest has 80 shared audio + 173 Mandarin narration');
  for (const e of manifest.entries) {
    assert(!String(e.voice || '').startsWith('en-'), 'no English voice in Mandarin manifest: ' + e.resourceId + ' ' + e.voice);
    assert(String(e.voice || '').startsWith('zh-HK-') || e.voice === 'zh-CN-XiaoxiaoNeural', 'unexpected voice: ' + e.voice);
  }
  assert.equal(manifest.narration.lessonCount, 4);
  assert.equal(manifest.narration.cardsWithNarration, 160);
  assert.equal(manifest.narration.totalSegments, 311);
  assert.equal(manifest.narration.mandarinSegments, 228);
  assert.equal(manifest.narration.mandarinUniqueClips, 173);
  assert.equal(manifest.narration.cantoneseSegments, 83);
  assert.equal(manifest.narration.cantoneseUniqueClips, 53);
  assert.equal(manifest.narration.mandarinBytes, [...zhIds].reduce((n, id) => n + entries[id].bytes, 0));

  // Check every referenced narration/target audio URL is served with 200.
  const urls = [...new Set([...zhIds, ...yueIds].map((id) => BASE + '/' + entries[id].url))];
  for (let i = 0; i < urls.length; i += 10) {
    const batch = urls.slice(i, i + 10);
    const resps = await Promise.all(batch.map((u) => apiCtx.get(u)));
    resps.forEach((r, j) => {
      assert.equal(r.status(), 200, 'audio URL HTTP 200: ' + batch[j]);
      const ct = r.headers()['content-type'] || '';
      if (/nar-zh-/.test(batch[j])) assert(/audio\/mpeg/.test(ct), 'Mandarin narration content-type audio/mpeg: ' + ct);
      else assert(/audio\//.test(ct), 'Cantonese target audio content-type: ' + ct);
    });
  }
  result.api = {
    lessons: LESSONS,
    perLesson,
    sidecarCards: totalCards,
    zhSegments, yueSegments, zhClips: zhIds.size, yueClips: yueIds.size,
    manifestEntries: manifest.entries.length,
    voices: manifest.narration,
    audioUrlsVerified: urls.length,
  };
}

async function desktopNarration(browser, result) {
  const { ctx, page, logs, requests, failed } = await pageFor(browser);
  const frame = await openLesson(page);
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(300);
  await frame.waitForFunction(() => window.narrationAudio && !window.narrationAudio.paused, null, { timeout: 6000 });
  let st = await cardState(frame);
  assert(st.narrationSrc.includes('nar-zh-7bcf262572.mp3'), 'card 1 starts Mandarin narration: ' + st.narrationSrc);
  assert(st.barText.includes('教学旁白') && !st.barTargetReplay, 'card 1 narration bar');

  // Speed control applies to live narration and newly played segments.
  await frame.locator('#settings-btn').click();
  await frame.locator('#speed').selectOption('0.75');
  await page.waitForTimeout(150);
  st = await cardState(frame);
  assert.equal(st.narrationRate, 0.75, 'speed 0.75 applies to live narration');
  await frame.locator('#settings-done').click();
  await page.waitForTimeout(100);
  await frame.locator('#glon-root [data-narration-play]').click();
  await page.waitForTimeout(250);
  st = await cardState(frame);
  assert.equal(st.narrationRate, 0.75, 'replayed narration honors speed 0.75');
  assert(st.narrationSrc.includes('nar-zh-7bcf262572.mp3'), 'replay restarts card 1 Mandarin narration');
  await frame.locator('#settings-btn').click();
  await frame.locator('#speed').selectOption('1');
  await frame.locator('#settings-done').click();

  // Card 2: independent Cantonese replay without repeating Mandarin narration.
  await clickNext(page, frame);
  await frame.waitForFunction(() => document.querySelector('#glon-root .progress')?.textContent.includes('2 / 40'), null, { timeout: 5000 });
  await page.waitForTimeout(250);
  st = await cardState(frame);
  assert(st.barText.includes('教学旁白') && st.barText.includes('重听粤语'), 'card 2 narration bar has independent Cantonese replay');
  const beforeTargetRequests = requests.length;
  await frame.locator('#glon-root [data-narration-target]').click();
  await page.waitForTimeout(300);
  const afterTargetRequests = requests.slice(beforeTargetRequests);
  assert(!afterTargetRequests.some((u) => /nar-zh-/.test(u)), 'target-only replay does not request Mandarin narration: ' + afterTargetRequests.join(' | '));
  st = await cardState(frame);
  assert(st.narrationSrc.includes('fsi-01-01-1.wav'), 'narration element plays Cantonese target only: ' + st.narrationSrc);
  assert(st.narrationPaused === false || st.narrationEnded === false, 'Cantonese target-only replay is playing');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-narration-card2.png') });

  // Card 3 listen: narration has instruction + Cantonese stimulus; answer remains hidden.
  await clickNext(page, frame);
  await frame.waitForFunction(() => document.querySelector('#glon-root .progress')?.textContent.includes('3 / 40'), null, { timeout: 5000 });
  await page.waitForTimeout(250);
  st = await cardState(frame);
  assert(st.barText.includes('重听粤语'), 'listen card narration exposes Cantonese-only replay');
  assert(st.answerHidden, 'listen answer hidden before reveal');
  await frame.locator('#glon-root [data-glon-event="reveal"]').click();
  await page.waitForTimeout(150);
  await clickNext(page, frame);

  // Card 4 recall: pre-reveal narration is Mandarin prompt only, no answer audio,
  // then a genuine student-response pause until reveal.
  await frame.waitForFunction(() => document.querySelector('#glon-root .progress')?.textContent.includes('4 / 40'), null, { timeout: 5000 });
  await page.waitForTimeout(250);
  st = await cardState(frame);
  assert(st.answerHidden, 'recall answer hidden');
  assert(!st.barTargetReplay, 'recall pre-reveal narration has no Cantonese answer segment');
  assert(st.barText.includes('教学旁白'), 'recall has Mandarin narration');
  await frame.waitForFunction(() => window.narrationAudio && window.narrationAudio.currentTime > 0 && (window.narrationAudio.paused || window.narrationAudio.ended), null, { timeout: 12000 });
  await page.waitForTimeout(700);
  st = await cardState(frame);
  assert(st.answerHidden && !st.currentAudioRid, 'pause preserved: answer stays hidden and no answer audio plays before reveal');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-recall-pause.png') });
  await frame.locator('#glon-root [data-glon-event="reveal"]').click();
  await frame.waitForFunction(() => window.currentAudio && window.currentAudio.dataset.rid === '你好' && !window.currentAudio.paused, null, { timeout: 5000 });
  st = await cardState(frame);
  assert(!st.answerHidden, 'answer shown after reveal');
  assert(st.currentAudioRid === '你好', 'reveal plays separate Cantonese answer audio');
  assert(st.narrationPaused !== false || st.narrationEnded !== false, 'narration stopped/not replacing answer');
  await page.waitForTimeout(200);
  await clickNext(page, frame);

  // Card 5: disable Mandarin instruction narration; only Cantonese target plays.
  await frame.waitForFunction(() => document.querySelector('#glon-root .progress')?.textContent.includes('5 / 40'), null, { timeout: 5000 });
  await page.waitForTimeout(200);
  await frame.locator('#settings-btn').click();
  const settingsText = await frame.locator('#settings').innerText();
  assert(settingsText.includes('普通话讲解') && settingsText.includes('粤语示范'), 'narration settings clearly separated');
  await frame.locator('#narrate-instruction-toggle').uncheck();
  await frame.locator('#settings-done').click();
  const reqStart = requests.length;
  await clickNext(page, frame); // card 5: introduce 早晨 (zh + yue)
  await page.waitForTimeout(600);
  const added = requests.slice(reqStart);
  const zhAfter = added.filter((u) => /nar-zh-/.test(u));
  assert.equal(zhAfter.length, 0, 'disabled Mandarin narration makes no Mandarin narration request: ' + zhAfter.join(' | '));
  assert(added.some((u) => /word-cm-80\.wav/.test(u)), 'Cantonese target still plays when Mandarin narration disabled: ' + added.join(' | '));
  st = await cardState(frame);
  assert(st.narrationSrc.includes('word-cm-80.wav'), 'only Cantonese target audio plays: ' + st.narrationSrc);

  // Re-enable for later evaluation/default state.
  await frame.locator('#settings-btn').click();
  await frame.locator('#narrate-instruction-toggle').check();
  await frame.locator('#settings-done').click();
  assert(!requests.some((u) => /nar-en-/.test(u)), 'no English narration requested');
  assert(!failed.length, 'no failed requests in narration journey: ' + failed.join(' | '));
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'no console/page errors: ' + logs.join(' | '));
  result.desktop = {
    card1Narration: 'nar-zh-7bcf262572',
    speed075Narration: true,
    independentCantoneseReplay: true,
    recallPauseBeforeReveal: true,
    separateRevealAnswerAudio: true,
    instructionToggleSeparation: true,
    noEnglishNarration: true,
    consoleErrors: 0,
  };
  await ctx.close();
}

async function desktopNewLessons(browser, result) {
  result.desktopNewLessons = {};
  for (const lid of ['mandarin-02-day-01', 'mandarin-03-day-01', 'mandarin-04-day-01']) {
    const { ctx, page, logs, requests, failed } = await pageFor(browser);
    const frame = await openLesson(page, lid);
    const goals = await frame.locator('#goals-screen').innerText();
    assert(goals.includes('会话目标') && goals.includes('开始'), 'Simplified goals on ' + lid);
    await frame.locator('#goals-start').click();
    await page.waitForTimeout(350);
    await frame.waitForFunction(() => window.narrationAudio && !window.narrationAudio.paused && window.narrationAudio.src.includes('nar-zh-'), null, { timeout: 8000 });
    let st = await cardState(frame);
    assert(st.progress === '卡片 1 / 40', 'lesson starts at 1/40: ' + lid);
    assert(st.barText.includes('教学旁白') && st.barText.includes('重听全部'), 'card 1 narration bar: ' + lid);
    assert(/nar-zh-[0-9a-f]{10}\.mp3/.test(st.narrationSrc), 'card 1 Mandarin narration: ' + lid + ' ' + st.narrationSrc);
    await clickNext(page, frame); // card 2 introduces the first vocabulary item
    await page.waitForTimeout(350);
    st = await cardState(frame);
    assert(st.progress === '卡片 2 / 40', 'card 2 reached: ' + lid);
    assert(st.barText.includes('重听粤语'), 'card 2 independent Cantonese replay: ' + lid);
    const before = requests.length;
    await frame.locator('#glon-root [data-narration-target]').click();
    await page.waitForTimeout(450);
    const added = requests.slice(before);
    assert(!added.some((u) => /nar-zh-/.test(u)), 'target-only replay does not request Mandarin narration: ' + lid + ' ' + added.join(' | '));
    st = await cardState(frame);
    assert(st.narrationSrc.includes('/audio/') && !st.narrationSrc.includes('nar-zh-'), 'target-only audio plays on ' + lid + ': ' + st.narrationSrc);
    assert(st.narrationPaused === false || st.narrationEnded === false, 'target-only audio is playing: ' + lid);
    await page.screenshot({ path: path.join(EVIDENCE_DIR, `desktop-${lid}-card2.png`) });
    assert(!failed.length, 'no failed requests on ' + lid + ': ' + failed.join(' | '));
    assert(!logs.some((l) => !/Service Worker registration blocked/.test(l)), 'no console errors on ' + lid + ': ' + logs.join(' | '));
    result.desktopNewLessons[lid] = { card1Narration: true, targetOnlyReplay: true, targetAudio: st.narrationSrc.split('/').pop().split('?')[0], consoleErrors: 0 };
    await ctx.close();
  }
}

async function offlinePlayback(browser, result) {
  const { ctx, page, logs, failed } = await pageFor(browser, { blockSW: false });
  const frame = await openLesson(page);
  await page.evaluate(async () => {
    if (!('serviceWorker' in navigator)) throw new Error('no service worker');
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
      await new Promise((resolve) => {
        navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true });
        setTimeout(resolve, 4000);
      });
    }
  });
  // Reload so the page/iframe are controlled by the path-scoped service worker.
  await page.reload({ waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  await page.locator(`[data-lesson-id="${LESSON}"]`).first().click();
  await page.waitForTimeout(1500);
  const frame2 = page.frames().find((f) => f.url().includes('preview.html') && f.url().includes(LESSON));
  assert(frame2, 'controlled iframe present');
  await frame2.locator('#goals-start').waitFor({ timeout: 12000 });
  await frame2.locator('#goals-start').click();
  await page.waitForTimeout(1500);
  await clickNext(page, frame2); // card 2 has zh + yue + zh
  await page.waitForTimeout(800);
  // Wait for card narration + target audio to be cached by the service worker.
  let cacheInfo = null;
  for (let attempt = 0; attempt < 60; attempt++) {
    cacheInfo = await page.evaluate(async () => {
      const keys = await caches.keys();
      const name = keys.find((k) => k.includes('experimental_mandarin-01'));
      const c = name ? await caches.open(name) : null;
      const urls = c ? (await c.keys()).map((r) => r.url) : [];
      return {
        name,
        count: urls.length,
        narration: urls.filter((u) => u.includes('nar-zh-')).length,
        target: urls.some((u) => u.includes('fsi-01-01-1.wav')),
        controller: !!navigator.serviceWorker.controller,
      };
    });
    if (cacheInfo.name && cacheInfo.narration > 0 && cacheInfo.target) break;
    await page.waitForTimeout(250);
  }
  assert(cacheInfo.name && cacheInfo.narration > 0 && cacheInfo.target, 'narration and target audio cached: ' + JSON.stringify(cacheInfo));
  failed.length = 0;
  await ctx.setOffline(true);
  await page.waitForTimeout(200);
  await frame2.locator('#glon-root [data-narration-play]').click();
  await page.waitForTimeout(400);
  let st = await cardState(frame2);
  assert(st.narrationSrc.includes('nar-zh-'), 'offline narration replay starts cached Mandarin clip: ' + st.narrationSrc);
  assert(st.narrationPaused === false || st.narrationEnded === false, 'offline narration is playable');
  await frame2.locator('#glon-root [data-narration-target]').click();
  await page.waitForTimeout(300);
  st = await cardState(frame2);
  assert(st.narrationSrc.includes('fsi-01-01-1.wav'), 'offline Cantonese-only replay works: ' + st.narrationSrc);
  assert(!failed.length, 'no failed requests offline: ' + failed.join(' | '));
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'offline console errors: ' + logs.join(' | '));
  result.offline = { cache: cacheInfo, malformed: false, narrationReplay: true, cantoneseReplay: true };
  await ctx.close();
}

async function offlinePlaybackNewLesson(browser, result) {
  const lid = 'mandarin-02-day-01';
  const { ctx, page, logs, failed } = await pageFor(browser, { blockSW: false });
  const frame = await openLesson(page, lid);
  await page.evaluate(async () => {
    if (!('serviceWorker' in navigator)) throw new Error('no service worker');
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
      await new Promise((resolve) => {
        navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true });
        setTimeout(resolve, 4000);
      });
    }
  });
  await page.reload({ waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  await page.locator(`[data-lesson-id="${lid}"]`).first().click();
  await page.waitForTimeout(1500);
  const frame2 = page.frames().find((f) => f.url().includes('preview.html') && f.url().includes(lid));
  assert(frame2, 'controlled second-lesson iframe present');
  await frame2.locator('#goals-start').waitFor({ timeout: 12000 });
  await frame2.locator('#goals-start').click();
  await page.waitForTimeout(1200);
  await clickNext(page, frame2); // card 2 introduces 姓 with reused word-sing3.wav
  await page.waitForTimeout(800);
  let cacheInfo = null;
  for (let attempt = 0; attempt < 60; attempt++) {
    cacheInfo = await page.evaluate(async () => {
      const keys = await caches.keys();
      const name = keys.find((k) => k.includes('experimental_mandarin-01'));
      const c = name ? await caches.open(name) : null;
      const urls = c ? (await c.keys()).map((r) => r.url) : [];
      return {
        name,
        count: urls.length,
        narration: urls.filter((u) => u.includes('nar-zh-')).length,
        target: urls.some((u) => u.includes('word-sing3.wav')),
        controller: !!navigator.serviceWorker.controller,
      };
    });
    if (cacheInfo.name && cacheInfo.narration > 0 && cacheInfo.target) break;
    await page.waitForTimeout(250);
  }
  assert(cacheInfo.name && cacheInfo.narration > 0 && cacheInfo.target, 'L2 narration and target audio cached: ' + JSON.stringify(cacheInfo));
  failed.length = 0;
  await ctx.setOffline(true);
  await page.waitForTimeout(200);
  await frame2.locator('#glon-root [data-narration-play]').click();
  await page.waitForTimeout(400);
  let st = await cardState(frame2);
  assert(st.narrationSrc.includes('nar-zh-'), 'offline L2 narration replay starts cached Mandarin clip: ' + st.narrationSrc);
  assert(st.narrationPaused === false || st.narrationEnded === false, 'offline L2 narration is playable');
  await frame2.locator('#glon-root [data-narration-target]').click();
  await page.waitForTimeout(300);
  st = await cardState(frame2);
  assert(st.narrationSrc.includes('word-sing3.wav'), 'offline L2 Cantonese-only replay works: ' + st.narrationSrc);
  assert(!failed.length, 'no failed requests offline on L2: ' + failed.join(' | '));
  assert(!logs.some((l) => !/Service Worker registration blocked/.test(l)), 'offline L2 console errors: ' + logs.join(' | '));
  result.offlineNewLesson = { lessonId: lid, cache: cacheInfo, narrationReplay: true, cantoneseReplay: 'word-sing3.wav' };
  await ctx.close();
}

async function mobileNarration(browser, result) {
  const { ctx, page, logs } = await pageFor(browser, { viewport: { width: 390, height: 844 }, blockSW: true });
  const frame = await openLesson(page);
  await page.waitForTimeout(200);
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(400);
  await clickNext(page, frame); // card 2
  await page.waitForTimeout(500);
  await frame.waitForFunction(() => window.narrationAudio && window.narrationAudio.src.includes('/audio/'), null, { timeout: 6000 });
  let st = await cardState(frame);
  assert(st.barText.includes('教学旁白') && st.barText.includes('重听粤语'), 'mobile narration bar: ' + st.barText);
  assert(st.narrationSrc.includes('nar-zh-') || st.narrationSrc.includes('.wav'), 'mobile narration plays');
  const noOverflow = await frame.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  assert(noOverflow, 'mobile narration bar no horizontal overflow');
  await frame.locator('#glon-root [data-narration-target]').click();
  await page.waitForTimeout(300);
  st = await cardState(frame);
  assert(st.narrationSrc.includes('fsi-01-01-1.wav'), 'mobile target-only replay');
  await frame.locator('#settings-btn').click();
  const settings = await frame.locator('#settings').innerText();
  assert(settings.includes('普通话讲解') && settings.includes('粤语示范'), 'mobile separated narration labels');
  await frame.locator('#speed').selectOption('0.75');
  await page.waitForTimeout(150);
  st = await cardState(frame);
  assert.equal(st.narrationRate, 0.75, 'mobile speed control applies to narration');
  await frame.locator('#settings-done').click();
  assert(!logs.some((l) => !/Service Worker registration blocked/.test(l)), 'mobile narration console errors: ' + logs.join(' | '));
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'mobile-narration.png') });
  result.mobile = { noOverflow, narrationPlays: true, targetOnlyReplay: true, speed075: true, settingsSeparated: true };
  await ctx.close();
}

(async () => {
  const browserArgs = ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'];
  if (FIXTURE) browserArgs.push('--ignore-certificate-errors');
  const browser = await chromium.launch({ headless: true, args: browserArgs });
  const result = { ok: false, base: BASE, fixture: FIXTURE, startedAt: new Date().toISOString() };
  try {
    fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
    const apiCtx = await request.newContext({
      baseURL: BASE,
      httpCredentials: { username: 'canto', password: 'test' },
      ...(FIXTURE ? { ignoreHTTPSErrors: true } : {}),
    });
    await apiValidation(apiCtx, result);
    await apiCtx.dispose();
    await desktopNarration(browser, result);
    await desktopNewLessons(browser, result);
    await mobileNarration(browser, result);
    await offlinePlayback(browser, result);
    await offlinePlaybackNewLesson(browser, result);
    result.ok = true;
    result.finishedAt = new Date().toISOString();
    console.log('MANDARIN_NARRATION_ACCEPT_OK');
    console.log(JSON.stringify(result, null, 2));
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
  } catch (e) {
    result.error = e && e.stack || String(e);
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
    console.error('MANDARIN_NARRATION_ACCEPT_FAILED', result.error);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
