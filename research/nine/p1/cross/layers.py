"""One public, finite Nine decision. Compare to independently replayed witness paths offline."""
from audit import *
import os
assert not any(k.startswith(('NINE_','P1_')) for k in os.environ)
exe=Path(sys.argv[2]).resolve()
def trial(o,targets):
    public={k:o[k] for k in ['board_bottom_up','hold','current_and_next_five','garbage','bag_mask']}
    assert not o['deadline'].strip() and 3<=o['garbage']<=6 and len(public['board_bottom_up'])<19
    s.support(o)
    env=dict(os.environ,NINE_LAYER='M',P1_TARGETS=json.dumps(targets,separators=(',',':')))
    a=subprocess.run(['prlimit','--cpu=20:20','--as=805306368:805306368','--',exe],
        env=env,input=json.dumps(public).encode(),capture_output=True)
    if a.returncode:raise RuntimeError(a.stderr[-500:])
    t=collections.defaultdict(list)
    for line in a.stderr.splitlines():
        tag,j=line.decode().split(' ',1)
        t[tag].append(json.loads(j))
    assert len(t['LAYER'])==1
    return dict(decision=json.loads(a.stdout),**t)

def fixture(name):
    if name=='A':
        e=case['entry']
        o=dict(board_bottom_up=render(e['rows'],6),hold=e['hold'],current_and_next_five=case['history'][-6:],
            garbage=6,bag_mask=e['mask'],revealed=e['draws'],deadline=' '*10)
        return o,[(p['order']+p['head'],[keys(k) for k in p['actions']]) for p in case['policies'] if p['status']=='FOUND']
    z=load(sol/f'data/{name}.json')
    pol=load(sol/'data/recovered.json') if name=='13762741001' else z.get('free',z)
    return z['entry'],[(k,v['commands']) for k,v in pol['replay'].items() if v['success']]

def analyze(name,o,paths):
    orig=trial(o,[])
    layer=orig['LAYER'][0]
    if name=='A':
        old=load(here.parent/'trace-0.json')
        assert layer==old['layer'] and orig['decision']['nodes']==old['decision']['nodes']
    targets=[]; absent=[]
    for suffix,actions in paths:
        q=o['current_and_next_five']+suffix
        r,h=o['board_bottom_up'],o['hold']
        steps=[]
        for i,path in enumerate(actions):
            r,h=s.lock(r,h,q[i],path)
            masks=bits(r)
            steps.append(dict(rows=masks+[0]*(20-len(masks)),g=sum('G' in row for row in r),held=s.BAG.index(h)))
            if not i:
                roots=[a['id'] for a in orig['ROOT'] if a['rows']==masks and a['hold']==(path[0]=='Hold')]
        assert not steps[-1]['g']
        if not roots:
            absent.append(suffix)
        for idx in roots:targets.append(dict(id=idx,queue=q,steps=steps[:-1],budget=len(q)))
    result=trial(o,targets)
    for k in orig:assert orig[k]==result[k]
    result.update(absent=absent,targets=targets)
    sampled=[]; missed=[]
    for m in result.get('MATCH',[]):
        w,idx=m['w'],m['id']
        t=next(a for a in targets if a['id']==idx and m['q'].startswith(a['queue']))
        row=next(a for a in layer['roots'] if a['id']==idx)
        sampled.append(w)
        if row['finished']>>w&1 and row['scores'][w]//1000<=t['budget']:continue
        events=[a for a in result.get('TRACE',[]) if a['w']==w and a['root']==idx]
        expanded={a['depth'] for a in events if a['stage']=='expand'}
        lost=next((k for k in range(1,len(t['steps'])+1) if k not in expanded),None)
        drop=next((a for a in events if a['depth']==lost and a['rank']>a['width']),None)
        missed.append(dict(w=w,root=idx,queue=t['queue'],first_missing=lost,cut=drop))
    ids={x['id'] for x in targets}
    summary=dict(name=name,pick=layer.get('pick'),roots=sorted(ids),absent=absent,shortlist=sorted(ids&{x['id'] for x in layer.get('roots',[])}),
        samples=len(layer.get('queues',[])),matched=len(sampled),miss=len(missed),cuts=sum(bool(a['cut']) for a in missed))
    if name=='A':assert summary['cuts']==summary['miss']==8
    print(summary,flush=True)
    (here/f'layers-{name}.json').write_text(json.dumps(dict(summary=summary,missed=missed,raw=result),separators=(',',':'))+'\n')
if __name__=='__main__':
    for name in sys.argv[3:]:analyze(name,*fixture(name))
