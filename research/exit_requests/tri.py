"""Two preparations. Collect triangles whose first actions all reveal R,S."""
from trees import *
sys.path.insert(0,'../third_handoff')
from commands import advance,follow,games,prefix,pad,run,event

def triangles(t):
    edges=defaultdict(list)
    acts=list(t.root.actions.values())
    owner={j:a for a,u in enumerate(acts) for j in u.routes}
    for e,ids in t.ids.items():
        ab=tuple(sorted({owner[j] for j in ids}))
        if len(ab)==2 and all(acts[a].h==2 for a in ab):edges[ab].append(e)
    for a,b in sorted(edges):
        for c in range(b+1,len(acts)):
            if (a,c) in edges and (b,c) in edges:
                yield (a,b,c),[edges[a,b],edges[a,c],edges[b,c]]

def replay(t):
    (src,num,n),old,b,tape,bag,left=t.case
    game=next(z for s,i,z in games() if (s,i)==(src,num))
    base=prefix(src,num,game,n,'base')
    assert bag=='O' and old=='356' and left==34
    seq=tape[1:]+bag
    actions=list(t.root.actions.values())
    asks=[('',r+'7',e) for r,e in [('2',139),('0',144),('5',212)]]
    assert len(t.words)==1 and t.words[0]==''
    assert not t.possible(asks) and all(t.possible(pair) for pair in combinations(asks,2))
    items=[]
    first={}
    info={}
    for (_,xy,e),ab in zip(asks,[(5,8),(5,19),(8,19)],strict=True):
        assert len(t.ids[e])==2
        print('ask',xy,e,'end',key(t.hist[t.ids[e][0]]))
        seen=[]
        for j in t.ids[e]:
            hist=t.hist[j]
            a=next(m for m,v in enumerate(actions) if j in v.routes)
            seen.append(a)
            keys=[]
            state=tape[0],3,tuple(b),0,old+xy[0]
            for p,d,v,G,h in hist:
                k,state=advance(seq,state,p,d,v)
                assert state[:2]==(h,G)
                keys.append(k)
            assert first.setdefault(a,keys[0])==keys[0]
            assert len(hist)==5 and hist[0][3]==9
            tail=follow(seq,state,'D') or follow(seq,state,'PD')
            assert tail
            pieces,holes=pad(base['pieces'][:n+7]+bag,base['garbage'][:100-left+3]+xy)
            tag=f'{e}.{a}'
            info[tag]=j
            items.append(dict(tag=tag,pieces=pieces,garbage=holes,keys=base['keys']+keys+tail))
            print('action',a,'old route',j,*keys,'then',*tail)
        assert sorted(seen)==list(ab)
    traces=run(items)
    with open('target/scripts','w') as out:
        for row in items:
            tr=traces[row['tag']]
            assert tr[n][:6]==[100-left,3,b+[0]*(15-len(b)),*tape[:2],list(tape[2:])]
            assert tr[n+1][5][-1]==bag
            for m,(p,d,v,G,h) in enumerate(t.hist[info[row['tag']]],n):
                assert tr[m][6]==p and tr[m][8]==int(d)
                assert tr[m+1][1:4]==[G,list(v)+[0]*(15-len(v)),h]
            pattern=''.join(map(event,tr[n:-1]))
            assert pattern.startswith('ZZDDD') and tr[-1][0]==100-left+4
            print(row['tag'],pattern)
            print(json.dumps(row,separators=(',',':')),file=out)
    print('replayed',len(items),'locks',sum(len(a['keys']) for a in items))

if __name__=='__main__':
    counts=Counter()
    with open('target/triangles','w') as out:
        for i,c,n,r in rows(True):
            t=Tree(c,r)
            a=list(triangles(t))
            counts.update(roots=1,paths=len(r),exits=len(t.exits),queries=n,
                          triangles=len(a),found=int(bool(a)))
            print(json.dumps([i,n,len(r),len(t.exits),a],separators=(',',':')),file=out)
            if a:print('triangle root',i,len(a))
            if i==1566:replay(t)
    print('total',sorted(counts.items()))
