#!/usr/bin/env python3
"""pause.py BUILD WORK -- how long other tasks wait for a long compiled call, by two ways to bound it (README.md).  An experiment: the compiled code of
primes.glon is changed by hand here, so that its loop gives way every so many rounds.  BUILD as for latency.py."""
import sys,re,subprocess,os
R=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+'/../../..'); H=R+'/experiments/glon-to-masm'; sys.path.insert(0,H)
B,W=map(os.path.abspath,sys.argv[1:3]); os.makedirs(W,exist_ok=True); os.chdir(W)
src=open(H+'/latency.py').read(); ns={'__file__':H+'/latency.py','__name__':'l'}; exec(src[:src.rindex('main()')],ns)
TASK=R+'/modules/task.glon'; G=ns['build'](B,W)
subprocess.run([sys.executable,H+'/reference.py',H+'/programs/primes.glon','pr.masm'],check=True,stdout=subprocess.DEVNULL)
t=open('pr.masm').read()
i=t.index('F2:'); a,b=t[:i],t[i:]; assert b.count('BRANCH L9\n')==1
b=b.replace('BRANCH L9\n','BRANCH L20\n',1).replace('L8: LIT 0 @ LIT REG_IP !\n','''L8: LIT 0 @ LIT REG_IP !
L20: LIT 0 @ LIT 1 SUB DUP LIT 0 ! ZBRANCH L21 BRANCH L9
L21: LIT KKK LIT 0 ! LIT REG_RP @ LIT 16 MUL %s LIT 16 MUL
LIT REG_RP @ LIT 1 SUB LIT REG_RP ! LIT 0 LIT REG_RP @ ! LIT 0 LIT REG_IP !
DROP DROP LIT 16 DIV %s LIT 16 DIV LIT REG_RP ! BRANCH L9
'''%('LIT 0 @ '*6,'LIT 0 ! '*6),1)
t=a+b; e=t.index("do [\ng2m/check 'prime?")
regs=' '.join('%d %d'%(240+3*k,5+k) for k in range(6))+' '+' '.join('%d %d'%(289+3*k,10-k) for k in range(6))
t=t[:e]+'''do [
pr.count: g2m/table 2
g2m/address :prime?.1 + 1 g2m/at pr.count [ 210 0 218 0 230 0 ]
g2m/put-number + 1 g2m/at pr.count KKK
g2m/address :prime?.1 + 1 g2m/at primes.entry [ %s ]
g2m/address :prime?.1 g2m/code :prime?.1 [ 272 282 ]
g2m/address :prime?.1 g2m/code :yield [ 278 0 ]
]
'''%regs+t[e:]
P=H+'/programs/primes.glon'; S=[H+'/support.glon',H+'/link.glon']
def w(n,x): open(n,'w').write(x); return n
TK=424242
def go(body): return "[ g-tick: masm 0 [ LIT %d PRINT ARITY 0 EXIT ] g-on: 1 r: 0\nspawn [ loop/while [ g-on ] [ g-tick yield ] ] spawn [ yield %s g-on: 0 ] run-tasks print r none ]\n"%(TK,body)
def one(who,files,g):
    p=subprocess.run([G[who],TASK,*files,g],capture_output=True,text=True); k=[tuple(map(int,x)) for x in re.findall(r'^tick (\d+) (\d+)$',p.stderr,re.M)]
    j=0 if who=='count' else 1; gaps=[y[j]-x[j] for x,y in zip(k[1:],k[2:])]; assert gaps,p.stderr[-300:]
    return max(gaps),k[-1][j]-k[1][j],[l for l in p.stdout.split('\n') if l.strip().isdigit()][-1:]
rows=[('compiled, one call',[P,*S,'pr.masm'],"set 'r primes 1500 yield")]
for n in (1,10,50): rows.append(('a: evaluated loop, slices of %d'%n,[w('sl%d.glon'%n,open(P).read().rstrip()[:-1]+"slice: func [ from to ] [ count: 0 loop/range 'n from to [ count: + count prime? n ] count ]\n]\n"),*S,'sl.masm'],"k: 2 loop/while [ < k 1500 ] [ to: + k %d set 'r + r slice k either < to 1500 [ to ] [ 1500 ] k: to yield ]"%n))
subprocess.run([sys.executable,H+'/reference.py','sl10.glon','sl.masm'],check=True,stdout=subprocess.DEVNULL)
for n in (1,10,50,1000000): rows.append(('b: compiled code yields every %d'%n,[P,*S,w('p%d.masm'%n,t.replace('KKK',str(n)))],"set 'r primes 1500 yield"))
if __name__=='__main__':
    rows.insert(0,('evaluated, one call',[P],"set 'r primes 1500 yield"))
    print('| how | longest wait, instructions | all of it, instructions | longest wait, fast S1 | answer |')
    for name,f,body in rows:
        g=w('go.glon',go(body)); c=one('count',f,g); m=min(one('fast',f,g)[0] for _ in range(4)) if 'evaluated, one' not in name else one('fast',f,g)[0]
        print('| %s | %s | %s | %.3f ms | %s |'%(name,format(c[0],','),format(c[1],','),m/1e6,c[2]),flush=True)
    # two tasks in the same compiled function at once, and a third that makes garbage
    for n in (1,7):
        g=w('two.glon',"[ a: 0 b: 0 junk: none spawn [ set 'a primes 700 ] spawn [ set 'b primes 1100 ] spawn [ loop/repeat 300 [ set 'junk reduce [ 1 reduce [ func [ q ] [ q ] ] ] yield ] ] gc run-tasks print a print b tasks/error ]"); gc=w('gc.glon','[ gc: masm 0 [ CALL collect ARITY 0 EXIT ] none ]')
        g2=w('two2.glon',open('two.glon').read().replace('yield ] ] gc','gc yield ] ] gc'))
        for lab,files in ('evaluated',[P]),('b, every %d'%n,[P,*S,w('p%d.masm'%n,t.replace('KKK',str(n)))]):
            p=subprocess.run([G['fast'],TASK,gc,*files,g2],capture_output=True,text=True); print(lab,p.stdout.split()[-6:],p.stderr[-200:])
