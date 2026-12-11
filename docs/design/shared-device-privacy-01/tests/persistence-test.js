const { chromium } = require('playwright');
const fs = require('fs');
const acct = {password:PW};
const BASE=(process.env.SHARED_BASE||'https://127.0.0.1:9469').replace(/\/$/,'');
const USER_A=process.env.SHARED_USER_A||'';
const USER_B=process.env.SHARED_USER_B||'';
const PW=process.env.SHARED_PASS||'';
const results = { build:null, checks:{}, errors:[], audio:[], popup:{}, review:{}, sync:{} };

async function login(context){
  const p = await context.newPage();
  p.on('pageerror', e => results.errors.push(e.message));
  p.on('response', r => { if(/\.(wav|mp3)(\?|$)/.test(r.url())) results.audio.push({status:r.status(),url:r.url().split('/').pop().slice(0,80)}); });
  await p.goto(BASE+'/student/', {waitUntil:'networkidle'});
  await p.waitForTimeout(500);
  await p.locator('input[placeholder="Username"]').fill(USER_A);
  await p.locator('input[placeholder="Password"]').fill(acct.password);
  await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}), p.getByRole('button',{name:'Sign in'}).click()]);
  await p.waitForFunction(() => document.querySelector('#cloud-slot') && document.querySelector('#cloud-slot').innerText.includes('Cloud:'), null, {timeout:20000});
  results.build = await p.evaluate(()=>window.__GLON_BUILD__);
  results.checks.login = (await p.locator('#cloud-slot').innerText()).includes('Cloud:');
  return p;
}

async function lessonFrame(p){ return p.frames().find(f => f.url().includes('preview.html')); }

async function step(fr){
  return fr.evaluate(() => {
    const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
    const all = sel => [...document.querySelectorAll(sel)].filter(vis);
    const restart = all("[data-glon-event='restart']")[0];
    if (restart) return 'complete';
    const reveal = all("[data-glon-event='reveal']")[0];
    if (reveal) { reveal.click(); return 'reveal'; }
    const next = all("[data-glon-event='next']")[0];
    if (next) { next.click(); return 'next'; }
    const heard = all("[data-glon-event='remembered']")[0];
    if (heard) { heard.click(); return 'heard'; }
    return 'none';
  });
}

async function openFoundationLesson(p){
  if (!await p.locator('[data-lesson-id="fsi-01-day-01"]').isVisible().catch(()=>false)) {
    await p.locator('[data-toggle-chapter="unit-greetings"]').click(); await p.waitForTimeout(300);
  }
  await p.locator('[data-lesson-id="fsi-01-day-01"]').click();
  const f = p.frameLocator('#lesson-frame');
  await f.locator('#goals-screen').waitFor({state:'visible',timeout:20000}).catch(()=>{});
  if (await f.getByRole('button',{name:/^Start/}).count()) await f.getByRole('button',{name:/^Start/}).first().click();
  await p.waitForTimeout(600);
  return await lessonFrame(p);
}

async function completeFoundation(p, fr){
  let slides = 0;
  for (let i=0;i<40;i++){
    const st = await fr.evaluate(()=>{
      const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
      return { sub:document.querySelector('#lesson-sub')?.textContent||'', prompt:document.querySelector('.prompt-en')?.innerText||'',
        reveal:[...document.querySelectorAll("[data-glon-event='reveal']")].some(vis) };
    });
    if (st.prompt.startsWith('Say hello.') && st.reveal) break;
    const r = await step(fr);
    if (r === 'complete') break;
    await p.waitForTimeout(320);
    slides++;
  }
  const sub = await fr.evaluate(()=>document.querySelector('#lesson-sub')?.textContent || '');
  results.checks.progressionReachedRecall = sub.includes('Slide 6');
  const prompt = await fr.evaluate(()=>document.querySelector('.prompt-en')?.innerText || '');
  results.checks.instructionOnlyRoles = (await fr.evaluate(()=>document.querySelectorAll('.prompt-instruction').length)) === 1 &&
    (await fr.evaluate(()=>document.querySelectorAll('.prompt-sentence').length)) === 0;
  results.checks.instructionText = prompt;

  // Answer reveal.
  await fr.locator("#glon-root [data-glon-event='reveal']").first().click({timeout:5000});
  await p.waitForTimeout(600);
  results.checks.answerReveal = (await fr.locator('#glon-root .target').count()) > 0;

  // Answer audio playback.
  const audioBefore = results.audio.length;
  const play = fr.locator("#glon-root .answer [data-glon-event='audio-play']").first();
  if (await play.count()) { await play.click({force:true}); await p.waitForTimeout(900); }
  results.checks.answerAudioClicked = await play.count() > 0;
  results.checks.answerAudioRequests = results.audio.length - audioBefore;

  // Dictionary/word details.
  const seg = fr.locator('#glon-root .target .seg').first();
  if (await seg.count()) { await seg.click({force:true}); await p.waitForTimeout(700); }
  results.popup = await fr.locator('body').evaluate(()=>{
    const el=document.querySelector('.word-pop'); if(!el) return {popup:false};
    const r=el.getBoundingClientRect(), nav=document.querySelector('#glon-root .card .nav'), nr=nav?nav.getBoundingClientRect():null;
    return {popup:true, cls:el.className, left:Math.round(r.left),top:Math.round(r.top),right:Math.round(r.right),bottom:Math.round(r.bottom),
      inViewport:r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,
      navOverlap:nr?Math.round(Math.max(0,Math.min(r.bottom,nr.bottom)-Math.max(r.top,nr.top))):0,
      close:!!el.querySelector('.wp-close'), scroll:el.scrollHeight>el.clientHeight,
      jyut:!!el.querySelector('.wp-jyut'), audio:!!el.querySelector('.wp-audio'), chars:el.querySelectorAll('.wp-char').length};
  });
  results.checks.dictionary = results.popup.popup && results.popup.close && results.popup.inViewport && results.popup.navOverlap === 0;

  // Word audio.
  const wa = fr.locator('.word-pop .wp-audio').first();
  if (await wa.count()) { const n=results.audio.length; await wa.click({force:true}); await p.waitForTimeout(700); results.checks.wordAudioRequests = results.audio.length - n; }
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  results.checks.escapeDismiss = (await fr.locator('.word-pop').count()) === 0;

  // Finish the lesson.
  for (let i=0;i<40;i++){
    const r = await step(fr);
    if (r === 'complete') break;
    await p.waitForTimeout(320);
  }
  await p.waitForTimeout(600);
  const state = await p.evaluate(()=>{ const s=window.__glonState(); const c=s.current.courses[0]; return {p:c.lessonProgress['fsi-01-day-01'], items:Object.keys(s.current.items||{}).length}; });
  results.checks.lessonCompleted = !!(state.p && state.p.completed);
  results.checks.reviewItemsCreated = state.items > 0;
  results.checks.lessonState = state.p;

  // Cloud save.
  try { await p.waitForFunction(() => (document.querySelector('.cloud-status')||{}).textContent === 'Synced.', null, {timeout:20000}); results.sync.afterLesson = 'Synced.'; }
  catch(e){ results.sync.afterLesson = await p.locator('.cloud-status').innerText().catch(()=> 'unknown'); }
  results.checks.cloudSavedLesson = results.sync.afterLesson === 'Synced.';
  await fr.locator('#exit-btn').click().catch(()=>{});
  await p.waitForTimeout(600);
}

async function testReview(p){
  await p.locator('#tab-review').click(); await p.waitForTimeout(400);
  const due = await p.locator('#due-count-review').innerText().catch(()=> '0');
  results.review.due = due;
  await p.locator('#review-start').click(); await p.waitForTimeout(1200);
  const card = p.locator('.review-card').first();
  results.checks.reviewCard = (await card.count()) > 0;
  if (!results.checks.reviewCard) { results.review.status = 'no card'; return; }
  results.review.modality = await card.getAttribute('data-review-modality');
  await p.locator('#review-show').click(); await p.waitForTimeout(300);
  const rating = p.locator('.review-card [data-r="2"]').first();
  results.checks.reviewGradeVisible = (await rating.count()) > 0;
  const histBefore = await p.evaluate(()=>window.__glonState().current.history.length);
  if (await rating.count()) { await rating.click({force:true}); await p.waitForTimeout(1200); }
  const histAfter = await p.evaluate(()=>window.__glonState().current.history.length);
  results.checks.reviewGradeSaved = histAfter > histBefore;
  results.review.history = [histBefore, histAfter];
  try { await p.waitForFunction(() => (document.querySelector('.cloud-status')||{}).textContent === 'Synced.', null, {timeout:20000}); results.sync.afterReview = 'Synced.'; }
  catch(e){ results.sync.afterReview = await p.locator('.cloud-status').innerText().catch(()=> 'unknown'); }
  results.checks.cloudSavedReview = results.sync.afterReview === 'Synced.';
}

async function testThreeRoles(p){
  await p.locator('#tab-learn').click().catch(()=>{});
  await p.locator('[data-main-unit="main-2"]').click(); await p.waitForTimeout(400);
  if (!await p.locator('[data-lesson-id="fsi-original-25-day-01"]').isVisible().catch(()=>false)) { await p.locator('[data-toggle-chapter="unit-fsi-original-25"]').click(); await p.waitForTimeout(300); }
  await p.locator('[data-lesson-id="fsi-original-25-day-01"]').click();
  const f = p.frameLocator('#lesson-frame');
  await f.locator('#goals-screen').waitFor({state:'visible',timeout:20000}).catch(()=>{});
  if (await f.getByRole('button',{name:/^Start/}).count()) await f.getByRole('button',{name:/^Start/}).first().click();
  await p.waitForTimeout(600);
  await f.locator('#navigator-btn').click(); await p.waitForTimeout(300);
  await f.locator('#slide-list button').nth(5).click(); await p.waitForTimeout(500);
  if (await f.locator('#drawer-close').isVisible().catch(()=>false)) await f.locator('#drawer-close').click();
  await p.waitForTimeout(700);
  results.threeRoles = await f.locator('body').evaluate(()=>({
    instruction:document.querySelector('.prompt-instruction')?.textContent||null,
    sentence:document.querySelector('.prompt-sentence')?.textContent||null,
    encouragement:document.querySelector('.prompt-encouragement')?.textContent||null,
    counts:[document.querySelectorAll('.prompt-instruction').length,document.querySelectorAll('.prompt-sentence').length,document.querySelectorAll('.prompt-encouragement').length]
  }));
  results.checks.threeRoleExample = results.threeRoles.instruction==='Say in Cantonese' && !!results.threeRoles.sentence && results.threeRoles.encouragement==='Take your time.';
  await f.locator('#exit-btn').click().catch(()=>{});
  await p.waitForTimeout(500);
}

(async()=>{
 const b = await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors','--autoplay-policy=no-user-gesture-required']});
 const ctx = await b.newContext({ignoreHTTPSErrors:true,viewport:{width:1440,height:900},httpCredentials:{username:'canto',password:'test'}});
 const p = await login(ctx);
 const fr = await openFoundationLesson(p);
 results.checks.lessonOpened = !!fr;
 if (fr) await completeFoundation(p, fr);
 if (results.checks.lessonCompleted) await testReview(p);
 await testThreeRoles(p);

 // Mobile dictionary placement on the same promoted build.
 const mctx = await b.newContext({ignoreHTTPSErrors:true,viewport:{width:390,height:844},isMobile:true,hasTouch:true,httpCredentials:{username:'canto',password:'test'}});
 const mp = await login(mctx);
 await mp.locator('[data-main-unit="main-2"]').click(); await mp.waitForTimeout(400);
 if (!await mp.locator('[data-lesson-id="fsi-original-25-day-01"]').isVisible().catch(()=>false)) { await mp.locator('[data-toggle-chapter="unit-fsi-original-25"]').click(); await mp.waitForTimeout(300); }
 await mp.locator('[data-lesson-id="fsi-original-25-day-01"]').click();
 const mf = mp.frameLocator('#lesson-frame'); await mf.locator('#goals-screen').waitFor({state:'visible',timeout:20000}).catch(()=>{});
 if (await mf.getByRole('button',{name:/^Start/}).count()) await mf.getByRole('button',{name:/^Start/}).first().click();
 await mp.waitForTimeout(600);
 await mf.locator('#navigator-btn').click(); await mp.waitForTimeout(300); await mf.locator('#slide-list button').nth(5).click(); await mp.waitForTimeout(500);
 if (await mf.locator('#drawer-close').isVisible().catch(()=>false)) await mf.locator('#drawer-close').click();
 await mp.waitForTimeout(700);
 await mf.locator("#glon-root [data-glon-event='reveal']").first().click(); await mp.waitForTimeout(500);
 await mf.locator('#glon-root .target .seg').first().click({force:true}); await mp.waitForTimeout(700);
 results.mobile = await mf.locator('body').evaluate(()=>{const el=document.querySelector('.word-pop');if(!el)return {popup:false};const r=el.getBoundingClientRect();return {popup:true,cls:el.className,left:Math.round(r.left),top:Math.round(r.top),right:Math.round(r.right),bottom:Math.round(r.bottom),vw:innerWidth,vh:innerHeight,inViewport:r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1,close:!!el.querySelector('.wp-close')};});
 results.checks.mobileSheet = results.mobile.popup && results.mobile.cls.includes('word-pop-sheet') && results.mobile.inViewport && results.mobile.close;

 results.pass = Object.entries(results.checks).filter(([k,v])=>typeof v==='boolean').every(([,v])=>v);
 results.checksSummary = Object.fromEntries(Object.entries(results.checks).filter(([k,v])=>typeof v==='boolean'));
 fs.writeFileSync('/var/tmp/glon-pilot-ux-results.json', JSON.stringify(results,null,2));
 console.log(JSON.stringify(results,null,2));
 await b.close();
})().catch(e=>{console.error('FAIL',e);try{fs.writeFileSync('/var/tmp/glon-pilot-ux-results.json',JSON.stringify({...results,fatal:String(e)},null,2));}catch(_){}process.exit(1)});
