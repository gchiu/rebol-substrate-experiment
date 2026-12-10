import json,ssl,http.client,urllib.parse,time,threading,statistics,os,secrets
PORT=9458; ctx=ssl._create_unverified_context()
def req(path,method='GET',body=None,headers=None,timeout=30):
 c=http.client.HTTPSConnection('127.0.0.1',PORT,context=ctx,timeout=timeout); h=dict(headers or {}); data=body.encode() if isinstance(body,str) else body
 if data is not None: h['Content-Length']=str(len(data))
 c.request(method,path,body=data,headers=h); r=c.getresponse(); b=r.read().decode('utf-8','replace'); hs=dict(r.getheaders()); c.close(); return r.status,b,hs
PW=os.environ.get('S7_PROBE_PASS') or secrets.token_hex(8); U='s7conc-'+secrets.token_hex(3)
st,b,_=req('/api/teacher/hash','POST',urllib.parse.urlencode({'password':PW}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'}); h=json.loads(b)
req('/api/teacher/students?username='+U+'&display_name='+U,'POST',urllib.parse.urlencode({'salt':h['salt'],'hash':h['hash']}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'})
st,b,hs=req('/api/login','POST',urllib.parse.urlencode({'username':U,'password':PW}),{'Content-Type':'application/x-www-form-urlencoded'})
cookie=hs.get('Set-Cookie','').split(';')[0]
slow='username='+('%41'*330)+'&password=x'
probe=[]; stop=False
def prober():
 while not stop:
  t=time.time(); req('/api/session','GET',None,{'Cookie':cookie}); probe.append(time.time()-t); time.sleep(0.05)
th=threading.Thread(target=prober); th.start()
mt=[]
for _ in range(5):
 t=time.time(); req('/api/login','POST',slow,{'Content-Type':'application/x-www-form-urlencoded'}); mt.append(time.time()-t)
stop=True; th.join()
print(json.dumps({'malformed_s':[round(x,3) for x in mt],'probe_n':len(probe),'probe_p50':round(statistics.median(probe),3),'probe_max':round(max(probe),3)},indent=1))
