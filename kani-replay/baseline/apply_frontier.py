#!/usr/bin/env python3
"""Evaluate reuse of raw local minima on the PR-derived variant pools.
Atomic edit IDs distinguish alternative replacements at the same site; q groups by site.
"""
import json, pathlib
root=pathlib.Path(__file__).parent
rows=json.loads((root/'results.json').read_text())['cases']
acts={
 'Kani-622':{'original':[], 'bypass-pre':['disable-pre'], 'delete-pre':['delete-pre'], 'guard-only':['guard-pre'], 'PR-guard-and-post':['guard-pre','fix-post'], 'PR-plus-modeled-post-check':['guard-pre','fix-post','enable-post'], 'blanket-plus-modeled-post-check':['delete-pre','fix-post','enable-post']},
 'Kani-625':{'original':[], 'bypass-contracts':['disable-contracts'], 'delete-both':['delete-pre','delete-post'], 'guard-pre-only':['guard-pre'], 'PR-guard-both':['guard-pre','guard-post'], 'guard-post-only':['guard-post']},
 'Kani-627':{'original':[], 'bypass-post':['disable-post'], 'delete-post':['delete-post'], 'restrict-input':['restrict-pre'], 'PR-read-metadata':['fix-post']}}
def site(a):
    return 'configuration' if a.startswith(('disable','enable')) else ('precondition' if a.endswith('pre') else 'postcondition')
fields=['missing_domain','extra_domain','undefined_post','empty_post','weak_post']
def losses(r,policy):
    z={k for k in fields if r[k]}
    if policy=='spec+evidence':
        if not r['pre_checked']:z.add('pre-unchecked')
        if not r['post_checked']:z.add('post-unchecked')
    return z
def front(items):
    return [r for r in items if not any(s['footprint']<=r['footprint'] and s['losses']<=r['losses'] and (s['footprint']<r['footprint'] or s['losses']<r['losses']) for s in items)]
res=[]
for case in acts:
    pool=[dict(r,actions=set(acts[case][r['variant']]),footprint={site(a) for a in acts[case][r['variant']]}) for r in rows if r['case']==case and r['local_pass']]
    raw=[r for r in pool if not any(s['actions']<r['actions'] for s in pool)]
    for policy in ['spec','spec+evidence']:
        for r in pool:r['losses']=losses(r,policy)
        f=front(pool); m=front(raw)
        res.append(dict(case=case,policy=policy,passing=len(pool),raw_minimal=[r['variant'] for r in raw],raw_frontier=[r['variant'] for r in m],full_frontier=[r['variant'] for r in f],missed_frontier=[r['variant'] for r in f if r not in raw],raw_zero_loss=[r['variant'] for r in raw if not r['losses']],full_zero_loss=[r['variant'] for r in pool if not r['losses']],labels=[dict(variant=r['variant'],actions=sorted(r['actions']),footprint=sorted(r['footprint']),losses=sorted(r['losses'])) for r in pool]))
(root/'application_frontier.json').write_text(json.dumps(res,indent=2)+'\n')
for r in res:print(r['case'],r['policy'],'missed:',r['missed_frontier'],'zero-loss raw/full:',len(r['raw_zero_loss']),len(r['full_zero_loss']))
