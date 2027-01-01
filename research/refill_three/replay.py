"""Check a separate Stacker enumeration and replay every positive five-lock row and U."""
from certificate import *
from native import run,worlds
from exhibit import task,route_to_seam

def main(deep,which):
    index,bag,hand={'':(39,'JTSLZIO','TSLZIO'),'alt-':(23,'LSITOJZ','SITOJZ'),'rival-':(48,'LSITOJZ','SITOJZ')}[which]
    def file(k):return which+k
    _,pieces,holes,cards=next(read(file('start')))
    assert pieces[-7:]==bag and holes[-3:]==[4,8,6] and cards==hand
    _,_,us,roots,_=next(read(file('compact')))
    _,_,b,rs=roots[index]
    expected=paths(rs,us)
    d={u:defaultdict(int) for u in us}
    keys={}
    count=0
    common=None
    tasks=[]
    checks=[]
    for xy,(num,opening,found,_,_) in zip(worlds([4,8,6]),read(file('native')),strict=True):
        if common is None:common=opening
        assert xy==int(num) and opening==common and len(opening)==43
        table=[]
        for moves,ends in found:
            path=route_to_seam(b,moves)
            key=[a[-1]for a in moves]
            table.append([[[p,v]for p,v,k in moves],sum(1<<us.index(c)for c,_ in ends)])
            for j in range(1,len(path)+1):
                assert keys.setdefault(path[:j],key[:j])==key[:j]
            for u,last in ends:
                d[u][path]|=1<<xy
                actions=key+([last] if last else [])
                tasks.append(task(str(len(tasks)),pieces,holes,xy,u,opening,actions))
                checks.append((u,path))
        assert sorted(table)==sorted([r,m]for r,at,ws in rs for w,m in ws if w==xy)
        count+=len(table)
    assert d==expected
    print('native positive rows',count,'opening',common)
    for u,raw in ([] if which else read('solutions')):
        selected=[tuple(tuple(t)for t in p)for p in raw]
        assert all(p[:2]==ST for p in selected)
        assert union(d[u][p] for p in selected)==union(d[u].values())
        groups=defaultdict(list)
        for p in selected:groups[p[2]].append(p)
        assert len(groups)==5 and max(map(len,groups.values()))<=2
        print('U',u,'three-state plan')
        for i,ps in enumerate(groups.values()):
            for p in ps:
                print('ABCDE'[i],' '.join(keys[p]),list(bits(d[u][p])))
    if deep:
        save(file('replays'),tasks)
        run('verify',file('replays'),file('traces'))
    locks=0
    for obj,copy,(tag,tr,end),(u,path) in zip(tasks,read(file('replays')),read(file('traces')),checks,strict=True):
        assert obj==copy and obj['tag']==tag and len(tr)==len(obj['keys'])
        assert tr[42][7]==0 and tr[43][:3]==[23,9,b+[0]*(15-len(b))]
        assert tr[43][3:6]==[cards[0],cards[1],list(cards[2:]+u)]
        for j,(p,*a) in enumerate(path):
            assert tr[43+j][6]==p
            assert tr[44+j][2]==a+[0]*(15-len(a))
        assert tr[43+len(path)][0]==26 and tr[42+len(path)][0]==25
        assert end[0]==28 and len(tr)<=49
        locks+=len(tr)
    print('verified',len(tasks),'locks',locks)
if __name__=='__main__':
    main(sys.argv[1]=='deep',sys.argv[2] if len(sys.argv)>2 else '')
