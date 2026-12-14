"""Aggregate only checked positive and negative cases. Do not extrapolate to refill."""
from collections import defaultdict
from exchange import *

from check import replay,upper


def best(routes,offset):
    # Equal-mass mutually exclusive events. Optimize within these paths only.
    def visit(group,i):
        if not group:
            return {}
        if all(len(v)==i for v in group.values()):
            return group
        observations=defaultdict(lambda:defaultdict(dict))
        for s,v in group.items():
            observations[s[:offset+i]][tuple(v[i])][s]=v
        result={}
        for options in observations.values():
            result.update(max((visit(g,i+1) for g in options.values()),key=len))
        return result
    return visit(routes,0)


def validate(req,cert):
    assert cert['schema']=='digkiwi.p1.cert.v1' and req['case_id']==cert['case_id']
    assert cert['g_vis']==req['garbage_rows'] and cert['k_window']==req['k_window']
    if cert['status']!='FOUND':
        return None
    assert cert['stacker_replay']=='PASS'
    mapping={'HOLD':'Hold','L':'Left','R':'Right','180':'Rot180'}
    path=[[mapping.get(k,k) for k in step] for step in cert['witness_inputs']]
    assert len(path)==cert['u_exact']<=len(req['queue'])
    rows,h=req['board_rows_bottom_up'],req['hold']
    for i,a in enumerate(path):
        assert any('G' in s for s in rows)
        rows,h=lock(rows,h,req['queue'][i],a)
    assert not any('G' in s for s in rows)
    return path


def main():
    ast=json.loads((D/'astra.json').read_text())['events']
    neg={v['case_id']:v for v in map(json.loads,(D/'negative.jsonl').read_text().splitlines())}
    routes=defaultdict(dict)
    groups=defaultdict(list)
    positive=set()
    negative=set()
    for req,cert in zip(map(json.loads,(D/'requests.jsonl').read_text().splitlines()),
                        map(json.loads,(D/'neon.jsonl').read_text().splitlines()),strict=True):
        path=validate(req,cert)
        name=req['case_id']
        group,s=name.rsplit('-',1)
        assert s not in groups[group]
        groups[group].append(s)
        if path:
            routes[group][s]=path
            positive.add(name)
        elif cert['status']=='UNSAT':
            assert not cert['ceiling_touched'] and not cert['bfs_overflow']
            assert cert['lb_cert']>req['k_window'] and neg[name]['status']=='UNSAT'
            negative.add(name)
        if name in ast:
            assert ast[name]['status']==cert['status']
    assert set(neg)==negative
    summary={}
    for group,events in groups.items():
        family,side=group.split('-')
        offset=0 if group=='13718432007-challenge' else 1
        if family=='A':
            assert set(events)=={a+b for a in ['IS','SI'] for b in BAG}
            leaf={s for s in events if ast[group+'-'+s]['residual']=='finish'}
        else:
            def get(s):
                return json.loads((HERE.parent/'sol_p1/data'/(s+'.json')).read_text())
            c=get(family)
            o=c['entry']
            pol=c['forced'] if side=='fixed' else c.get('free') or get('recovered')
            assert set(c['support'])==set(events)
            leaf=set()
            for s in events:
                v=replay(o,pol['nodes'],s)
                assert v==pol['replay'][s]
                if offset:
                    assert v['commands'][0]==(c['original'] if side=='fixed' else pol['nodes'][''])
                if v['success']:
                    leaf.add(s)
        assert leaf==set(routes[group])
        stored=best(routes[group],offset)
        summary[group]=dict(n=len(events),policy_L=len(leaf),
            U=sum(group+'-'+s not in negative for s in events),
            neon_witness_subset=len(stored),kept=list(stored),omitted=sorted(leaf-set(stored)))
    # Unrestricted first move: only one geometric root can exceed 13.
    c=get('13762741001')
    value,_,roots=upper(c['entry'],compatible=True)
    strong=[x for x in roots if x['successes']>13]
    assert value==14 and len(strong)==1
    o=c['entry']
    rows,h=lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],get('recovered')['nodes'][''])
    assert len(rows)>=len(o['board_bottom_up']) and h=='I' and strong[0]['piece']=='J'
    before=sum(x<<(10*i) for i,x in enumerate(bits(o['board_bottom_up'])))
    after=sum(x<<(10*i) for i,x in enumerate(bits(rows)))
    assert before|int(strong[0]['placed'])==after
    dump('bounds.json',summary)
    print(summary)


if __name__=='__main__':
    main()
