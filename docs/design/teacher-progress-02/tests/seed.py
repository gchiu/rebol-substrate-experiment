"""Seeds a candidate with 5 active and 232 archived synthetic accounts, like live.
usage: seed.py   (environment: see tpcfg.py). Writes the active students'
random passwords to $TP_STUDENTS (mode 0600)."""
import sys,ssl,json,base64,secrets,urllib.request,urllib.parse,time,os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tpcfg
auth="Basic "+base64.b64encode(("%s:%s"%tpcfg.TEACHER).encode()).decode()
ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
B=tpcfg.BASE
def call(method,path,form=None):
    data=urllib.parse.urlencode(form).encode() if form is not None else None
    r=urllib.request.Request(B+path,data=data,method=method,headers={"Authorization":auth,"Origin":B})
    try:
        with urllib.request.urlopen(r,context=ctx,timeout=60) as x: return x.status,json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code,e.read()[:200]
s,h=call("POST","/api/teacher/hash",{"password":"probe-password-1"}); print("hash probe",s,str(h)[:80]); sys.stdout.flush()
if s!=200: sys.exit(1)
creds={}
def create(u,d,p):
    s,h=call("POST","/api/teacher/hash",{"password":p}); assert s==200,(s,h)
    q=urllib.parse.urlencode({"username":u,"display_name":d})
    s,r=call("POST","/api/teacher/students?"+q,{"salt":h["salt"],"hash":h["hash"]}); assert s==201,(u,s,r)
for i in range(1,6):
    u="cand%02d"%i; p=secrets.token_urlsafe(12); creds[u]=p; create(u,"Candidate Student %d"%i,p)
os.umask(0o077); json.dump(creds,open(tpcfg.env("TP_STUDENTS"),"w"))
s,h=call("POST","/api/teacher/hash",{"password":secrets.token_urlsafe(12)})
t=time.time()
for i in range(1,233):
    u="arch%03d"%i
    q=urllib.parse.urlencode({"username":u,"display_name":"Archived test %d"%i})
    s,r=call("POST","/api/teacher/students?"+q,{"salt":h["salt"],"hash":h["hash"]}); assert s==201,(u,s,r)
    s,r=call("POST","/api/teacher/manage?"+urllib.parse.urlencode({"username":u,"action":"disable"}),{}); assert s==200,(u,s,r)
print("seeded archived in %.0fs"%(time.time()-t))
s,d=call("GET","/api/teacher/students"); print("default list", s, d["filter"], d["total"], d["active"], len(d["students"]))
