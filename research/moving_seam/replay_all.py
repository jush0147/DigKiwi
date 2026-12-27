"""One optimal nonanticipating policy per positive root, plus all entry obligations."""
from roots_mid import read,dump,sources,prefix,pad,run
from game import Game
from collections import Counter
from functools import lru_cache


def routes(g,keep,strong=False):
    @lru_cache(None)
    def support(key):
        i,b=key
        if key not in g.rule:
            return [e for e in keep if g.labels[i].get(e,0)&b]
        return [j for j,L in g.rule[key].items() if all(support(k) for k in L)]

    @lru_cache(None)
    def path(i,w,exit_id):
        if i==exit_id:exit_id=-1
        if g.states[i][1]==g.g:
            if exit_id!=-1:return None
            x,r=divmod(w.bit_length()-1,g.n)
            return [i],next(cmd for h,choices in g.rows[i][2] if h==x
                            for m,cmd in choices if m>>r&1)
        for j,m,k in g.edges[i]:
            if not w&m&g.U[j]:continue
            if j==exit_id and g.states[j][1]==g.states[i][1]:continue
            if exit_id!=-1 and g.states[j][0]>g.states[exit_id][0]:continue
            tail=path(j,w,exit_id)
            if tail:
                ids,keys=tail
                return [i]+ids,[k]+keys

    seen=set()
    def walk(key,ids,keys):
        i,b=key
        assert support(key)
        if key in seen:
            assert strong
            return
        seen.add(key)
        if key not in g.rule:
            e=support(key)[0]
            link,cmd=path(i,b,e)
            yield b,ids+link,keys+cmd,e,i
            return
        for j in (g.rule[key] if strong else support(key)[:1]):
            k=next(cmd for dest,m,cmd in g.edges[i] if dest==j and b&m==b)
            for sub in g.rule[key][j]:
                yield from walk(sub,ids+[i],keys+[k])
    plan=list(walk((0,g.all),[],[]))
    if strong:assert len(plan)==len(g.atoms())
    else:assert len({w for w,*_ in plan})==len(plan)==g.F[0].bit_count()
    path.cache_clear()
    support.cache_clear()
    return plan


def check(g,begin,plan,strong,stats,export):
    x=g.x
    t=x['id'][2]
    d0=100-x['left']
    assert begin['garbage'][d0:d0+g.g]==x['holes']
    assert begin['pieces'][t+1:t+7]==x['tape']
    commands={}
    requests=[]
    for z,(w,ids,keys,e,j) in enumerate(plan):
        col,r=divmod(w.bit_length()-1,g.n)
        word=x['words'][r]
        assert col in g.valid and len(keys)<=g.g+3
        pieces,holes=pad(begin['pieces'][:t+7]+word,begin['garbage'][:d0+g.g]+str(col))
        item=dict(tag=str(z),keys=begin['keys']+keys,pieces=pieces,garbage=holes)
        requests.append(item)
        if export:dump(export,[x['id'],strong,col,word,e,j,item])
    for a in range(0,len(requests),64):
        runs=run(requests[a:a+64])
        for tag,trace in runs.items():
            w,ids,keys,e,j=plan[int(tag)]
            col,r=divmod(w.bit_length()-1,g.n)
            word=x['words'][r]
            trace=trace[t:]
            assert trace[-1][0]==d0+g.g+1
            assert trace[0][4:6]==[x['tape'][0],list(x['tape'][1:])]
            for n,key in enumerate(keys):
                d,G,b,H,cur,q,p,lines,dug,peak=trace[n]
                assert cur==(x['tape']+word)[n]
                assert peak+G<=19
                if n<len(ids):
                    assert g.states[ids[n]]==[n,d-d0,b,H,G]
                if not strong:
                    public=tuple(keys[:n]),word[:n],col if d-d0+G>g.g else None
                    assert commands.setdefault(public,key)==key
            c=ids.index(e)
            assert trace[c-1][8]==1 and g.g-2<=trace[c][0]-d0<=g.g
            stats.update(witness=1,prefix=t,local=len(keys))
    stats.update(roots=1)


if __name__=='__main__':
    counts=[Counter(),Counter()]
    with open('target/examples','w') as out:
        for i,((x,trace),y,t,r,s) in enumerate(zip(sources(),read('input'),read('input.graph'),
                                                 read('analysis'),read('strong'),strict=True)):
            assert x==y
            if not r:continue
            g=Game(x,t)
            g.score()
            g.compile()
            begin=prefix(*x['id'][:2],trace,x['id'][2],'start')
            for strong,keep in enumerate([r[-1][-1][0],s[0][-1]]):
                plan=routes(g,keep,strong)
                check(g,begin,plan,strong,counts[strong],out if i in (49,592,139,298) else None)
    print('one policy, all entries',list(map(dict,counts)))
