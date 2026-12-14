from certificates import *


def run(seed):
    game,r,t=next(x for x in load('validation') if x[0]['seed']==seed)
    o=game['turns'][r['prefix']]['before']
    worlds=support(o)
    for s,path in r['free']['routes'].items():
        assert replay(o,compile_tree(worlds,{s:path}),s)['success']
    nodes=compile_tree(worlds,t['tree'])
    play={s:replay(o,nodes,s) for s in worlds}
    allowed,count=upper(o)
    bound,n,roots=upper(o,compatible=True)
    L=sum(v['success'] for v in play.values())
    assert L<=bound<=len(allowed)==r['hi']
    original=game['turns'][r['prefix']]['inputs']
    fixed_paths={s:[original]+route for s,route in r['forced']['routes'].items()}
    fixed_nodes=compile_tree(worlds,fixed_paths)
    fixed_play={s:replay(o,fixed_nodes,s) for s in worlds}
    assert all(fixed_play[s]['commands']==p and fixed_play[s]['success'] for s,p in fixed_paths.items())
    fixed_allowed,states=upper(o,original)
    assert len(fixed_allowed)==r['fhi']
    fixed=dict(nodes=fixed_nodes,replay=fixed_play,L=len(fixed_paths),U=len(fixed_allowed),
               allowed=fixed_allowed,states=states)
    result=dict(original=original,forced=fixed,source=seed,entry=o,task='finite6',budget=8,
                support=worlds,weight=[1,len(worlds)],single_witnesses=r['free']['routes'],
                nodes=nodes,fallback='HD each lock to deadline or clear',replay=play,
                offline_allowed=allowed,offline_states=count,compatible_states=n,
                root_bounds=roots,L=L,U=bound)
    print(seed,len(worlds),len(allowed),len(r['free']['routes']),L,bound,n)
    (DATA/f'{seed}.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    run(int(sys.argv[1]))
