"""Check archived evidence without rebuilding Rust. Run with path to extracted fixed snapshots."""
from audit import *
import csv
neon=work/'n/research/p1_contract'
def count(a):
    return dict(collections.Counter(v['status'] for v in a))
def read(path):
    return list(map(json.loads,path.read_text().splitlines()))
old=read(neon/'phase10_postfix_certificates_200.jsonl')
with (neon/'phase10_postfix_rearchival_204.csv').open() as f:
    index=list(csv.DictReader(f))
index.sort(key=lambda x:int(x["id"]))
assert count(old)==dict(FOUND=130,UNSAT=52,UNKNOWN=18)
assert [int(a['id']) for a in index if a['status']=='MISSING']==[129,137,139,143]
assert len(index)==204
for a in old:
    assert index[int(a['case_id'].split('_')[1])]['substatus']==a['substatus']
    if a['status']=='FOUND':assert a['stacker_replay']=='PASS'
for src,dst,n in [('in','out',42),('picked','picked-out',32)]:
    a,b=[read(here/(name+'.jsonl')) for name in [src,dst]]
    assert len(a)==len(b)==n
    print(dst,count(b))
    for r,v in zip(a,b):
        assert r['case_id']==v['case_id'] and len(r['queue'])==v['k_window']
        if v['status']=='FOUND':
            assert len(v['witness_inputs'])==v['u_exact']<=v['k_window'] and v['stacker_replay']=='PASS'
        else:
            assert v['status']=='UNSAT' and v['lb_cert']>v['k_window']
            assert not v['ceiling_touched'] and not v['bfs_overflow']
for a in load(here/'bounds.json'):
    name=a['name']
    z=load(sol/f'data/{name}.json')
    o=z['entry']
    pol=load(sol/'data/recovered.json') if name=='13762741001' else z.get('free',z)
    assert sum(s.replay(o,pol['nodes'],w)['success'] for w in s.support(o))==a['witness_L']
    if name=='13762741001':
        first=s.lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],a['witness'])
        orig=load(here/f'layers-{name}.json')['raw']
        for rank,f in [(11,'control-11'),(12,'extra'),(13,'control-13')]:
            t=load(here/(f+'.json'))
            order=t['ORDER'][0]
            assert len(order['shortlist'])==10 and order['order'][11]==[42,906]
            v=t['LAYER'][0]
            assert v['queues']==orig['LAYER'][0]['queues'] and v['roots'][:-1]==orig['LAYER'][0]['roots']
            assert v['roots'][-1]['id']==order['order'][rank-1][0]
            assert v['pick']==(42 if rank==12 else 25)
            if rank==12:
                act=t['decision']['path'][1:-1].split(', ')
                assert s.lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],act)==first
                assert len(t['MATCH'])==25 and all(v['roots'][-1]['scores'][m['w']]<9000 for m in t['MATCH'])
assert load(here/'layers-A.json')['raw']['LAYER'][0]==load(here.parent/'trace-0.json')['layer']
a=load(here/'support.json')['13462831001']
assert a['physical']['OJ']=='UNSAT' and 'OJ' not in a['sampled']
print('OK')
