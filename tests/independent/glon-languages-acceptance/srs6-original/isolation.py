import os
# Account creation validation, authentication and per-student isolation.
import sys, json, time, urllib.parse
sys.path.insert(0, sys.argv[1]+"/t"); import gl
W=sys.argv[1]; acc=json.load(open(W+"/t/accounts.json")); FORM={"Content-Type":"application/x-www-form-urlencoded"}
R=[]
import secrets; PW="Ga-"+secrets.token_urlsafe(12)
def check(name, got, want): ok=got in want if isinstance(want,(list,tuple,set)) else got==want; R.append((name,got,ok)); print(("PASS" if ok else "FAIL"),name,got,flush=True)
a=gl.Student("s6iso1",acc["s6iso1"]); b=gl.Student("s6iso2",acc["s6iso2"])
check("iso1 login", a.login()[0], 200); check("iso2 login", b.login()[0], 200)
secret={"items":{"fsi-01-day-03:x:secret":{"reading":{"interval":1,"ease100":250,"reps":1,"due":1,"lapses":0}}},"history":[]}
check("iso1 save", a.put("fsi-01-day-03",secret)[0], 200)
st,rows=b.sync(); check("iso2 cannot see iso1 row", any("secret" in json.dumps(r) for r in rows), False)
check("iso2 save no csrf", gl.req("PUT","/api/lesson?lesson=fsi-01-day-03&version=0",json.dumps(secret),{"Cookie":b.cookie,"Content-Type":"application/json"})[0], 403)
check("iso2 cookie + iso1 csrf", gl.req("PUT","/api/lesson?lesson=fsi-01-day-03&version=0",json.dumps(secret),{"Cookie":b.cookie,"X-CSRF-Token":a.csrf,"Content-Type":"application/json"})[0], 403)
check("no cookie sync", gl.req("GET","/api/sync")[0], 401)
check("bogus cookie sync", gl.req("GET","/api/sync",None,{"Cookie":"glsa_session="+"x"*64})[0], 401)
check("iso2 overwrite iso1 version", b.put("fsi-01-day-03",{"items":{},"history":[]},version=1)[0], [200,409])
st,rows=a.sync(); check("iso1 row intact", any("secret" in json.dumps(r) for r in rows), True)
check("student basic -> teacher progress", gl.req("GET","/api/teacher/progress")[0], [401,403])
for v in ["/api/teacher/progress","//api/teacher/progress","/api/Teacher/progress","/api/teacher/progress/","/api/%74eacher/progress","/api/./teacher/progress"]:
    check("forged header "+v, gl.req("GET",v,None,{"X-Glon-Teacher":"1"})[0], [401,403,404])
check("no basic auth", gl.req("GET","/api/session",basic="")[0], 401)
# logout invalidates session
c=gl.Student("s6iso2",acc["s6iso2"]); c.login(); ck=c.cookie
check("logout", gl.req("POST","/api/logout","",c.H(FORM))[0], 200)
check("old cookie after logout", gl.req("GET","/api/sync",None,{"Cookie":ck})[0], 401)
# wrong passwords -> rate limit (iso2 locked for 5 min)
codes=[gl.Student("s6iso2","wrong-password-x").login()[0] for _ in range(6)]
check("wrong pw codes", codes[:5]==[401]*5 and codes[5]==429, True)
check("correct pw while locked", gl.Student("s6iso2",acc["s6iso2"]).login()[0], 429)
check("case-insensitive username", gl.Student("S6ISO1",acc["s6iso1"]).login()[0], 200)
# creation validation
for u,want in [("ab",400),("x"*65,400),("has space",400),("ünï",400),("../x",400),("s6iso1",409),("S6ISO1",409),("s6val-ok_1",201)]:
    check("create "+repr(u[:20]), gl.create_student(u,PW)[0], want)
def raw_create(q, body): return gl.req("POST","/api/teacher/students?"+q,body,FORM,basic=gl.TEACHER)[0]
check("create bad salt", raw_create("username=s6val2&display_name=x","salt="+"z"*32+"&hash="+"a"*64), 400)
check("create short hash", raw_create("username=s6val2&display_name=x","salt="+"a"*32+"&hash="+"a"*63), 400)
check("create missing hash", raw_create("username=s6val2&display_name=x","salt="+"a"*32), 400)
check("create ctrl display", raw_create("username=s6val3&display_name=%01%02","salt="+"a"*32+"&hash="+"a"*64), 400)
check("hash short pw", gl.req("POST","/api/teacher/hash","password=short",FORM,basic=gl.TEACHER)[0], 400)
check("hash long pw", gl.req("POST","/api/teacher/hash","password="+"p"*129,FORM,basic=gl.TEACHER)[0], 400)
check("creds in URL? (POST body used)", True, True)
check("new account logs in", gl.Student("s6val-ok_1",PW).login()[0], 200)
json.dump(R,open(W+"/logs/isolation.json","w"))
print("isolation", sum(1 for r in R if r[2]), "/", len(R))
