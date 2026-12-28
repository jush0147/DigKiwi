"""Construct six common old scripts, full new commands and a trace from lock zero."""
import sys,json
from menus import *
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

def advance(state,p,d,v):
    h,g,b,t,holes=state
    c='ZITLTI'[t]
    assert p in (h,c)
    keys=('H' if p!=c else '')+moves(b,g,p,holes[0])[d,v]
    return keys,(c if p!=c else h,next_g(g,d,b,v),v,t+1,holes[int(d):])

def follow(state,pattern):
    h,g,b,t,holes=state
    if not pattern:
        assert not holes
        return []
    for p in sorted({h,'ZITLTI'[t]}):
        for d,v in moves(b,g,p,holes[0]):
            if d!=(pattern[0]=='D'):continue
            k,s=advance(state,p,d,v)
            rest=follow(s,pattern[1:])
            if rest is not None:return [k]+rest

def main():
    idx,case,r=next(a for a in roots() if a[0]==1662)
    (src,i,t),old,b,tape,rem,left=case
    assert (src,i,t,old,b,tape,left)==('prep_timing',73,107,'341',[1009,960],'JZITLTI',43)
    game=next(z for name,j,z in games() if name==src and j==i)
    orig=prefix(src,i,game,t,'root')
    bag=orig['pieces'][:t+7]
    assert orig['garbage'][100-left:100-left+3]==old
    m,words,us,tree=data(case,r,'spare')
    assert words==['']
    paths=r[-1]
    def masks(j):return [int(x,16) for x in paths[j][1][0]]
    def bits_of(j):return union(masks(j))
    common=[j for j,(p,z) in enumerate(paths) if p[0]==['J',True,[960]]]
    for mode in ['zero','late','early','spare']:
        _,_,_,tr=data(case,r,mode)
        f=maximal(q[0] for x in tr.values() for y in x.values() for q in y.values())
        print(mode,'coverable',union(f).bit_count(),'best fixed',max(s.bit_count() for s in f),
              'optimal weighted',value(tr,us,m),'full cover routes',len(solve(f,m)) if union(f)==m else '-')
    fs=solve([bits_of(j) for j in common],m)
    ids=[next(j for j in common if bits_of(j)==mask)for mask in fs]
    test=[5,40,42,45,50,52]
    challenge=sum(1<<k for k in test)
    assert all((bits_of(j)&challenge).bit_count()<=1 for j in range(len(paths)))
    print('incompatible',test,'cover',ids)
    assert len(ids)==len(test)
    cases=[]
    old_keys={}
    for k in bits(m):
        pair=f'{k:02d}'
        j=next(j for j in ids if bits_of(j)>>k&1)
        hist=paths[j][0]
        state=(tape[0],9,tuple(b),0,old+pair)
        cmds=[]
        for p,d,v in hist:
            key,state=advance(state,p,d,tuple(v))
            cmds.append(key)
        assert old_keys.setdefault(j,tuple(cmds))==tuple(cmds)
        pat=next(pat for z,pat in zip(masks(j),['DD','PDD','DPD']) if z>>k&1)
        suffix=follow(state,pat)
        assert suffix
        pieces,holes=pad(bag,orig['garbage'][:100-left+3]+pair)
        tag=f'{pair}.{j}.{pat}'
        cases.append(dict(tag=tag,keys=orig['keys']+cmds+suffix,pieces=pieces,garbage=holes))
    assert len({a['keys'][107] for a in cases})==1
    replay=run(cases)
    peak=0
    with open('target/scripts','w') as out,open('target/policy','w') as brief:
        for a in cases:
            path=replay[a['tag']]
            pair,j,pat=a['tag'].split('.')
            hist=paths[int(j)][0]
            assert path[t][:6]==[57,9,b+[0]*13,'J','Z',list('ITLTI')]
            assert event(path[t-1])=='Z' and path[t-1][1]==3
            for n,(p,d,v) in enumerate(hist,t):
                assert path[n][6]==p and path[n][8]==int(d)
                assert path[n+1][2]==v+[0]*(15-len(v))
            assert path[-1][0]==62 and len(path)<=t+7
            st=''.join(map(event,path[t:-1]))
            assert st.count('D')==5 and st[-1]=='D'
            peak=max(peak,max(z[1]+z[9] for z in path[t:-1]))
            print(json.dumps(a,separators=(',',':')),file=out)
            print(pair,j,st,*a['keys'][t:],file=brief)
    for j in ids:
        print(j,paths[j][0],bits_of(j).bit_count(),[f'{k:02d}' for k in bits(bits_of(j)&challenge)],old_keys[j])
    print('replays',len(cases),'locks',sum(len(c['keys']) for c in cases),'peak',peak)
if __name__=='__main__':main()
