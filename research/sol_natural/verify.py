"""Offline verification without rerunning either foreign engine."""
from audit import *
from check import choose


def verify(split):
    counts=Counter()
    for a in panel(split):
        o=entry(a)
        name=HERE/'data'/f"{split}{a['source_index']:02}"
        r=json.load(gzip.open(name.with_suffix('.json.gz')))
        assert r['e']==a['entry'] and r['id']==a['case_id']
        prev={}
        prefix={}
        for j,(table,label) in enumerate(zip(('free_table','one_table','two_table'),('free','first','two'))):
            if table not in r:
                assert j and r['free']['U']==0
                break
            if j==1:
                prefix['']=r['root']['action']
            if j==2:
                prefix.update({c:t['action'] for c,t in r['second'].items()})
            cur=r[table]
            assert set(cur)==set(support(o))
            for s,v in cur.items():
                if v.get('reason')=='parent':
                    assert prev[s]['status']==v['status']=='UNSAT'
                    continue
                state=o
                acts=[]
                for k in range(j):
                    acts.append(prefix[s[:k]])
                    state=advance(state,acts[-1],s[k])
                if 'query' in v:
                    q=request(s,state['board_bottom_up'],state['hold'],state['current_and_next_five']+s[j:])
                    assert q==v['query']
                    c=v['cert']
                    assert v['status']==c['status']
                    path=validate(q,c)
                    counts[c['status']]+=1
                    if path:
                        assert v['path']==acts+path
                    elif c['status']=='UNSAT':
                        assert c['lb_cert']>len(q['queue']) and not (c['ceiling_touched'] or c['bfs_overflow'])
                    else:
                        assert c['status']=='UNKNOWN'
                        counts[(q['garbage_rows'],q['k_window'],c['cap_h'],c['unknown_reason'])]+=1
                else:
                    assert v['reason']=='same state' and v['path']==acts+prev[s]['path'][j:]
                    assert replay(o,compile_tree([s],{s:v['path']}),s)['success']
            assert policy(o,cur,prefix,r['e']['unspawned_garbage'])==r[label]
            prev=cur
    print(split,counts)


if __name__=='__main__':
    assert choose({},'I',1)==['HD']
    try:
        compile_tree(['IJ','IL'],{'IJ':[['HD'],['HD']],'IL':[['HD'],['Left','HD']]})
    except AssertionError as e:
        assert str(e)=='anticipative branch'
    else:
        raise ValueError('accepted second action dependent on second reveal')
    for split in ('dev','val'):
        verify(split)
    x=json.loads(Path('data/dev04.audit.json').read_text())
    assert x.pop('compat')['U']==4 and len(x)==41 and all(v['status']=='UNSAT' for v in x.values())
    v=json.loads(Path('data/val11.audit.json').read_text())
    assert len(v)==17 and all(z['status']=='UNSAT' for z in v.values())
    for split,case,stages in [('dev','dev04',{'score':3}),('val','val11',{'score':2,'shortlist':5})]:
        d=json.loads(Path(split+'.json').read_text())
        assert Counter(t['stage'] for t in d[case])==stages
        assert all(t['hits']==[t['samples'],0] for t in d[case] if t['stage']=='score')
    print('CPU',time.process_time())
