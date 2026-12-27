"""Explicit endgame conflicts. All lines start at the same t=177 position."""
from ground import *
def case():
    i,s,z,g,a=next(v for v in initial() if v[:2]==(2180,177))
    # Prefix determined by 177 locks and the six sources through I.
    assert (a['hold'],a['tape'],a['holes'])==('O','IZJLLI','674')
    start=prefix(*z['id'][:2],g,s,'first')
    assert start['pieces'][s+1:s+7]==a['tape']
    # Check the three delays to reach the previous stage exit. With at most
    # three non-digs one never needs an unseen source to disprove a fast route.
    p=call(['finish','extra'],[a])[0]
    cost,nodes=geometry(a,3)
    print('early',cost,nodes,p)
    assert cost[:3]==[4,4,2] and not p[0][1] and not p[1][1] and len(p[2][1])==5
    assert p[0][0]==['r>!']
    first=dict(b=[975,326,66]+[0]*6,holes='74',hold='O',tape='ZJLLIO')
    for width in [32,256]:
        v=call(['forks',str(width)],[dict(first,events='P'*j+'D'+'P'*(4-j)+'D')for j in range(1,5)])
        print('construct',width,[len(t)for t in v])
    long=p[0][0]+v[0][0][1]
    assert long[-1]=='H>!'
    items=[]
    for q in 'JOSTZ':
        for tag,keys in [('early',long),('wait',p[2][1])]:
            items.append(prefix(*z['id'][:2],g,s,tag+q,q,keys))
    # Same three locks, same timing of clears, same known tape and held piece.
    w=next(l[-1] for l in read('matches') if l[1:3]==[i,s])
    boards=[[262,2,30,6,6],[262,2,30,48,48],[262,386,384,960],[262,770,768,960]]
    boards=[b+[0]*(9-len(b)) for b in boards]
    assert boards[0][:3]==boards[1][:3] and skyline(boards[2])==skyline(boards[3])
    trials=[dict(z,b=b,hold='Z') for b in boards]
    profiles=call(['finish'],[dict(x,cross=2,b=x['b']+[0]*6) for x in trials])
    # One continuation with the publicly seen JS and the deterministic evaluator
    # padding after t=180 is used solely to exhibit a legal complete long route.
    common=prefix(*z['id'][:2],g,180,'common')
    tail=common['pieces'][181:196]
    assert tail=='LLIZJSOTIJLOSTZ'
    rescue=call(['forks','512'],[dict(trials[2],events='P'*10+'DD',tape=tail)])[0]
    print('rescue',len(rescue))
    for j,(x,pr) in enumerate(zip(trials,profiles)):
        b=x['b']
        route=next(moves for (c,h),moves in w if c==b and h=='Z')
        n=next((u for u,(_,plan,_) in enumerate(pr) if plan),3)
        assert n==[0,2,3,0][j]
        after=pr[n][1] if n<3 else rescue[0][1]
        item=dict(common,tag='alias'+str(j),keys=common['keys'][:s]+route+after)
        items.append(item)
        print('alias',j,route,b,skyline(b),n,after)
    blocked,nodes2=geometry(dict(trials[2],cross=1),3)
    print('skyline relaxed',blocked,nodes2)
    assert blocked==[5]*4
    runs=run(items)
    with open('target/case','w') as out:
        for item in items:
            tag=item['tag'];path=runs[tag]
            assert path[-1][:2]==[100,0] and path[s][:6]==[97,3,a['b'],'O','I',list('ZJLLI')]
            seq=''.join(map(event,path[s:-1]))
            if tag.startswith('alias'):
                j=int(tag[-1])
                assert path[180][:6]==[98,2,boards[j]+[0]*6,'Z','L',list('LIZJS')]
                assert seq[:3]=='ZZD' and path[179][7]==2
                assert [r[6] for r in path[s:s+3]]==list('IOJ' if j<2 else 'OIJ')
                assert sum(map(int.bit_count,boards[j]))==12
            else:
                assert (seq.index('D'),len(seq))==((0,7) if tag.startswith('early') else (2,5))
                assert path[s+1][5][-1]==tag[-1]
            print(tag,seq,len(path)-1)
            dump(out,[item,path])
if __name__=='__main__':case()
