# tests/config/block-parse/gen.py -- GPK-2 BP1: random block-parse cases.
# gen.py SEED N prints N cases, two lines each: parse-seq (the position
# reached, or -1) from a start of 0-2, and parse (1 or 0).  Rules nest
# alt, opt, some and any up to three deep, with skip, literals and empty
# sub-rules (zero-width matches); inputs are 0-5 values.
import random, sys
random.seed(int(sys.argv[1])); n=int(sys.argv[2])
atoms=['1','2','x']
def rule(d):
    out=[]
    for _ in range(random.randint(0,3)):
        k=random.random()
        if d<3 and k<0.12: out+=['alt',sub(d),sub(d)]
        elif d<3 and k<0.22: out+=['opt',sub(d)]
        elif d<3 and k<0.32: out+=['some',sub(d)]
        elif d<3 and k<0.42: out+=['any',sub(d)]
        elif k<0.5: out.append('skip')
        else: out.append(random.choice(atoms))
    return out
def sub(d): return '[ '+' '.join(rule(d+1))+' ]'
for i in range(n):
    inp=' '.join(random.choice(atoms) for _ in range(random.randint(0,5)))
    r=' '.join(rule(0)); ip=random.randint(0,2)
    print(f'print parse-seq [ {inp} ] {ip} [ {r} ] 0')
    print(f'print parse [ {inp} ] [ {r} ]')
