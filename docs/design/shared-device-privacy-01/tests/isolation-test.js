const { chromium } = require('playwright');
const BASE=(process.env.SHARED_BASE||'https://127.0.0.1:9469').replace(/\/$/,'');
const USER_A=process.env.SHARED_USER_A||'';
const USER_B=process.env.SHARED_USER_B||'';
const PW=process.env.SHARED_PASS||'';
async function login(p,u,pw){await p.locator('#cloud-slot input[placeholder="Username"]').fill(u);await p.locator('#cloud-slot input[placeholder="Password"]').fill(pw);await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}),p.getByRole('button',{name:'Sign in'}).click()]);await p.waitForTimeout(1800);}
async function info(p){return p.evaluate(()=>{
 const s=window.__glonState?window.__glonState():null; const c=s&&s.current?s.current.courses[0]:null; const lp=c&&c.lessonProgress['fsi-01-day-01']||{};
 return {locked:!!document.querySelector('.locked-note'), body:document.body.innerText,
  cloud:document.querySelector('#cloud-slot')?.innerText.split('\n')[0],
  current:s&&s.current?s.current.id:null, name:s&&s.current?s.current.name:null,
  completed:!!lp.completed, items:s&&s.current?Object.keys(s.current.items||{}).length:0,
  keys:Object.keys(localStorage).filter(k=>k.startsWith('glon-l3-profiles-v1')).map(k=>[k,(JSON.parse(localStorage.getItem(k)||'[]')||[]).map(p=>p.name)]),
  active:{a:localStorage.getItem('glon-l3-active-v1:257'),b:localStorage.getItem('glon-l3-active-v1:258')}};
});}
(async()=>{const b=await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors']});const ctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:'canto',password:'test'},viewport:{width:390,height:844},isMobile:true,hasTouch:true});const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(BASE+'/student/',{waitUntil:'networkidle'});await p.waitForTimeout(800);
 await login(p,USER_A,PW); const a=await info(p); console.log('A',JSON.stringify({locked:a.locked,cloud:a.cloud,name:a.name,completed:a.completed,items:a.items,keys:a.keys,active:a.active}));
 await p.getByRole('button',{name:'Sign out'}).click(); await p.waitForTimeout(1200); const out=await info(p); console.log('OUT',JSON.stringify({locked:out.locked,name:out.name,hasA:/P09 A/.test(out.body),hasCompleted:/completed lesson|1 of 25|fsi-01-day-01/.test(out.body),keys:out.keys}));
 await login(p,USER_B,PW); const bb=await info(p); console.log('B',JSON.stringify({locked:bb.locked,cloud:bb.cloud,name:bb.name,completed:bb.completed,items:bb.items,hasA:/P09 A/.test(bb.body),keys:bb.keys,active:bb.active}));
 await p.getByRole('button',{name:'Sign out'}).click(); await p.waitForTimeout(1000); await login(p,USER_A,PW); const a2=await info(p); console.log('A2',JSON.stringify({locked:a2.locked,cloud:a2.cloud,name:a2.name,completed:a2.completed,items:a2.items,keys:a2.keys}));
 console.log('errors',errs.slice(0,3)); await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
