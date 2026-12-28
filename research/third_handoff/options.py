"""Four histories and 128 policies. Replay one optimal suffix per successful history/word."""
from game import *
from itertools import product
from commands import prefix,run,event,games,pad,advance,follow

def main():
    i,c,s,l,_,_=next(r for r in roots() if r[0]==387)
    (src,num,t),old,b,tape,bag,left=c
    g=Game(c,s,l)
    print('R',i,c)
    assert old=='45828' and len(s)==len(l)==4 and bag=='IJLSTZ'
    assert g.hist[1][1][2]==g.hist[2][1][2] and g.hist[1][2:]==g.hist[2][2:]
    assert np.array_equal(g.s[1],g.s[2]) and np.array_equal(g.l[1],g.l[2])
    a,z=g.s[:,:,527],g.l[:,:,527]
    assert len(g.starts[0])==2 and len(g.starts[1])==4
    opts=[]
    for j in range(4):
        row=[(int(a[j,w:w+20].sum()),int(z[j,w:w+20].sum())) for w in range(0,120,20)]
        print('route',j,row)
        opts.append(row)
    outcomes={}
    for first in (0,2):
        for sel in product((first,first+1),repeat=6):
            point=tuple(map(sum,zip(*(opts[r][k] for k,r in enumerate(sel)))))
            outcomes.setdefault(point,[]).append(''.join(map(str,sel)))
    front=sorted((p for p in outcomes if not any(p!=q and p[0]<=q[0] and p[1]<=q[1]
                                                 for q in outcomes)),reverse=True)
    for p in front:print('front',p,outcomes[p])
    assert len(front)==6 and (100,19) in front
    with open('target/policies','w') as f:
        for (u,v),ls in sorted(outcomes.items()):
            for path in ls:print(path,u,v,file=f)
    game=next(v for name,j,v in games() if (name,j)==(src,num))
    orig=prefix(src,num,game,t,'root')
    assert orig['garbage'][100-left:105-left]==old
    items=[]
    shown={}
    for j,hist in enumerate(g.hist):
        assert len(hist)==6
        for w,word in enumerate(g.words):
            if not a[j,w]:continue
            n=3 if z[j,w] else 2
            seq=tape[1:]+word
            state=(tape[0],9,tuple(b),0,old+'527'[:n])
            keys=[]
            for p,d,v in hist:
                key,state=advance(seq,state,p,d,tuple(v))
                keys.append(key)
            assert shown.setdefault(j,keys)==keys
            suffix=follow(seq,state,'D'*n)
            assert suffix
            pieces,holes=pad(orig['pieces'][:t+7]+word,orig['garbage'][:105-left]+'527')
            tag=f'{j}.{word}'
            items.append(dict(tag=tag,keys=orig['keys']+keys+suffix,pieces=pieces,garbage=holes))
    for j,keys in shown.items():print(j,*keys)
    assert shown[0][0]==shown[1][0] and shown[2][0]==shown[3][0]
    traces=run(items)
    with open('target/options_scripts','w') as out:
        for item in items:
            path=traces[item['tag']]
            route,word=item['tag'].split('.')
            j=int(route)
            assert path[t][:6]==[100-left,9,b+[0]*(15-len(b)),tape[0],tape[1],list(tape[2:])]
            assert path[t-1][1]==5 and event(path[t-1])=='Z'
            assert all(path[t+1+k][5][-1]==p for k,p in enumerate(word))
            for k,(p,d,v) in enumerate(g.hist[j],t):
                assert (path[k][6],path[k][8])==(p,int(d))
                assert path[k+1][2]==v+[0]*(15-len(v))
            if j in (1,2):
                assert path[t+2][1:4]==[7+j,[25,1,1,3,3]+[0]*10,'I']
            pat=''.join(map(event,path[t:-1]))
            assert pat[:2]==('ZD' if j<2 else 'DZ') and set(pat[2:])=={'D'}
            assert path[-1][0]==100-left+7+z[j,g.words.index(word)]
            print(json.dumps(item,separators=(',',':')),file=out)
    print('replays',len(items),'locks',sum(len(t['keys']) for t in items))
if __name__=='__main__':main()
