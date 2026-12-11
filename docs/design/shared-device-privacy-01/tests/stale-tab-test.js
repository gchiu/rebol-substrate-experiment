const { chromium } = require('playwright');
const BASE=(process.env.SHARED_BASE||'https://127.0.0.1:9469').replace(/\/$/,'');
const USER_A=process.env.SHARED_USER_A||'';
const USER_B=process.env.SHARED_USER_B||'';
const PW=process.env.SHARED_PASS||'';
async function login(p,u,pw){
  await p.locator('#cloud-slot input[placeholder="Username"]').fill(u);
  await p.locator('#cloud-slot input[placeholder="Password"]').fill(pw);
  await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}),p.getByRole('button',{name:'Sign in'}).click()]);
  await p.waitForTimeout(1600);
}
async function openAndAdvance(p){
  if (!await p.locator('[data-lesson-id="fsi-01-day-02"]').isVisible().catch(()=>false)) {
    await p.locator('[data-toggle-chapter="unit-greetings"]').click().catch(()=>{});
    await p.waitForTimeout(300);
  }
  await p.locator('[data-lesson-id="fsi-01-day-02"]').click();
  const f=p.frameLocator('#lesson-frame');
  await f.locator('#goals-screen').waitFor({state:'visible',timeout:20000}).catch(()=>{});
  const start=f.getByRole('button',{name:/^Start/});
  if (await start.count()) await start.first().click();
  await p.waitForTimeout(800);
  const fr=p.frames().find(x=>x.url().includes('preview.html'));
  for (let i=0;i<6;i++){
    const next=fr.locator("[data-glon-event='next']").first();
    if (await next.count()) { await next.click(); break; }
    const heard=fr.locator("[data-glon-event='remembered']").first();
    if (await heard.count()) { await heard.click(); break; }
    await p.waitForTimeout(400);
  }
  await p.waitForTimeout(1200);
}
async function pending(p,sid){return p.evaluate((sid)=>JSON.parse(localStorage.getItem('glon-cloud-pending-v1:'+sid)||'[]'),sid);}
(async()=>{
 const b=await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors']});
 const ctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:'canto',password:'test'},viewport:{width:1280,height:900}});
 const p1=await ctx.newPage(); const errs=[]; p1.on('pageerror',e=>errs.push(e.message));
 await p1.goto(BASE+'/student/',{waitUntil:'networkidle'}); await p1.waitForTimeout(800);
 await login(p1,USER_A,PW);
 await p1.route('**/api/**', r=>r.abort());
 await openAndAdvance(p1);
 const pend1=await pending(p1,257);
 console.log('pending after offline step',pend1.length,pend1.slice(0,2));
 const p2=await ctx.newPage();
 await p2.route('**/api/lesson*', r=>r.abort());
 await p2.goto(BASE+'/student/',{waitUntil:'networkidle'}); await p2.waitForTimeout(1000);
 console.log('p2 sees A locked?',await p2.locator('.locked-note').count(),'cloud',await p2.locator('#cloud-slot').innerText().then(t=>t.split('\n')[0]));
 await p2.getByRole('button',{name:'Sign out'}).click(); await p2.waitForTimeout(900);
 console.log('p1 locked after p2 signout',await p1.locator('.locked-note').count(),'hasA',/P09 A/.test(await p1.locator('body').innerText()));
 await login(p2,USER_B,PW);
 console.log('p2 after B',await p2.locator('#cloud-slot').innerText().then(t=>t.split('\n')[0]),'hasA',/P09 A/.test(await p2.locator('body').innerText()));
 console.log('p1 still locked',await p1.locator('.locked-note').count(),'pending kept',(await pending(p1,257)).length);
 await p1.unroute('**/api/**');
 // Sign A back in on the stale tab.
 await login(p1,USER_A,PW);
 await p1.waitForTimeout(2500);
 const p1state=await p1.evaluate(()=>{const s=window.__glonState();const c=s.current.courses[0];return {name:s.current.name,lp:c.lessonProgress['fsi-01-day-02']||null,items:Object.keys(s.current.items||{}).length};});
 console.log('p1 after A signin',JSON.stringify(p1state),'pending',(await pending(p1,257)).length);
 console.log('p2 locked after A signin',await p2.locator('.locked-note').count(),'hasA',/P09 A/.test(await p2.locator('body').innerText()));
 console.log('errors',errs.slice(0,3));
 await b.close();
})().catch(e=>{console.error('FAIL',e);process.exit(1)});
