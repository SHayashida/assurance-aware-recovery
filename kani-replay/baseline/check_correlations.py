#!/usr/bin/env python3
"""Correlated obligations within candidate; independent candidates and input fibers."""
import itertools as it, json, pathlib
from evaluate import sub, dom, frontier, bounds

def minima(xs): return {x for x in xs if not any(y!=x and sub(y,x) for y in xs)}
def maxima(xs): return {x for x in xs if not any(y!=x and sub(x,y) for y in xs)}
def exact(fs,families):
    mins=list(map(minima,families));maxs=list(map(maxima,families));certain=set();possible=set()
    for i in range(len(fs)):
        if not any(dom(fs[j],a,fs[i],b) for j in range(len(fs)) if j!=i for a in mins[j] for b in maxs[i]):certain.add(i)
        if any(all(any(not dom(fs[j],a,fs[i],b) for a in maxs[j]) for j in range(len(fs)) if j!=i) for b in mins[i]):possible.add(i)
    return certain,possible

def iv_of(fam):
    lo=3;hi=0
    for x in fam:lo&=x;hi|=x
    return lo,hi

def join(fams,prune):
    result={0}
    for fam in fams:result=prune({x|y for x in result for y in fam})
    return result

F=[tuple(i for i in range(4) if mask&(1<<i)) for mask in range(1,16)]
# Check compositional antichain construction against enumerating all independent output choices.
fiber=0
for fams in it.product(F,repeat=3):
    actual={a|b|c for a,b,c in it.product(*fams)}
    assert join(fams,minima)==minima(actual)
    assert join(fams,maxima)==maxima(actual)
    fiber+=1
n=worlds=less_certain=extra_possible=0
for fs in it.product(range(4),repeat=3):
    for fams in it.product(F,repeat=3):
        f=[frontier(fs,ls) for ls in it.product(*fams)]
        exp=set.intersection(*f),set.union(*f)
        actual=exact(fs,fams)
        assert actual==exp
        approx=bounds(fs,[iv_of(fam) for fam in fams])
        assert approx[0]<=actual[0] and actual[1]<=approx[1]
        less_certain+=approx[0]!=actual[0];extra_possible+=approx[1]!=actual[1]
        n+=1;worlds+=len(f)
# One input, two bits; reference expects (1,1), evidence allows (0,1) or (1,0).
# Candidate 0 proves both. Candidate 1 never proves both semantically in any world.
fams=[(0,),(1,2)];fs=[1,1]
assert exact(fs,fams)==({0},{0}) and bounds(fs,[iv_of(f) for f in fams])==({0},{0,1})
result=dict(configurations=n,worlds=worlds,claims=6*n,mismatches=0,fiber_compositions=fiber,
            interval_loses_certainty_configurations=less_certain,interval_adds_possibility_configurations=extra_possible,
            counterexample={'footprints':fs,'loss_families':fams,'exact_certain':[0],'exact_possible':[0],'interval_possible':[0,1]})
pathlib.Path(__file__).with_name('correlation_results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
