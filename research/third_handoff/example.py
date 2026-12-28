"""Witness both Pareto points and the two prefixes in R1745."""
from game import *
from commands import prefix,run,event,games,pad,advance,follow

def main():
    i,c,s,l,_,_=next(r for r in roots() if r[0]==1745)
    g=Game(c,s,l)
    (src,num,t),old,b,tape,_,left=c
    game=next(v for name,j,v in games() if (name,j)==(src,num))
    orig=prefix(src,num,game,t,'root')
    assert orig['garbage'][100-left:105-left]==old=='58732'
    assert g.words==draws('JLOZ',3)
    print(i,c,'old2',len(s),'old3',len(l))
    # Upper bounds with every word known in advance after choosing a first action.
    a=g.s[:,:,848]
    z=g.l[:,:,848]
    assert np.flatnonzero(z.any(axis=1)).tolist()==[5]
    groups={}
    for j,hist in enumerate(g.hist):
        if a[j].any():groups.setdefault(str(hist[0]),[]).append(j)
    for first,ids in groups.items():
        print(first,len(ids),int(a[ids].max(axis=0).sum()),int(z[ids].max(axis=0).sum()))
    items=[]
    for j,n in ((23,2),(5,3)):
        hist=g.hist[j]
        print('route',j,hist)
        assert len(hist)==6
        if n==3:assert np.array_equal(z[j],a[j])
        else:assert a[j].all()
        old_keys=None
        for w,word in enumerate(g.words):
            if not a[j,w]:
                print(j,word,'impossible on this route')
                continue
            seq=tape[1:]+word
            holes=old+'848'[:n]
            state=(tape[0],9,tuple(b),0,holes)
            keys=[]
            for p,d,v in hist:
                key,state=advance(seq,state,p,d,tuple(v))
                keys.append(key)
            if old_keys is None:old_keys=keys
            assert keys==old_keys
            suffix=follow(seq,state,'D'*n)
            assert suffix
            pieces,garbage=pad(orig['pieces'][:t+7]+word,orig['garbage'][:105-left]+'848')
            tag=f'{j}.{word}'
            items.append(dict(tag=tag,keys=orig['keys']+keys+suffix,pieces=pieces,garbage=garbage))
        print('old commands',*old_keys)
    traces=run(items)
    with open('target/scripts','w') as out:
        for item in items:
            path=traces[item['tag']]
            j,word=item['tag'].split('.')
            assert path[t][:6]==[100-left,9,b+[0]*(15-len(b)),tape[0],tape[1],list(tape[2:])]
            assert path[t-1][1]==5 and event(path[t-1])=='Z'
            assert all(path[t+1+k][5][-1]==p for k,p in enumerate(word))
            for k,(p,d,v) in enumerate(g.hist[int(j)],t):
                assert (path[k][6],path[k][8])==(p,int(d))
                assert path[k+1][2]==v+[0]*(15-len(v))
            pat=''.join(map(event,path[t:-1]))
            assert pat==('DDDDZDDD' if j=='23' else 'ZDDDDDDDD')
            assert path[-1][0]==100-left+pat.count('D')
            print(item['tag'],pat,*item['keys'][t:])
            print(json.dumps(item,separators=(',',':')),file=out)
    print('replays',len(items),'locks',sum(len(t['keys']) for t in items))
if __name__=='__main__':main()
