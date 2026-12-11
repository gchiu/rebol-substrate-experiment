const { chromium } = require('playwright');
const BASE=(process.env.SHARED_BASE||'https://127.0.0.1:9469').replace(/\/$/,'');
const USER_A=process.env.SHARED_USER_A||'';
const USER_B=process.env.SHARED_USER_B||'';
const PW=process.env.SHARED_PASS||'';
async function login(p,u,pw){await p.locator('#cloud-slot input[placeholder="Username"]').fill(u);await p.locator('#cloud-slot input[placeholder="Password"]').fill(pw);await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}),p.getByRole('button',{name:'Sign in'}).click()]);await p.waitForTimeout(1500);}
(async()=>{const b=await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors']});const ctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:'canto',password:'test'}});const p1=await ctx.newPage();await p1.goto(BASE+'/student/',{waitUntil:'networkidle'});await p1.waitForTimeout(700);await login(p1,USER_A,PW);const a=await p1.evaluate(async()=>{const d=await (await fetch('/api/session',{cache:'no-store'})).json();return {id:d.student&&d.student.id,csrf:d.csrf};});console.log('A session',a.id,!!a.csrf);
const p2=await ctx.newPage();await p2.goto(BASE+'/student/',{waitUntil:'networkidle'});await p2.waitForTimeout(800);await p2.getByRole('button',{name:'Sign out'}).click();await p2.waitForTimeout(700);await login(p2,USER_B,PW);console.log('B session',await p2.evaluate(async()=>(await (await fetch('/api/session',{cache:'no-store'})).json()).student.id));
const r1=await p1.evaluate(async(csrf)=>{const r=await fetch('/api/sync?after=&course=cantonese-foundations&history=auto',{cache:'no-store',headers:{'X-CSRF-Token':csrf}});return {status:r.status,body:await r.text()};},a.csrf);
const r2=await p1.evaluate(async()=>{const r=await fetch('/api/sync?after=&course=cantonese-foundations&history=auto',{cache:'no-store'});return {status:r.status,body:await r.text()};});
console.log('stale A csrf under B cookie',r1.status,r1.body.slice(0,80));
console.log('missing csrf under B cookie',r2.status,r2.body.slice(0,80));
await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
