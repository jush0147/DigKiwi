"""A one-hole falsification of oracle equality. Exhaustive geometric upper bound by first two results."""
from geometry import move,trim,choose
from replay import *
from pair import calc,words
from functools import lru_cache
from collections import defaultdict

def bound(z):
    holes=list(map(int,z['holes']))
    tape=z['tape']
    # Keep A alone, B alone and J as three independent bits.
    @lru_cache(None)
    def tail(b,h,d,first,w):
        if d==7:return (2 if first<6 else 4)
        n=d+(first!=9)
        best=1 if d==6 and first==9 else 0
        for p,v in choose((tape+w)[n],h):
            for new in move(b,holes[d],p,True):
                best|=tail(new,v,d+1,first,w)
            if first==9:
                for new in move(b,holes[d],p,False):
                    best|=tail(new,v,d,d,w)
        return best
    def step2(b,h,d,k,hist):
        if len(hist)==2:
            yield hist,(b,h,d,k)
            return
        for p,v in choose(tape[len(hist)],h):
            for dig in [True,False]:
                if not dig and k!=9:continue
                for new in move(b,holes[d],p,dig):
                    code=sum(row<<(10*i) for i,row in enumerate(new)) | (ord(v)<<90) | (dig<<97)
                    assert len(new)<=9
                    yield from step2(new,v,d+dig,k if dig else d,hist+(format(code,'x'),))
    marked={}
    count=0
    for hist,state in step2(trim(z['pile']),z['hold'],0,9,()):
        count+=1
        flags={w:tail(*state,w) for w in words(z['bag'],2)}
        if any(flags.values()):marked[hist]=flags
    print('geometric prefixes',count,'positive',len(marked),'suffix states',tail.cache_info().currsize)
    return marked

def run_all():
    z=json.loads(open('target/roots').readlines()[7616])
    assert z['holes']=='275853578'
    z['holes']='275857578'
    hits=bound(z)
    result=subprocess.run(['target/release/multi-return','trace'],input=json.dumps(z),text=True,capture_output=True,check=True)
    U=words(z['bag'],2)
    N,f,arms,both,oracle,omn=calc(z,json.loads(result.stdout),7,6)
    print('strict',f,'informed',oracle)
    assert f==((42,40),(41,41),(35,42)) and oracle==((42,40),(41,41),(40,42))
    live=defaultdict(lambda:{w:0 for w in U})
    paths={}
    for (h,q,d,k),hist in map(json.loads,result.stderr.splitlines()):
        if d not in (6,7):continue
        bit=1 if d==6 else 4 if k>=6 else 2
        if d==6:assert k==9
        for w in U:
            if w.startswith(q):
                live[tuple(h)][w]|=bit
                paths[tuple(h),w,bit]=[x for u,x in hist]
    for h,s in sorted(hits.items()):
        print(h,'A',sum(bool(n&5)for n in s.values()),'B',sum(bool(n&6)for n in s.values()),'J',sum(bool(n&4)for n in s.values()))
    assert set(hits)==set(live)
    for h in hits:
        for w in U:
            for mask in (5,6,4):assert bool(live[h][w]&mask)==bool(hits[h][w]&mask)
    T,J=sorted(live)
    assert T[0]==J[0] and all(v==3 for v in live[T].values())
    assert [w for w,v in live[J].items() if not v&6]==['OZ']
    assert [w for w,v in live[J].items() if not v&4]==['OZ','ZO']
    name,num,t=z['id']
    g=next(g for a,i,g in games() if (a,i)==(name,num))
    items=[]
    indices=[]
    for h in [T,J]:
        for w in U:
            for bit in [1,2,4]:
                if (h,w,bit) not in paths:continue
                p=paths[h,w,bit]
                tag=('J' if h==J else 'T')+w+str(bit)
                item=prefix(name,num,g,t,tag,w,p)
                garbage=item['garbage']
                assert garbage[81:90]=='275853578'
                item['garbage']=garbage[:86]+'7'+garbage[87:]
                legal(item['pieces'],item['garbage'])
                items.append(item)
                indices.append([tag,p])
    replay=run(items)
    common={}
    for item in items:
        tag=item['tag']
        r=replay[tag]
        assert r[t][:6]==[81,9,z['pile'],'S','J',list('TLZOI')]
        a=sum(x[8] for x in r[t:t+6])==6
        b=sum(x[8] for x in r[t:-1])==7
        assert (a,b)=={'1':(True,False),'2':(False,True),'4':(True,True)}[tag[-1]]
        for i in [0,1]:
            key='first' if i==0 else tag[0]
            keystr=item['keys'][t+i]
            assert common.setdefault(key,keystr)==keystr
    print('checked',len(items),'paths',common)
    for mode in ['older','middle','newer','oracle']:
        seen={}
        bad=set()
        A=B=0
        for w in U:
            use_T=(mode=='newer' and w[0]=='O') or (mode=='oracle' and w=='OZ')
            if use_T:tag='T'+w+'2'
            elif w=='OZ' or (w=='ZO' and mode=='older'):tag='J'+w+'1'
            elif w=='ZO':tag='J'+w+'2'
            else:tag='J'+w+'4'
            for j,key in enumerate(dict(indices)[tag][:2]):
                if seen.setdefault(w[:j],key)!=key:bad.add(w[:j])
            A+=tag[-1]!='2'
            B+=tag[-1]!='1'
        assert bad==({'O'} if mode=='oracle' else set())
        print(mode,A,B,'anticipating',sorted(bad))
    with open('target/split','w') as out:
        dump(out,[z,[[h,s] for h,s in sorted(hits.items())],indices])
if __name__=='__main__':run_all()
