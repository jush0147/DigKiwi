"""Replay all one-word deletions of the two obstructions, adapting one_spare/example.py."""
import sys
from model import *
sys.path.insert(0,'../multi_return')
sys.path.insert(0,'../contact_transfer')
from replay import prefix,run,event,games,pad
from native import invoke

@cache
def moves(b,g,p,x):
    raw=next(invoke('witness',[[b,g,p]],'witness',x))
    return {(d,tuple(v)):k for d,v,k,early in raw}

def next_g(g,d,b,v):
    return 9 if not d and sum(r.bit_count() for r in v)==4+sum(r.bit_count() for r in b) else g-int(d)

def advance(seq,state,p,d,v):
    h,g,b,t,holes=state
    c=seq[t]
    assert p in (h,c)
    keys=('H' if p!=c else '')+moves(b,g,p,holes[0])[d,v]
    return keys,(c if p!=c else h,next_g(g,d,b,v),v,t+1,holes[int(d):])

def follow(seq,state,pattern):
    h,g,b,t,holes=state
    if not pattern:
        assert not holes
        return []
    for p in sorted({h,seq[t]}):
        for d,v in moves(b,g,p,holes[0]):
            if d!=(pattern[0]=='D'):continue
            k,s=advance(seq,state,p,d,v)
            rest=follow(seq,s,pattern[1:])
            if rest is not None:return [k]+rest

def check(i,words,raw,out):
    (src,index,t),old,b,tape,_,left=cases[i]
    game=next(game for s,n,game in games() if (s,n)==(src,index))
    orig=prefix(src,index,game,t,'root')
    assert orig['garbage'][100-left:103-left]==old and len(old)==3
    bag=orig['pieces'][:t+7]
    print('R',i,'routes',len(raw),'words',words)
    masks=[list(map(lambda z:int(z,16),triple)) for hist,[triple] in raw]
    reach=[union(row) for row in masks]
    assert all(any(s>>k&1 for s in reach) for k in words)
    challenge=sum(1<<k for k in words)
    assert max((challenge&s).bit_count() for s in reach)==len(words)-1
    if i==1672:
        solvable=union(reach)
        assert all(union(z for z in reach if z>>k&1)==solvable for k in bits(solvable))
    items=[]
    for drop in words:
        cell=challenge^(1<<drop)
        j=next(j for j,s in enumerate(reach) if cell&s==cell)
        old_keys=None
        for k in bits(cell):
            pair=f'{k:02d}'
            state=(tape[0],9,tuple(b),0,old+pair)
            keys=[]
            for p,d,v in raw[j][0]:
                key,state=advance(tape[1:],state,p,d,tuple(v))
                keys.append(key)
            if old_keys is None:old_keys=keys
            assert keys==old_keys
            pat=next(pat for m,pat in zip(masks[j],['DD','PDD','DPD']) if m>>k&1)
            rest=follow(tape[1:],state,pat)
            assert rest
            pieces,holes=pad(bag,orig['garbage'][:103-left]+pair)
            tag=f'{i}.{drop}.{j}.{pair}'
            items.append(dict(tag=tag,keys=orig['keys']+keys+rest,pieces=pieces,garbage=holes))
        print('omit',drop,'route',j,'keys',*old_keys)
    replay=run(items)
    for a in items:
        path=replay[a['tag']]
        _,drop,j,pair=a['tag'].split('.')
        assert path[t][:6]==[100-left,9,b+[0]*(15-len(b)),tape[0],tape[1],list(tape[2:])]
        assert path[t-1][1]==3 and event(path[t-1])=='Z'
        for n,(p,d,v) in enumerate(raw[int(j)][0],t):
            assert path[n][6]==p and path[n][8]==int(d)
            assert path[n+1][2]==v+[0]*(15-len(v))
        assert path[-1][0]==105-left and len(path)<=t+7
        st=''.join(map(event,path[t:-1]))
        assert st.count('D')==5 and st[-1]=='D'
        print(a['tag'],st,*a['keys'][t:])
        print(json.dumps(a,separators=(',',':')),file=out)
    print('replays',len(items),'locks',sum(len(a['keys']) for a in items))

if __name__=='__main__':
    paths=list(read('paths'))
    with open('target/scripts','w') as out:
        check(1502,[12,25,27,28,29],paths[1502][-1],out)
        check(1672,[12,46,91],paths[1672][-1],out)
