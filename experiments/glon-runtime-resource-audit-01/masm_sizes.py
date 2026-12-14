"""Static per-definition masm code-size estimate, following r0_s1_runtime.c raw_size()."""
import re, sys
TWO={"NONE","ADD","SUB","MUL","DIV","MOD","EQ","NE","LT","GT","LE","GE","PRINT","ALLOC"}
def strip(s):
    out=[];i=0;ins=False
    while i<len(s):
        c=s[i]
        if c=='"': ins=not ins
        if not ins and s.startswith(';;',i):
            while i<len(s) and s[i]!='\n': i+=1
            continue
        out.append(c);i+=1
    return ''.join(out)
def size(body):
    toks=[t for t in re.split(r'\s+',body) if t]
    n=0;i=0
    while i<len(toks):
        t=toks[i]
        if t.endswith(':') or t=='none' or t[0] in ":'": i+=1; continue
        if t in("LIT","INT","ARITY","HOST"): n+=2; i+=2; continue
        if t=="ZBRANCH": n+=2;i+=2;continue
        if t=="BRANCH": n+=5;i+=2;continue
        if t=="CALL": n+=21;i+=2;continue
        if t in("DUP","DROP","@","!"): n+=1
        elif t=="EXIT": n+=17
        elif t in(">R","R>"): n+=14
        elif t in TWO: n+=2
        i+=1
    return n
tot={}
for path in sys.argv[1:]:
    s=strip(open(path).read())
    for m in re.finditer(r'([^\s\[\]]+):\s+(?:masm\s+\d+|raw(?:\s+\d+)?)\s*\[',s):
        j=m.end();d=1
        while d: 
            d+= {'[':1,']':-1}.get(s[j],0); j+=1
        sz=size(s[m.end():j-1])
        tot[path]=tot.get(path,0)+sz
        print(f"{sz:6d} {path} {m.group(1)}")
for p,v in tot.items(): print(f"TOTAL {v:6d} {p}")
