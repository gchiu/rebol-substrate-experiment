import json, ssl, http.client, urllib.parse, time, statistics, os, base64, secrets
HOST=os.environ.get('S7_HOST','160.30.240.168'); PORT=int(os.environ.get('S7_PORT','9456')); ctx=ssl._create_unverified_context()
STU='Basic '+base64.b64encode((os.environ.get('S7_BASIC_USER','canto')+':'+os.environ.get('S7_BASIC_PASS','test')).encode()).decode()
TEA='Basic '+base64.b64encode((os.environ.get('S7_TEACHER_USER','teacher')+':'+os.environ.get('S7_TEACHER_PASS','test')).encode()).decode()
def req(path, method='GET', body=None, headers=None, auth=None):
    c=http.client.HTTPSConnection(HOST,PORT,context=ctx,timeout=30)
    h=dict(headers or {}); data=body.encode() if isinstance(body,str) else body
    if auth: h['Authorization']=auth
    if data is not None: h['Content-Length']=str(len(data))
    c.request(method,path,body=data,headers=h); r=c.getresponse(); b=r.read().decode('utf-8','replace'); hs=dict(r.getheaders()); c.close()
    return r.status,b,hs
def hash_pw(pw):
    st,b,_=req('/api/teacher/hash','POST',urllib.parse.urlencode({'password':pw}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'},TEA)
    h=json.loads(b); return h['salt'],h['hash']
def create(u,pw):
    salt,hv=hash_pw(pw)
    return req('/api/teacher/students?username='+u+'&display_name='+u,'POST',urllib.parse.urlencode({'salt':salt,'hash':hv}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'},TEA)
def login(u,pw):
    st,b,h=req('/api/login','POST',urllib.parse.urlencode({'username':u,'password':pw}),{'Content-Type':'application/x-www-form-urlencoded'})
    return st,b,h
SUF=secrets.token_hex(3)
ERR_USER='s7err-'+SUF; OK_USER='s7ok-'+SUF
ERR_PASS=os.environ.get('S7_ERR_PASS') or secrets.token_hex(8)
OK_PASS=os.environ.get('S7_OK_PASS') or secrets.token_hex(8)
out={}
out['create_err']=create(ERR_USER,ERR_PASS)[:2]
out['create_ok']=create(OK_USER,OK_PASS)[:2]
st,b,h=login(OK_USER,OK_PASS); out['login']=(st,b[:50])
cookie=h.get('Set-Cookie','').split(';')[0]; csrf=json.loads(b)['csrf']
# body limits
out['body_2k']=req('/api/login','POST','x'*2048,{'Content-Type':'application/x-www-form-urlencoded'})[:2]
out['body_20k']=req('/api/login','POST','x'*20000,{'Content-Type':'application/x-www-form-urlencoded'})[:2]
out['username_900']=req('/api/login','POST',urllib.parse.urlencode({'username':'u'*900,'password':'x'}),{'Content-Type':'application/x-www-form-urlencoded'})[:2]
# saves
state=json.dumps({'items':{},'history':[],'prefs':{},'lesson':{}})
hd={'Cookie':cookie,'Content-Type':'application/json','X-CSRF-Token':csrf}
out['save_9k']=req('/api/lesson?lesson=fsi-01-day-01&course=cantonese-foundations&started=1&completed=0&slide=1&version=0','PUT','x'*9000,hd)[:2]
out['save_ok']=req('/api/lesson?lesson=fsi-01-day-01&course=cantonese-foundations&started=1&completed=0&slide=1&version=0','PUT',state,hd)[:2]
# 1000 error-path requests
salt,hv=hash_pw(ERR_PASS); codes={}; t0=time.time()
for i in range(1000):
    if i%2==0:
        st,_,_=req('/api/teacher/students?username='+ERR_USER+'&display_name='+ERR_USER, 'POST', urllib.parse.urlencode({'salt':salt,'hash':hv}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'},TEA)
    else:
        st,_,_=req('/api/login','POST',urllib.parse.urlencode({'username':'u'*900,'password':'x'}),{'Content-Type':'application/x-www-form-urlencoded'})
    codes[st]=codes.get(st,0)+1
out['sweep']={'codes':codes,'seconds':round(time.time()-t0,1)}
st,b,_=login(OK_USER,OK_PASS); out['login_after']=(st,b[:50])
# worst case 1KB percent-encoded body timing
body='username='+('%41'*330)+'&password=x'
assert len(body)<=1024
times=[]
for _ in range(5):
    t0=time.time(); req('/api/login','POST',body,{'Content-Type':'application/x-www-form-urlencoded'}); times.append(time.time()-t0)
out['one_kb_login_s']=times
print(json.dumps(out,indent=1))
