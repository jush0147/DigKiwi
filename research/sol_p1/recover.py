"""Ask the old solver for witnesses under the highest compatible-bound root."""
from certificates import *
sys.path.insert(0,str(R/'finite9_two'))
import two


def run():
    seed=13762741001
    c=json.loads((DATA/f'{seed}.json').read_text())
    o=c['entry']
    q=o['current_and_next_five']
    best=max(c['root_bounds'],key=lambda x:x['successes'])
    mask=int(best['placed'])
    board=sum((v!='.')<<(i*10+j) for i,r in enumerate(o['board_bottom_up']) for j,v in enumerate(r))
    assert not board&mask
    board|=mask
    rows=[]
    while board:
        if board&FULL!=FULL:
            rows.append(board&FULL)
        board>>=10
    first=dict(swap=q[0]!=best['piece'],masks=rows)
    checker=two.Checker()
    try:
        alt=two.search(o,q,c['support'],checker,root=first)
        from geometry import solve
        paths=two.select(alt['routes'])
        initial=compile_tree(c['support'],paths)
        retries={}
        for s in c['offline_allowed']:
            if s in paths or s[0] not in initial:
                continue
            prefix=[initial[''],initial[s[0]]]
            rows,h=o['board_bottom_up'],o['hold']
            for i,keys in enumerate(prefix):
                rows,h=lock(rows,h,q[i],keys)
            after=dict(o,board_bottom_up=rows,hold=h,current_and_next_five=q[2:]+s,
                       garbage=sum('G' in row for row in rows))
            def realize(obs,targets):
                return checker.call(visible=obs,targets=targets)
            hit=solve(after,realize)
            retries[s]=hit
            if hit['status']=='MATCH':
                paths[s]=prefix+hit['route']
    finally:
        checker.close()
    nodes=compile_tree(c['support'],paths)
    play={s:replay(o,nodes,s) for s in c['support']}
    assert all(play[s]['success'] and play[s]['commands']==path for s,path in paths.items())
    L=sum(v['success'] for v in play.values())
    print(seed,L,c['U'],alt['stats'],nodes.get(''))
    assert L<=c['U']
    game,r,t=next(x for x in load('validation') if x[0]['seed']==seed)
    original=game['turns'][r['prefix']]['inputs']
    allowed,count=upper(o,original)
    assert len(allowed)==r['fhi']==9
    assert original!=nodes['']
    result=dict(source=seed,original=original,fixed_allowed=allowed,fixed_states=count,
                retries=retries,first=first,old_search=alt,nodes=nodes,replay=play,
                fallback=c['fallback'],L=L,U=c['U'])
    (DATA/'recovered.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    run()
