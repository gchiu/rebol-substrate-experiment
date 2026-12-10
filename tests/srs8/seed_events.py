import sqlite3,sys
def fnv1a(text,seed):
 h=seed & 0xffffffff
 for ch in text:
  h=((h ^ ord(ch))*16777619)&0xffffffff
 return '%08x'%h
def srs_hash(k): return fnv1a(k,2166136261)+fnv1a(k,3339675911)
def seed(db,user,items,events):
 c=sqlite3.connect(db); c.execute('pragma journal_mode=wal')
 sid=c.execute('select id from students where username=?',(user,)).fetchone()[0]
 c.execute('delete from student_lessons where student_id=?',(sid,))
 per=(events+items-1)//items
 for j in range(items):
  key='cantonese-foundations:expr:bench-%03d-%s'%(j,'k'*40)
  h=srs_hash(key)
  st={'items':{key:{'recall':{'interval':1,'ease100':250,'reps':1,'due':200,'lapses':0}}},'history':[]}
  c.execute('insert or replace into student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at) values(?,?,?,?,?,?,?,?,?)',(sid,'cantonese-foundations','__srs_'+h,0,0,0,1,__import__('json').dumps(st),1))
  evs=[]
  for i in range(per):
   if j*per+i>=events: break
   evs.append({'id':'bench-%03d-%05d'%(j,i),'ts':100+i,'itemKey':key,'modality':'recall','rating':2,'interval':1,'due':200+i})
  for ci in range(0,len(evs),40):
   state={'items':{},'history':evs[ci:ci+40]}
   c.execute('insert or replace into student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at) values(?,?,?,?,?,?,?,?,?)',(sid,'cantonese-foundations','__srs_h_'+h+'_'+str(ci//40),0,0,0,1,__import__('json').dumps(state),1))
 c.commit(); print(c.execute('select count(*) from student_lessons where student_id=?',(sid,)).fetchone()[0]); c.close()
if __name__=='__main__': seed(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
