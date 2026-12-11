const { chromium } = require('playwright');
const BASE=(process.env.SHARED_BASE||'https://127.0.0.1:9469').replace(/\/$/,'');
const USER_A=process.env.SHARED_USER_A||'';
const USER_B=process.env.SHARED_USER_B||'';
const PW=process.env.SHARED_PASS||'';
async function login(p){await p.locator('#cloud-slot input[placeholder="Username"]').fill(USER_A);await p.locator('#cloud-slot input[placeholder="Password"]').fill(PW);await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}),p.getByRole('button',{name:'Sign in'}).click()]);await p.waitForTimeout(1600);}
async function state(p){return p.evaluate(()=>{const s=window.__glonState?window.__glonState():null;return {hasState:!!s,current:s&&s.current?s.current.name:null,locked:!!document.querySelector('.locked-note'),units:document.querySelectorAll('#unit-list li').length,due:document.querySelector('#due-count')?.innerText,profileHidden:document.querySelector('.profile-box')?document.querySelector('.profile-box').hidden:null,body:document.body.innerText};});}
(async()=>{const b=await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors']});const ctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:'canto',password:'test'},viewport:{width:390,height:844},isMobile:true,hasTouch:true});const p=await ctx.newPage();await p.goto(BASE+'/student/',{waitUntil:'networkidle'});await p.waitForTimeout(900);
const fresh=await state(p);console.log('fresh',JSON.stringify({...fresh,body:undefined}),'hasName',/P09|Demo Student|Learner 1/.test(fresh.body));
await login(p);const inState=await state(p);console.log('in',inState.current,inState.units,'due',inState.due);await p.getByRole('button',{name:'Sign out'}).click();await p.waitForTimeout(1200);const out=await state(p);console.log('out',JSON.stringify({...out,body:undefined}),'hasName',/P09|Demo Student|Learner 1/.test(out.body),'hasProgress',/1 of 25|completed lesson/.test(out.body));
await b.close();})().catch(e=>{console.error(e);process.exit(1)});
