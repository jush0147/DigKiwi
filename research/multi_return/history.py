"""Rebuild the D/C/Z stream from every lock. Export only public observations at refills."""
import lzma,json,sys
from collections import Counter
from pathlib import Path
sources=['visible_bridges','prep_timing']
def games():
    for name in sources:
        i=0
        a=[]
        for z in map(json.loads,lzma.open('../'+name+'/fresh.xz')):
            if 'status' in z:
                assert z['status']=='finish' and z['cleared']==100 and z['pieces']==len(a)
                yield name,i,a
                a=[]
                i+=1
            else:a.append(z)
        assert not a

def mass(o):
    return sum(row.bit_count() for row in o['rows'][o['garbage_rows']:])
def events(game):
    obs=[a['observation'] for a in game]
    s=''
    for i,(a,z) in enumerate(zip(obs,obs[1:])):
        assert a['locked']==i and z['locked']==i+1
        d=a['remaining']-z['remaining']
        assert d in (0,1)
        c,u=divmod(mass(a)+4-d-mass(z),10)
        assert u==0 and 0<=c and c+d<=4
        g=a['garbage_rows']
        h=min(z['remaining'],max(3,g-1) if d else g if c else 9)
        assert z['garbage_rows']==h,(i,g,h)
        s+='D' if d else 'C' if c else 'Z'
    assert obs[-1]['remaining']==1 and s.count('D')==99
    return s+'D'

def positions(game,s,all9=False):
    return [i for i,r in enumerate(game) if r['observation']['garbage_rows']==9
            and (all9 or not i or game[i-1]['observation']['garbage_rows']<9)]

def old(s,t,starts):
    return [(9-s[k:t].count('D'),t-k-s[k:t].count('D')) for k in reversed(starts) if k<t]

def root(src,i,game,s,t,a,b):
    o=game[t]['observation']
    assert t>0
    h=''.join(str((1023^v).bit_length()-1) for v in reversed(o['rows'][:9]))
    assert all(u!=v for u,v in zip(h,h[1:]))
    pile=o['rows'][9:]
    n=next((j+1 for j in range(len(pile)-1,-1,-1) if pile[j]),0)
    tape=o['current']+''.join(o['next'])
    size=(t+6+int(bool(o["hold"])))%7
    seen=tape[-size:] if size else ''
    rem=''.join(p for p in 'IJLOSTZ' if p not in seen)
    assert len(rem)+len(seen)==7
    return dict(id=[src,i,t],holes=h,pile=pile[:9],height=n,hold=o['hold'],tape=tape,bag=rem,
                left=o['remaining'],old=a[:3],all9=b[:3])
def run():
    tally=Counter()
    dist=Counter()
    stream=open('target/games','w')
    roots=open('target/roots','w')
    for name,i,game in games():
        s=events(game)
        starts=positions(game,s)
        all9=positions(game,s,True)
        print(json.dumps([name,i,s,starts,all9],separators=(',',':')),file=stream)
        tally.update(games=1,locks=len(s),refill=len(starts)-1,all9=len(all9),C=s.count('C'),Z=s.count('Z'))
        for t in starts[1:]:
            a=old(s,t,starts)
            b=old(s,t,all9)
            z=root(name,i,game,s,t,a,b)
            print(json.dumps(z,separators=(',',':')),file=roots)
            tally.update(empty=not z["hold"],overheight=z['height']>9)
            for k,v in [('refill',a),('every9',b)]:
                w=tuple((r,p) for r,p in v if r>0 and p<=2)
                dist[k,len(w),z['height']>9]+=1
                if len(w)==2:
                    assert w[0][1]==1 and w[1][1]==2
                    dist[k,w[0][0],w[1][0],'both']+=1
    print(dict(tally))
    for k in ['refill','every9']:
        print(k,{p[1:]:v for p,v in dist.items() if p[0]==k})
if __name__=='__main__':run()
