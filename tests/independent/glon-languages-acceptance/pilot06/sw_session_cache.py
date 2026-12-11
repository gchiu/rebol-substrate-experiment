#!/usr/bin/env python3
"""Reproducer for P06-B1: the service worker caches /api/session and /api/sync.

usage: sw_session_cache.py WORK   (WORK from live_acceptance.py; same environment)
Re-enables the quarantined disposable account, signs in once in a fresh browser,
lists API responses held in Cache Storage and whether each was answered by the
service worker, then quarantines the account again (which revokes its sessions).
Expected on a correct build: no cached /api/ entries and a signed-in status.
"""
import sys, json, urllib.parse
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "lib"))
import gl
from playwright.sync_api import sync_playwright
W=sys.argv[1]; user,pw=list(json.load(open(W+"/disposable.json")).items())[0]  # written by live_acceptance.py
m=lambda a: gl.req("POST","/api/teacher/manage?"+urllib.parse.urlencode({"username":user,"action":a}),"",gl.FORM,auth=gl.TEACHER)[0]
print("enable",m("enable"))
with sync_playwright() as p:
    br=p.chromium.launch(); ctx=br.new_context(viewport={"width":1280,"height":900}); pg=ctx.new_page()
    ev=[]
    def onresp(r):
        if "/api/" in r.url:
            sc=r.headers.get("set-cookie","")
            body=""
            try:
                if "/api/session" in r.url: body=r.text()[:60] if "null" in r.text() else "student present"
            except Exception: pass
            ev.append((r.request.method, r.url.split(gl.HOST)[-1][:50], r.status, "sw" if r.from_service_worker else "net", "sent-cookie" if "cookie" in r.request.all_headers() else "NO-cookie", body))
    pg.on("response", onresp)
    pg.on("framenavigated", lambda f: ev.append(("nav", f.url[:60])) if f == pg.main_frame else None)
    pg.goto(gl.BASE + "/student/", wait_until="networkidle"); pg.wait_for_timeout(2000)
    pg.fill("input[placeholder=Username]", user); pg.fill("input[placeholder=Password]", pw)
    pg.locator("button", has_text="Sign in").first.click()
    pg.wait_for_timeout(10000)
    print("sw:", pg.evaluate("navigator.serviceWorker && navigator.serviceWorker.controller ? navigator.serviceWorker.controller.scriptURL : 'none'"))
    print("cached api entries:", pg.evaluate("(async()=>{const o=[];for(const n of await caches.keys()){const c=await caches.open(n);for(const r of await c.keys()){if(r.url.includes('/api/'))o.push(n+' '+r.url.split(location.host)[1]);}}return o;})()"))
    print("cookies:", [(c["name"], c["domain"], c["path"], c["secure"], c["sameSite"]) for c in ctx.cookies()])
    print("status:", pg.evaluate("window.Cloud ? Cloud.status() : 'no Cloud'"))
    for e in ev: print(e)
    br.close()
print("disable",m("disable"))
