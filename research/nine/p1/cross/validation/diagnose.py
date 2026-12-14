"""Attribute only certified event losses, independent of the optional extra-slot intervention."""
from report import *
def stats(layer,root):
    row=next((x for x in layer['roots'] if x['id']==root),None)
    if row is None:return None
    scores=row['scores']
    mean=sum(scores)//len(scores)
    n=(len(scores)+2)//3
    tail=sum(sorted(scores)[-n:])//n
    combined=(7*mean+3*tail)//10
    assert [root,combined] in layer['rank']
    return dict(mean=mean,tail=tail,score=combined,successes=[j for j,x in enumerate(scores) if row['finished']>>j&1 and x<8000])
def analyze(r):
    diags=[]
    for w in r['A']['success']:
        if r['verdicts'][w][1]!='UNSAT':continue
        k=w[0]
        rec=second[f"{r['id']}-{k}"]
        t=rec['result'];a=rec['input'];l=t['LAYER'][0]
        assert r['B']['nodes'][k]==t['action']
        row=dict(id=r['id'],event=w,sampled=[j for j,q in enumerate(l['queues']) if s.BAG[q[6]]==w[1]])
        for name in ('A','B'):
            p=r[name]['nodes'][k]
            masks,h=state(a,p)
            matches=[x['id'] for x in t['ROOT'] if tuple(x['rows'])==masks and x['hold']==(p[0]=='Hold')]
            assert len(matches)==1
            idx=matches[0]
            rank=next((j+1 for j,x in enumerate(t['ORDER'][0]['order']) if x[0]==idx),None)
            row[name]=dict(id=idx,rank=rank,stats=stats(l,idx))
        assert row['B']['id']==l['pick']
        alt=row['A']['stats']
        if alt is None: reason='shortlist'
        elif not row['sampled']:reason='not sampled'
        elif set(row['sampled'])&set(alt['successes']):reason='scoring'
        else:reason='search'
        row['reason']=reason
        diags.append(row)
    return diags
rows=load(out/'policies.json')
loss=[d for r in rows for d in analyze(r)]
assert Counter(d['reason'] for d in loss)=={'scoring':2,'shortlist':5}
extra=load(out/'extra.json')
alt=extra['result']['LAYER'][0]
assert alt['pick']==11 and len(stats(alt,11)['successes'])==30
assert alt['queues']==second['11-S']['result']['LAYER'][0]['queues']
assert alt['roots'][:-1]==second['11-S']['result']['LAYER'][0]['roots']
(out/'loss.json').write_text(json.dumps(loss,indent=1)+'\n')
for mode in ('dead_tail','finite_projection'):
    group=[r for r in rows if r['mode']==mode]
    print(mode,len(group),sum(x['N'] for x in group),sum(x['UA']==0 for x in group),sum(x['gap']>0 for x in group))
for st in first,seven,second,six:
    print(len(st),max(t['cpu'] for t in st.values()),max(t['rss_kib'] for t in st.values()))
