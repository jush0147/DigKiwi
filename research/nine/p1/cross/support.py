"""Decompose finite support gaps for the two selected archived Sol cases."""
from audit import *
rows=[]; result={}
for a in load(here/'bounds.json'):
    if a['chosen_U']>=a['witness_L']:continue
    n=a['name']
    z=load(sol/f'data/{n}.json')
    o=z['entry']
    q=o['current_and_next_five']
    t=load(here/f'layers-{n}.json')['raw']['LAYER'][0]
    counts=collections.Counter(''.join(s.BAG[i] for i in w[6:8]) for w in t['queues'])
    assert set(counts)<=set(z['support'])
    allowed,_=s.upper(o,first=a['chosen'])
    result[n]=dict(sampled=counts,geometry_allowed=allowed,compatible_U=a['chosen_U'],physical={})
    r,h=s.lock(o['board_bottom_up'],o['hold'],q[0],a['chosen'])
    for event in z['support']:
        rows.append(ask(n+'-'+event,r,h,q[1:]+event))
with (here/'picked.jsonl').open('w') as f:
    for x in rows:print(json.dumps(x),file=f)
subprocess.run([bin,'--eval-jsonl',here/'picked.jsonl',here/'picked-out.jsonl','10000'],check=True)
out=list(map(json.loads,(here/'picked-out.jsonl').read_text().splitlines()))
assert len(out)==len(rows)==32
for x,c in zip(rows,out):
    assert x['case_id']==c['case_id']
    n,k=x['case_id'].split('-')
    result[n]['physical'][k]=c['status']
    if c['status']=='FOUND':
        assert k in result[n]['geometry_allowed'] and c['stacker_replay']=='PASS'
        r,h=x['board_rows_bottom_up'],x['hold']
        for cur,path in zip(x['queue'],c['witness_inputs']):
            r,h=s.lock(r,h,cur,[{'L':'Left','R':'Right','180':'Rot180','HOLD':'Hold'}.get(v,v) for v in path])
        assert all('G' not in row for row in r)
print(result)
(here/'support.json').write_text(json.dumps(result,indent=1)+'\n')
