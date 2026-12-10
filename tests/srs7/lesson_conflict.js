const { chromium } = require('playwright');
const BASE = process.env.S7_BASE || 'https://160.30.240.168:9456';
const BASIC = process.env.S7_BASIC_USER ? { username: process.env.S7_BASIC_USER, password: process.env.S7_BASIC_PASS || '' } : null;
const USER = process.env.S7_USER, PASS = process.env.S7_PASS;
async function login(page){
 await page.goto(BASE+'/student/',{waitUntil:'domcontentloaded'});
 await page.evaluate(async({u,p})=>{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({username:u,password:p}).toString()});if(!r.ok)throw new Error('login '+r.status);},{u:USER,p:PASS});
 await page.reload({waitUntil:'domcontentloaded'});
 await page.waitForFunction(()=>window.Cloud&&window.Learner&&window.__schedule,null,{timeout:20000});
 await page.waitForFunction(()=>!!localStorage.getItem('glon-cloud-profile-v1'),null,{timeout:20000}).catch(()=>{});
 await page.waitForFunction(()=>window.Cloud.pendingCount()===0,null,{timeout:20000}).catch(()=>{});
}
async function setLesson(page, completed, slide){
 await page.evaluate(({completed,slide})=>{
  const L=window.Learner, ps=L.loadProfiles(), id=localStorage.getItem('glon-cloud-profile-v1');
  let p=ps.find(x=>x.id===id)||ps[0];
  if(!p){p=L.newProfile('Probe');ps.push(p);localStorage.setItem('glon-cloud-profile-v1',p.id);L.setActive(p.id);}
  const course='cantonese-foundations';
  const c=p.courses.find(x=>x.courseId===course)||(p.courses.push({courseId:course,enrolled:true,lessonProgress:{}}),p.courses[p.courses.length-1]);
  c.lessonProgress['fsi-01-day-03']={started:true,completed,lastSlide:slide,best:completed?'2026-12-09T12:00:00Z':null,reviewEnrolled:false};
  L.saveProfiles(ps);
 },{completed,slide});
}
async function wait(page){
 const t=Date.now();
 while(Date.now()-t<30000){const s=await page.evaluate(()=>({p:Cloud.pendingCount(),t:Cloud.status()}));if(s.p===0&&!/pending|retry|conflict/i.test(s.t))return s;await page.waitForTimeout(100);}
 throw new Error('timeout '+JSON.stringify(await page.evaluate(()=>({p:Cloud.pendingCount(),t:Cloud.status(),k:Cloud.pendingKeys()}))));
}
(async()=>{
 const b=await chromium.launch({headless:true});
 const opts={ignoreHTTPSErrors:true,serviceWorkers:'block',...(BASIC?{httpCredentials:BASIC}:{})};
 const A=await b.newContext({...opts,viewport:{width:1280,height:800}}), B=await b.newContext({...opts,viewport:{width:390,height:844},isMobile:true,hasTouch:true});
 const a=await A.newPage(), c=await B.newPage();
 await login(a); await login(c);
 for (const p of [a,c]) await p.route('**/api/lesson?**',async r=>{if(r.request().method()==='PUT')await new Promise(x=>setTimeout(x,1500));await r.continue();});
 await setLesson(a,true,20); await setLesson(c,false,5);
 await Promise.all([a.evaluate(()=>{window.__f=Cloud.flush();}),c.evaluate(()=>{window.__f=Cloud.flush();})]);
 await Promise.all([a.evaluate(()=>window.__f),c.evaluate(()=>window.__f)]);
 const sa=await wait(a), sc=await wait(c);
 const row=await a.evaluate(async()=>{let after='',all=[];for(;;){const r=await fetch('/api/sync?course=cantonese-foundations&after='+encodeURIComponent(after));const d=await r.json();all.push(...(d.rows||[]));if(d.done||!d.next)break;after=d.next;}const x=all.find(r=>r.lesson==='fsi-01-day-03');return x&&{completed:x.completed,slide:x.last_slide,version:x.version};});
 console.log(JSON.stringify({a:sa,c:sc,row},null,1));
 await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
