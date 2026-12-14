"""Build compatible policies and verify with Sol's independent checker."""
from run import *
import csv
first,seven,second,six=[read(k) for k in ('first','seven','second','six')]
assert len(first)==24
def certify(rec,expected):
    t=rec['result']
    assert rec['input']==expected
    if t['status']=='UNKNOWN':return None
    assert t['case_id']==expected['case_id'] and t['k_window']==expected['k_window']
    if t['status']=='UNSAT':
        assert t['lb_cert']>t['k_window'] and not t['ceiling_touched'] and not t['bfs_overflow']
        return None
    assert t['status']=='FOUND' and t['stacker_replay']=='PASS'
    assert len(t['witness_inputs'])==t['u_exact']<=t['k_window']
    steps=[[{'L':'Left','R':'Right','180':'Rot180','HOLD':'Hold'}.get(x,x) for x in a] for a in t['witness_inputs']]
    rows,h=expected['board_rows_bottom_up'],expected['hold']
    for c,a in zip(expected['queue'],steps):rows,h=s.lock(rows,h,c,a)
    assert all('G' not in x for x in rows)
    return steps
def state(a,p):
    r,h=s.lock(a['board_bottom_up'],a['hold'],a['current_and_next_five'][0],p)
    return tuple(bits(r)),h
def policy(o,act,moves,paths,U):
    nodes=s.compile_tree(s.support(o),paths)
    assert nodes.setdefault('',act)==act
    for k,p in moves.items():assert nodes.setdefault(k,p)==p
    wins=[]
    for w in s.support(o):
        if w not in paths:
            # Stop checking a fallback as soon as the deadline is mathematically lost.
            rows,h=o['board_bottom_up'],o['hold']
            for j,c in enumerate(o['current_and_next_five']+w):
                if sum('G' in r for r in rows)>8-j:break
                keys=s.choose(nodes,w[:min(j,2)],j)
                rows,h=s.lock(rows,h,c,keys)
            assert any('G' in row for row in rows)
            continue
        r=s.replay(o,nodes,w)
        if r['success']:wins.append(w)
        if w in paths:assert r['success'] and r['commands']==paths[w]
    assert set(wins)==set(paths) and len(wins)<=U
    return dict(nodes=nodes,success=wins,L=len(wins),U=U,fallback='HD through deadline or clear')
def evaluate(i):
    o=obs(i); event=s.support(o); entry=data[i-1]['entry']
    assert first[str(i)]['input']==o
    act=first[str(i)]['result']['action']
    upperA=upperB=0; A={}; B={}; mA={};mB={}; verdicts={}
    for k in sorted(set(w[0] for w in event)):
        group=[w for w in event if w[0]==k]
        a=advance(o,act,k)
        key=f'{i}-{k}'
        if key in second:
            rec=second[key]
            assert rec['input']==a
            nine=rec['result']['action']
            mB[k]=nine
        else:
            assert all(seven[f'{i}-{w}']['result']['status']=='UNSAT' for w in group)
            nine=['HD']
        candidates={tuple(nine)}
        plans={}
        for w in group:
            name=f'{i}-{w}'
            x=seven[name]
            p=certify(x,ask(name,a['board_bottom_up'],a['hold'],a['current_and_next_five']+w[1]))
            verdicts[w]=[x['result']['status'],'UNSAT']
            if x['result']['status']=='UNSAT':continue
            upperA+=1
            if p:
                candidates.add(tuple(p[0]))
                plans.setdefault(state(a,p[0]),{})[w]=p[1:]
            b=advance(a,nine,w[1])
            y=six[name]
            q=certify(y,ask(name,b['board_bottom_up'],b['hold'],b['current_and_next_five']))
            verdicts[w][1]=y['result']['status']
            if y['result']['status']!='UNSAT':upperB+=1
            if q:plans.setdefault(state(a,nine),{})[w]=q
        best=min(candidates,key=lambda p:(-len(plans.get(state(a,p),{})),list(p)!=nine,p))
        if key in second:mA[k]=list(best)
        for action,dest in [(nine,B),(list(best),A)]:
            for w,tail in plans.get(state(a,action),{}).items():dest[w]=[act,action]+tail
    pa=policy(o,act,mA,A,upperA)
    pb=policy(o,act,mB,B,upperB)
    assert pa['L']>=pb['L'] and upperA>=upperB
    return dict(id=i,case_id=data[i-1]['case_id'],mode='dead_tail' if i%2 else 'finite_projection',
                n=entry['pieces_locked_n'],r=entry['r_true'],w=entry['w_true'],g=o['garbage'],N=len(event),
                LA=pa['L'],UA=upperA,LB=pb['L'],UB=upperB,gap=pa['L']-upperB,
                observation=o,verdicts=verdicts,A=pa,B=pb)
if __name__=='__main__':
    rows=[evaluate(i) for i in range(1,25)]
    (out/'policies.json').write_text(json.dumps(rows,indent=1)+'\n')
    with (out/'summary.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])[:13],extrasaction='ignore',lineterminator='\n')
        w.writeheader();w.writerows(rows)
    for k,t in zip(('first','seven','second','six'),(first,seven,second,six)):
        print(k,len(t),Counter(v['result'].get('status') for v in t.values()),sum(v['cpu'] for v in t.values()))
