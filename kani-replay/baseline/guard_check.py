#!/usr/bin/env python3
"""Small guard synthesis benchmark. Reference domain is fixed before grammar selection."""
from itertools import product
import json, pathlib

def run(name,X,A,D,K,features):
    results=[]
    for label,f in features:
        cells={}
        for x in X:cells.setdefault(f(x),set()).add(x)
        need={x for x in K if not A(x)}
        required=[s for s in cells.values() if s&need]
        expansion=set().union(*required) if required else set()
        forbidden={x for x in expansion if not D(x)}
        # Brute force all cell unions, independently of the constructive formula.
        admiss=[]; cs=list(cells.values())
        for bits in product([False,True],repeat=len(cs)):
            g=set().union(*(s for b,s in zip(bits,cs) if b))
            if need<=g and all(D(x) for x in g):admiss.append(g)
        mins=[g for g in admiss if not any(h<g for h in admiss)]
        assert mins==([expansion] if not forbidden else [])
        results.append(dict(case=name,grammar=label,cells=len(cs),guards_tested=2**len(cs),admissible=len(admiss),least_guard_size=len(expansion) if not forbidden else None,least_new_admissions=sum(not A(x) for x in expansion) if not forbidden else None,conflict_examples=sorted(forbidden)[:2]))
    return results
X=[(x,m) for m in [1,2,4,8,16,32,64,128,256] for x in range(m)]
A=lambda s:s[0]%2==1
D=lambda s:any((s[0]*y)%s[1]==1%s[1] for y in range(s[1]))
r=run('622',X,A,D,[(0,1)],[('constant',lambda s:0),('parity',lambda s:s[0]%2),('modulus-one',lambda s:s[1]==1),('parity+modulus-one',lambda s:(s[0]%2,s[1]==1))])
X=list(product([False,True],repeat=3));A=lambda s:s[1] or s[2];D=lambda s:s[0] or A(s)
r+=run('625',X,A,D,[(True,False,False)],[('constant',lambda s:0),('allocation-or-ZST',A),('zero-offset',lambda s:s[0]),('zero-offset+allocation-or-ZST',lambda s:(s[0],A(s)))])
pathlib.Path(__file__).with_name('guard_results.json').write_text(json.dumps(r,indent=2)+'\n')
for row in r:print(row)
