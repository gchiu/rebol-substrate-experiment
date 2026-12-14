const { chromium } = require('playwright');
const assert = require('assert');
const BASE = process.env.GLON_VOCAB_BASE || 'https://preview.canto.tungjung.nz/experimental/vocabulary-01';
const EVIDENCE_DIR = process.env.GLON_VOCAB_EVIDENCE || '/tmp';

async function newPage(browser) {
  const ctx = await browser.newContext({ ignoreHTTPSErrors: true, httpCredentials: { username: 'canto', password: 'test' }, viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') logs.push(m.type() + ': ' + m.text().slice(0, 300)); });
  page.on('pageerror', e => logs.push('PAGEERR: ' + e.message));
  return { ctx, page, logs };
}
async function openLesson(page, lessonId, track) {
  await page.goto(BASE + '/student/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(700);
  const sel = page.locator('#track-select');
  assert.equal(await sel.count(), 1, 'track selector present');
  if (track) { await sel.selectOption(track); await page.waitForTimeout(150); }
  const ch = page.locator('[data-toggle-chapter="unit-fsi-original-25"]');
  if (await ch.count()) {
    const les = page.locator(`[data-lesson-id="${lessonId}"]`);
    if (!(await les.first().isVisible().catch(() => false))) await ch.first().click();
  }
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(1600);
  const goals = page.frameLocator('#lesson-frame');
  const start = goals.getByRole('button', { name: /^Start/ });
  await start.first().waitFor({ timeout: 10000 });
  await start.first().click();
  await page.waitForTimeout(1000);
  const frame = page.frames().find(f => f.url().includes('preview.html'));
  assert(frame, 'lesson iframe open');
  await frame.locator('#glon-root .card').first().waitFor({ timeout: 10000 });
  return frame;
}
async function info(frame) {
  return await frame.evaluate(() => {
    const root = document.querySelector('#glon-root');
    const prog = root.querySelector('.progress')?.textContent || '';
    const teacher = root.querySelector('.teacher')?.textContent || '';
    const target = root.querySelector('.target')?.textContent || '';
    const english = root.querySelector('.english')?.textContent || '';
    const jyut = root.querySelector('.jyutping')?.textContent || '';
    const prompt = root.querySelector('.prompt-en')?.textContent || '';
    const audio = [...root.querySelectorAll('[data-glon-value]')].map(e => e.getAttribute('data-glon-value'));
    const complete = !!root.querySelector('.card.complete');
    const next = !!root.querySelector('[data-glon-event="next"]');
    const reveal = !!root.querySelector('[data-glon-event="reveal"]');
    return { prog, teacher, target, english, jyut, prompt, audio, complete, next, reveal, text: root.innerText.slice(0, 600) };
  });
}
async function advance(frame) {
  const st = await info(frame);
  if (st.complete) return st;
  if (st.next) {
    await frame.locator('[data-glon-event="next"]').first().click();
  } else if (st.reveal) {
    await frame.locator('[data-glon-event="reveal"]').first().click();
    await frame.waitForTimeout(250);
    const n = frame.locator('[data-glon-event="next"]').first();
    if (await n.count()) await n.click();
  } else {
    const btn = frame.locator('button').filter({ hasText: /Continue|I remembered|I said it|Next/ }).first();
    if (await btn.count()) await btn.click(); else throw new Error('no advance button on ' + st.prog + ' ' + st.text);
  }
  await frame.waitForTimeout(220);
  return info(frame);
}
function profileStore(page) {
  return page.evaluate(() => ({
    profiles: JSON.parse(localStorage.getItem('glon-l3-profiles-v1') || '[]'),
    active: localStorage.getItem('glon-l3-active-v1'),
    track: localStorage.getItem('glon-vocab-track'),
  }));
}

(async () => {
  const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const { ctx, page, logs } = await newPage(browser);
  const requests = [];
  page.on('request', r => { if (/word-.*\.wav/.test(r.url())) requests.push(r.url()); });

  // Seed an unrelated earlier lesson progress to check preservation.
  await page.goto(BASE + '/student/', { waitUntil: 'networkidle' });
  await page.evaluate(() => {
    const now = Math.floor(Date.now() / 86400000);
    const p = { id: 'learner-seed', name: 'Seed', created: now, prefs: { dailyNew: 10, showJyutping: true, showEnglish: true, speed: 1.0 },
      courses: [{ courseId: 'cantonese-foundations', enrolled: true, lessonProgress: { 'fsi-original-01-day-01': { started: true, completed: true, lastSlide: 8, best: '2026-12-01T00:00:00Z', reviewEnrolled: true, notes: 'preserve-me' } } }],
      items: { 'cantonese-foundations:expr:existing': { reading: { interval: 1, ease100: 250, reps: 1, due: now + 3, lapses: 0, history: [] } } }, history: [] };
    localStorage.setItem('glon-l3-profiles-v1', JSON.stringify([p]));
    localStorage.setItem('glon-l3-active-v1', p.id);
  });
  await page.reload({ waitUntil: 'networkidle' });
  await page.waitForTimeout(500);
  let st0 = await profileStore(page);
  console.log('seed course id', st0.profiles[0].courses[0].courseId);

  // Normal track
  let frame = await openLesson(page, 'fsi-original-25-day-01', 'normal');
  let st = await info(frame);
  assert.equal(st.prog, 'Card 1 / 61', 'normal total cards');
  console.log('normal card1:', st.teacher, '|', st.text.replace(/\n/g, ' / ').slice(0, 100));
  // card 2 explain, card 3 introduce
  st = await advance(frame); assert.equal(st.prog, 'Card 2 / 61');
  st = await advance(frame); assert.equal(st.prog, 'Card 3 / 61');
  assert.equal(st.target, '雖然', 'first intro word');
  assert(st.audio.includes('word-seoi1-jin4'), 'first word audio');
  assert(st.jyut.includes('seoi1 jin4'), 'first word jyutping shown: ' + st.jyut);
  console.log('card3:', st.teacher, st.target, st.jyut, st.english, st.audio);
  // card 4 recall 雖然
  st = await advance(frame); assert.equal(st.prog, 'Card 4 / 61'); assert.equal(st.teacher, 'Recall from the English cue.');
  assert(st.prompt.includes('although'));
  await frame.locator('[data-glon-event="reveal"]').click(); await frame.waitForTimeout(250);
  st = await info(frame);
  assert.equal(st.target, '雖然'); assert(st.jyut.includes('seoi1 jin4')); assert(st.audio.includes('word-seoi1-jin4'));
  console.log('card4 reveal:', st.target, st.jyut, st.english, st.audio);
  st = await advance(frame); assert.equal(st.prog, 'Card 5 / 61');

  // Walk to the introduce of 瞓唔著 (word index 4 of 15 -> card 3 + 3*2? card 3 intro 1, 5 intro 2, 7 intro 3, 9 intro 4)
  let foundSleep = null;
  for (let i = 0; i < 60; i++) {
    const cur = await info(frame);
    if (cur.prog === 'Card 9 / 61') { foundSleep = cur; break; }
    st = await advance(frame);
  }
  assert(foundSleep, 'reached card 9');
  assert.equal(foundSleep.target, '瞓唔著', 'relinked word target');
  assert(foundSleep.audio.includes('word-fan3-m4-zoek6'), 'relinked audio resource');
  assert(foundSleep.jyut.includes('fan3 m4 zoek6'), 'relinked jyutping');
  console.log('card9:', foundSleep.target, foundSleep.jyut, foundSleep.english, foundSleep.audio);
  // Click Listen and capture audio request
  const beforeReq = requests.length;
  await frame.locator('[data-glon-event="audio-play"]').first().click();
  await page.waitForTimeout(900);
  const newReqs = requests.slice(beforeReq);
  console.log('audio requests after click:', newReqs.map(u => u.replace(BASE, '')));
  assert(newReqs.some(u => u.includes('word-fan3-m4-zoek6')), 'relinked word audio requested');

  // Advance to the first vocabulary build card
  while (true) {
    const cur = await info(frame);
    if (cur.teacher === 'Build the sentence.') break;
    st = await advance(frame);
  }
  st = await info(frame);
  console.log('build vocab card:', st.prog, st.teacher, '| prompt=', st.prompt, '| text=', st.text.replace(/\n/g, ' / ').slice(0, 160));
  // reveal build
  await frame.locator('[data-glon-event="reveal"]').click(); await frame.waitForTimeout(350);
  const lex = frame.locator('.answer .lex[data-lex-id="w:雖然"]').first();
  assert(await lex.count(), 'word-level lex binding on build answer');
  await lex.click(); await page.waitForTimeout(350);
  const pop = frame.locator('.word-pop');
  await pop.waitFor({ timeout: 3000 });
  let ptxt = await pop.innerText();
  assert(ptxt.includes('雖然') && ptxt.includes('seoi1 jin4') && ptxt.includes('although'), 'word popover content');
  assert(await pop.locator('[data-word-practice="w:雖然"]').count(), 'Practice button in word popover');
  console.log('word popover:', ptxt.replace(/\n/g, ' | ').slice(0, 160));
  await pop.locator('[data-word-practice="w:雖然"]').click(); await page.waitForTimeout(250);
  ptxt = await pop.innerText();
  assert(ptxt.includes('Say this in Cantonese') && ptxt.includes('although'), 'on-demand practice prompt');
  assert(!ptxt.includes('雖然'), 'answer hidden before reveal');
  await pop.locator('[data-word-reveal]').click(); await page.waitForTimeout(200);
  ptxt = await pop.innerText();
  assert(ptxt.includes('雖然') && ptxt.includes('seoi1 jin4') && ptxt.includes('although'), 'practice answer revealed');
  console.log('on-demand practice after reveal:', ptxt.replace(/\n/g, ' | ').slice(0, 220));
  await page.screenshot({ path: EVIDENCE_DIR + '/vocab-normal-practice.png' });
  await frame.locator('body').click({ position: { x: 5, y: 5 } }).catch(()=>{});
  await page.keyboard.press('Escape');

  // Complete normal track
  let guard = 0, completed = false;
  while (guard++ < 120) {
    const cur = await info(frame);
    if (cur.complete) { completed = true; break; }
    await advance(frame);
  }
  assert(completed, 'normal lesson completed');
  await page.waitForTimeout(1200);
  const store1 = await profileStore(page);
  const prof1 = store1.profiles.find(p => p.id === 'learner-seed');
  console.log('progress keys after normal:', Object.keys(prof1.courses[0].lessonProgress));
  assert.equal(prof1.courses[0].lessonProgress['fsi-original-01-day-01'].notes, 'preserve-me', 'unrelated progress preserved');
  const lp = prof1.courses[0].lessonProgress['fsi-original-25-day-01'];
  assert(lp && lp.completed, 'lesson marked completed under shared id');
  assert(!prof1.courses[0].lessonProgress['fsi-original-25-day-01-fast'], 'no separate fast progress key');
  assert(prof1.items['cantonese-foundations:expr:existing'], 'existing SRS item preserved');
  const words = ['w:雖然','w:但係','w:眼瞓','w:瞓唔著','w:仲係','w:有時','w:練習','w:唔舒服','w:兩年','w:女朋友','w:忙','w:每日','w:返工','w:學'];
  for (const w of words) {
    const key = 'cantonese-foundations:lex:' + w;
    assert(prof1.items[key], 'SRS enrolled ' + w);
    for (const mod of ['reading','listening','recall']) assert(prof1.items[key][mod], `${key} ${mod}`);
  }
  console.log('SRS word items enrolled:', words.length, 'example:', JSON.stringify(prof1.items['cantonese-foundations:lex:w:瞓唔著']).slice(0, 180));
  console.log('logs after normal:', logs);
  await page.screenshot({ path: EVIDENCE_DIR + '/vocab-normal-complete.png' });

  // Close lesson and verify SRS review surfaces the new vocabulary as
  // individual reading, listening and recall cards with audio.
  await frame.locator('#exit-btn').click();
  await page.waitForTimeout(500);
  await page.locator('#tab-review').click();
  await page.waitForTimeout(400);
  const dueTxt = await page.locator('#due-count-review').innerText();
  console.log('review due count:', dueTxt);
  assert(parseInt(dueTxt, 10) >= 45, 'review has reading+listening+recall cards for the words');
  await page.locator('#review-start').click();
  await page.waitForTimeout(700);
  const seenMods = [];
  const seenDetail = [];
  for (let k = 0; k < 9; k++) {
    const rc = page.locator('#review-area .review-card');
    await rc.waitFor({ timeout: 5000 });
    const mod = await rc.getAttribute('data-review-modality');
    const prompt = await rc.locator('.review-prompt').innerText();
    const target = (await rc.locator('.target').allInnerTexts()).join(' ').trim();
    const audioIds = await rc.locator('[data-review-audio]').evaluateAll(es => es.map(e => e.getAttribute('data-review-audio')));
    if (mod === 'reading' && target.includes('雖然')) {
      assert(await rc.locator('[data-review-audio="word-seoi1-jin4"]').count(), 'reading card exposes word audio');
    }
    if (mod === 'listening' && audioIds.includes('word-seoi1-jin4')) {
      assert(await rc.locator('[data-review-audio="word-seoi1-jin4"]').count() > 0, 'listening card uses word audio');
      seenMods.push('listening');
    }
    if (mod === 'recall' && (prompt.includes('although') || (await rc.locator('.review-answer').innerText()).includes('although'))) seenMods.push('recall');
    if (mod === 'reading' && target.includes('雖然')) seenMods.push('reading');
    seenDetail.push(`${mod}:${target || prompt}`.slice(0, 60));
    await rc.locator('#review-show').click(); await page.waitForTimeout(120);
    const ans = await rc.locator('.review-answer').innerText();
    assert(ans.includes('雖然') || ans.includes('seoi1 jin4') || ans.includes('although') || ans.length > 0, 'review answer present');
    const r2 = rc.locator('[data-r="2"]');
    assert(await r2.count(), 'review rating control');
    await r2.click(); await page.waitForTimeout(500);
    if (seenMods.includes('reading') && seenMods.includes('listening') && seenMods.includes('recall')) break;
  }
  console.log('review cards seen:', seenDetail);
  console.log('review modalities seen for 雖然:', seenMods);
  assert(seenMods.includes('reading') && seenMods.includes('listening') && seenMods.includes('recall'), 'SRS review surfaces reading, listening and recall for the new word');
  await page.locator('#review-back').click(); await page.waitForTimeout(300);
  await page.screenshot({ path: EVIDENCE_DIR + '/vocab-normal-review.png' });

  // Fast track on same profile after reload: switch to fast, open same lesson
  await page.reload({ waitUntil: 'networkidle' }); await page.waitForTimeout(500);
  frame = await openLesson(page, 'fsi-original-25-day-01', 'fast');
  st = await info(frame);
  assert.equal(st.prog, 'Card 1 / 53', 'fast total cards');
  console.log('fast card1 total 53; track persisted:', (await profileStore(page)).track);
  // Collect targets over the vocabulary section (cards 3..22): 10 core words each intro+recall
  const fastTargets = [];
  for (let i = 0; i < 21; i++) {
    st = await info(frame);
    if (i >= 2 && i < 22) {
      if (st.teacher === 'New word' || st.teacher === 'Recall from the English cue.') {
        // recall target only visible after reveal; use intro target if present
        if (st.target) fastTargets.push(st.target);
      }
    }
    if (i < 21) st = await advance(frame);
  }
  console.log('fast vocab targets seen:', JSON.stringify(fastTargets));
  for (const w of ['雖然','但係','眼瞓','瞓唔著','仲係','有時','練習','唔舒服','兩年','女朋友']) {
    assert(fastTargets.includes(w), 'fast includes core ' + w);
  }
  for (const w of ['忙','每日','返工','學']) {
    assert(!fastTargets.includes(w), 'fast skips familiar ' + w);
  }
  // Check sidecar loaded for fast content id and no narration warnings
  // Complete fast track quickly
  guard = 0; completed = false;
  while (guard++ < 120) {
    const cur = await info(frame);
    if (cur.complete) { completed = true; break; }
    await advance(frame);
  }
  assert(completed, 'fast lesson completed');
  await page.waitForTimeout(1000);
  const store2 = await profileStore(page);
  const prof2 = store2.profiles.find(p => p.id === 'learner-seed');
  assert(prof2.courses[0].lessonProgress['fsi-original-25-day-01'].completed, 'shared lesson progress still completed');
  assert(!prof2.courses[0].lessonProgress['fsi-original-25-day-01-fast'], 'still no fast progress key');
  assert.equal(prof2.courses[0].lessonProgress['fsi-original-01-day-01'].notes, 'preserve-me', 'unrelated progress still preserved');
  console.log('fast completion uses shared progress; logs:', logs);

  // Account isolation: add a second profile through the UI
  await page.reload({ waitUntil: 'networkidle' }); await page.waitForTimeout(500);
  page.once('dialog', d => d.accept('Learner 2'));
  await page.locator('#new-profile').click();
  await page.waitForTimeout(600);
  const store3 = await profileStore(page);
  assert.equal(store3.profiles.length, 2, 'second profile created');
  const profB = store3.profiles.find(p => p.name === 'Learner 2');
  assert(profB, 'new profile exists');
  assert(!profB.items || Object.keys(profB.items).length === 0, 'new profile has no SRS items');
  assert(!profB.courses || profB.courses.every(c => !c.lessonProgress || Object.keys(c.lessonProgress).length === 0), 'new profile has no lesson progress');
  // switch back to profile A
  await page.locator('#profile-select').selectOption('learner-seed');
  await page.waitForTimeout(500);
  const store4 = await profileStore(page);
  const profA = store4.profiles.find(p => p.id === 'learner-seed');
  assert.equal(profA.courses[0].lessonProgress['fsi-original-25-day-01'].completed, true, 'profile A progress isolated and retained');
  console.log('account isolation: profiles=', store4.profiles.map(p => p.name), 'A completed=', !!profA.courses[0].lessonProgress['fsi-original-25-day-01'].completed, 'B items=', Object.keys(profB.items || {}).length);

  console.log('FINAL LOGS', logs);
  assert.equal(logs.filter(l => /Error|PAGEERR|sidecar|glon_load/.test(l)).length, 0, 'no runtime errors');
  await ctx.close(); await browser.close();
  console.log('VOCAB_ACCEPT_OK');
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
