const { chromium } = require('playwright');
const BASE=(process.env.SHARED_BASE||'https://127.0.0.1:9469').replace(/\/$/,'');
const USER_A=process.env.SHARED_USER_A||'';
const USER_B=process.env.SHARED_USER_B||'';
const PW=process.env.SHARED_PASS||'';
async function login(p,u,pw){await p.locator('#cloud-slot input[placeholder="Username"]').fill(u);await p.locator('#cloud-slot input[placeholder="Password"]').fill(pw);await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}),p.getByRole('button',{name:'Sign in'}).click()]);await p.waitForTimeout(1800);}
(async()=>{const b=await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors']});const ctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:'canto',password:'test'},viewport:{width:390,height:844},isMobile:true,hasTouch:true});const p=await ctx.newPage();await p.goto(BASE+'/version.js');
await p.evaluate(()=>{
 const legacy=[
  {id:'learner-legacyA',name:'Legacy A',courses:[{courseId:'cantonese-foundations',enrolled:true,lessonProgress:{'legacy-marker':{started:true,completed:false,lastSlide:2}}}],items:{},history:[],prefs:{}},
  {id:'learner-guest',name:'Guest',courses:[],items:{},history:[],prefs:{}}
 ];
 localStorage.setItem('glon-l3-profiles-v1',JSON.stringify(legacy));
 localStorage.setItem('glon-l3-active-v1','learner-legacyA');
 localStorage.setItem('glon-cloud-profile-v1:257','learner-legacyA');
 localStorage.setItem('glon-cloud-profile-v1:258','learner-legacyA');
 localStorage.removeItem('glon-l3-storage-v2');
 localStorage.removeItem('glon-cloud-session-v1');
 localStorage.removeItem('glon-last-account-v1');
});
await p.goto(BASE+'/student/',{waitUntil:'networkidle'});await p.waitForTimeout(900);
console.log('signed out keys',await p.evaluate(()=>Object.keys(localStorage).filter(k=>k.startsWith('glon-l3-profiles-v1')).map(k=>[k,(JSON.parse(localStorage.getItem(k)||'[]')||[]).map(x=>x.name)])));
await login(p,USER_A,PW);
const a=await p.evaluate(()=>({name:window.__glonState().current.name,id:window.__glonState().current.id,marker:window.__glonState().current.courses[0].lessonProgress['legacy-marker']||null,keys:Object.keys(localStorage).filter(k=>k.startsWith('glon-l3-profiles-v1')).map(k=>[k,(JSON.parse(localStorage.getItem(k)||'[]')||[]).map(x=>x.name)])}));
console.log('A after migration',JSON.stringify(a));
await p.getByRole('button',{name:'Sign out'}).click();await p.waitForTimeout(900);await login(p,USER_B,PW);
const bb=await p.evaluate(()=>({name:window.__glonState().current.name,id:window.__glonState().current.id,marker:window.__glonState().current.courses[0].lessonProgress['legacy-marker']||null,keys:Object.keys(localStorage).filter(k=>k.startsWith('glon-l3-profiles-v1')).map(k=>[k,(JSON.parse(localStorage.getItem(k)||'[]')||[]).map(x=>x.name)]),old:localStorage.getItem('glon-l3-profiles-v1')}));
console.log('B after migration',JSON.stringify(bb));
await b.close();})().catch(e=>{console.error('FAIL',e);process.exit(1)});
