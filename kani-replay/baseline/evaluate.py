#!/usr/bin/env python3
"""Reduced, independently specified finite semantic models, not Kani/Dafny replay.
Python 3 standard library only. See README for boundaries and selected PRs.
"""
import itertools as it, json, math, csv, pathlib
ROOT=pathlib.Path(__file__).parent

def subs(n): return range(1<<n)
def sub(a,b): return a&b==a

def dom(f,l,g,m): return sub(f,g) and sub(l,m) and (f!=g or l!=m)
def frontier(fs,ls): return {i for i in range(len(fs)) if not any(dom(fs[j],ls[j],fs[i],ls[i]) for j in range(len(fs)) if j!=i)}
def bounds(fs,iv):
    certain=set(); possible=set()
    for i,(lo,hi) in enumerate(iv):
        if not any(dom(fs[j],iv[j][0],fs[i],hi) for j in range(len(fs)) if j!=i): certain.add(i)
        if not any(dom(fs[j],iv[j][1],fs[i],lo) for j in range(len(fs)) if j!=i): possible.add(i)
    return certain,possible

def check_frontiers():
    intervals=[(a,b) for a in subs(2) for b in subs(2) if sub(a,b)]
    values={iv:[x for x in subs(2) if sub(iv[0],x) and sub(x,iv[1])] for iv in intervals}
    n=worlds=claims=0
    for fs in it.product(subs(2),repeat=3):
        for iv in it.product(intervals,repeat=3):
            observed=[frontier(fs,ls) for ls in it.product(*(values[x] for x in iv))]
            expected=(set.intersection(*observed),set.union(*observed))
            assert bounds(fs,iv)==expected,(fs,iv,expected,bounds(fs,iv))
            n+=1;worlds+=len(observed);claims+=6
    return dict(configurations=n,worlds=worlds,claims=claims,mismatches=0)

# Each case has independently stated reference allowed domain D, output property Q,
# required client set K (all D here), and a reference output universe. The local
# proxy checks a chosen observed client set and a modeled result for each admitted
# input; bypass is represented as removing a check, not satisfying it.
# Candidate post returns None for undefined evaluation. None is not True.

def evaluate(case,states,outputs,D,Q,observed,K,variants):
    rows=[]
    for name,A,P,pre_on,post_on in variants:
        local_call=all(A(x) for x in K) if pre_on else True
        local_post=all(P(x,observed(x)) is True for x in states if A(x)) if post_on else True
        lost_domain=[x for x in states if D(x) and not A(x)]
        extra_domain=[x for x in states if A(x) and not D(x)]
        undef=[x for x in states if D(x) and A(x) and any(P(x,y) is None for y in outputs(x))]
        inconsistent=[x for x in states if D(x) and A(x) and not any(P(x,y) is True for y in outputs(x))]
        weak=[x for x in states if D(x) and A(x) and any(P(x,y) is True and not Q(x,y) for y in outputs(x))]
        ref_bad=[x for x in states if D(x) and not Q(x,observed(x))]
        # A pass of the proxy establishes the selected modeled checks only.
        structural_ok=not any((lost_domain,extra_domain,undef,inconsistent,weak))
        local=local_call and local_post
        evidence_ok=local and structural_ok and pre_on and post_on and not ref_bad
        rows.append(dict(case=case,variant=name,inputs=len(states),reference_inputs=sum(map(D,states)),local_pass=local,
          missing_domain=len(lost_domain),extra_domain=len(extra_domain),undefined_post=len(undef),empty_post=len(inconsistent),weak_post=len(weak),
          pre_checked=pre_on,post_checked=post_on,reference_spec_ok=structural_ok,reference_model_evidence_ok=evidence_ok,
          witnesses={k:v[:2] for k,v in [('missing',lost_domain),('extra',extra_domain),('undefined',undef),('empty',inconsistent),('weak',weak),('observed_reference_failure',ref_bad)]}))
    return rows

def cases():
    rows=[]
    # #622: independently compute solvability by existential modular witness, not guard.
    states=[(x,m) for m in [1,2,4,8,16,32,64,128,256] for x in range(m)]
    Y=lambda s:range(s[1]); Q=lambda s,y:(s[0]*y)%s[1]==1%s[1]
    D=lambda s: any(Q(s,y) for y in Y(s))
    observed=lambda s:next((y for y in Y(s) if Q(s,y)),0)
    old=lambda s:s[0]%2==1; guard=lambda s:s[1]==1 or old(s); yes=lambda s:True
    Pold=lambda s,y:(s[0]*y)%s[1]==1; top=lambda s,y:True
    assert all(D(s)==(math.gcd(*s)==1)==guard(s) for s in states)
    rows+=evaluate('Kani-622',states,Y,D,Q,observed,[s for s in states if D(s)], [
        ('original',old,Pold,True,False),('bypass-pre',old,Pold,False,False),
        ('delete-pre',yes,Pold,True,False),('guard-only',guard,Pold,True,False),
        ('PR-guard-and-post',guard,Q,True,False),('PR-plus-modeled-post-check',guard,Q,True,True),
        ('blanket-plus-modeled-post-check',yes,Q,True,True)])
    # #625: abstraction of allocation/offset clause, not Rust provenance.
    # z: zero offset; t: zero-sized type; a: allocation condition holds.
    states=list(it.product([False,True],repeat=3));Y=lambda s:[False,True]
    D=lambda s:s[0] or s[1] or s[2]; Q=lambda s,y:s[0] or s[1] or y
    old=lambda s:s[1] or s[2]; guard=lambda s:s[0] or old(s)
    # a=False models allocation-less, so evaluating same_allocation is undefined
    Pold=lambda s,y: True if s[1] else (y if s[2] else None)
    Pnew=lambda s,y: True if s[0] or s[1] else (y if s[2] else None)
    observed=lambda s:s[2]
    rows+=evaluate('Kani-625',states,Y,D,Q,observed,[s for s in states if D(s)],[
        ('original',old,Pold,True,True),('bypass-contracts',old,Pold,False,False),
        ('delete-both',yes,top,True,True),('guard-pre-only',guard,Pold,True,True),
        ('PR-guard-both',guard,Pnew,True,True),('guard-post-only',old,Pnew,True,True)])
    # #627: construct wide pointer with length metadata, dereference permission independent.
    states=list(it.product(range(4),[False,True]));Y=lambda s:range(4)
    D=lambda s:True; Q=lambda s,y:y==s[0]; observed=lambda s:s[0]
    Pold=lambda s,y: y==s[0] if s[1] else None
    rows+=evaluate('Kani-627',states,Y,D,Q,observed,states,[
        ('original',yes,Pold,True,True),('bypass-post',yes,Pold,True,False),
        ('delete-post',yes,top,True,True),('restrict-input',lambda s:s[1],Pold,True,True),
        ('PR-read-metadata',yes,Q,True,True)])
    # controlled caller/callee case: three composable edits. Model both local scope
    # (caller verifies under its own precondition) and frozen public nonzero domain.
    daf=[]
    for a,b,c in it.product([False,True],repeat=3):
        public=lambda s:s>0 if a else s!=0
        callee=lambda s:s!=0 if b else s>0
        local=all((c and s<0) or callee(s) for s in range(-3,4) if public(s))
        missing=[s for s in range(-3,4) if s!=0 and not public(s)]
        daf.append(dict(edits=''.join(str(int(v)) for v in (a,b,c)),local_pass=local,closed_pass=local and not missing,lost_public_inputs=missing))
    return rows,daf

if __name__=='__main__':
    rows,daf=cases(); result={'finite_interval_regression':check_frontiers(),'cases':rows,'dafny_control':daf}
    result['summary']={k:{'variants':len(rs),'local_pass':sum(r['local_pass'] for r in rs),'pass_but_reference_spec_gap':sum(r['local_pass'] and not r['reference_spec_ok'] for r in rs),'pass_but_evidence_gap':sum(r['local_pass'] and not r['reference_model_evidence_ok'] for r in rs)} for k in sorted({r['case'] for r in rows}) for rs in [[r for r in rows if r['case']==k]]}
    (ROOT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    with (ROOT/'variants.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=[k for k in rows[0] if k!='witnesses']);w.writeheader();w.writerows({k:v for k,v in r.items() if k!='witnesses'} for r in rows)
    print(json.dumps({k:result[k] for k in ['finite_interval_regression','summary','dafny_control']},indent=2))
