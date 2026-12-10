# Account creation validation, authentication and per-student isolation.
# usage: isolation.py WORK   (creates PREFIXiso1, PREFIXiso2 and PREFIXval-ok_N, PREFIX = $GLA_PREFIX or s7; writes WORK/isolation.json)
import sys, os, json, time, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib")); import gl
W=sys.argv[1]; FORM=gl.FORM
P=os.environ.get("GLA_PREFIX","s7")
acc=gl.new_accounts(W, ["iso1","iso2"], P)
I1, I2 = P+"iso1", P+"iso2"
OKNAME=P+"val-ok_"+str(int(time.time())%100000)
import secrets
PW="Ga-"+secrets.token_urlsafe(12)   # password for accounts this test creates
R=[]
def check(name, got, want): ok=got in want if isinstance(want,(list,tuple,set)) else got==want; R.append((name,got,ok)); print(("PASS" if ok else "FAIL"),name,got,flush=True)
a=gl.Student(I1,acc[I1]); b=gl.Student(I2,acc[I2])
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
check("no basic auth", gl.req("GET","/api/session",auth="")[0], 401)
# logout invalidates session
c=gl.Student(I2,acc[I2]); c.login(); ck=c.cookie
check("logout", gl.req("POST","/api/logout","",c.H(FORM))[0], 200)
check("old cookie after logout", gl.req("GET","/api/sync",None,{"Cookie":ck})[0], 401)
# wrong passwords -> rate limit (iso2 locked for 5 min)
codes=[gl.Student(I2,"wrong-password-x").login()[0] for _ in range(6)]
check("wrong pw codes", codes[:5]==[401]*5 and codes[5]==429, True)
check("correct pw while locked", gl.Student(I2,acc[I2]).login()[0], 429)
check("case-insensitive username", gl.Student(I1.upper(),acc[I1]).login()[0], 200)
# creation validation
for u,want in [("ab",400),("x"*65,400),("has space",400),("ünï",400),("../x",400),(I1,409),(I1.upper(),409),(OKNAME,201)]:
    check("create "+repr(u[:20]), gl.create_student(u,PW)[0], want)
def raw_create(q, body): return gl.req("POST","/api/teacher/students?"+q,body,FORM,auth=gl.TEACHER)[0]
check("create bad salt", raw_create("username="+P+"val2&display_name=x","salt="+"z"*32+"&hash="+"a"*64), 400)
check("create short hash", raw_create("username="+P+"val2&display_name=x","salt="+"a"*32+"&hash="+"a"*63), 400)
check("create missing hash", raw_create("username="+P+"val2&display_name=x","salt="+"a"*32), 400)
check("create ctrl display", raw_create("username="+P+"val3&display_name=%01%02","salt="+"a"*32+"&hash="+"a"*64), 400)
check("hash short pw", gl.req("POST","/api/teacher/hash","password=short",FORM,auth=gl.TEACHER)[0], 400)
check("hash long pw", gl.req("POST","/api/teacher/hash","password="+"p"*129,FORM,auth=gl.TEACHER)[0], 400)
check("new account logs in", gl.Student(OKNAME,PW).login()[0], 200)
json.dump(R,open(os.path.join(W,"isolation.json"),"w"))
print("isolation", sum(1 for r in R if r[2]), "/", len(R))
