"""Rebuild legal histories for all old roots, the ten extra pairs, and synthetic examples."""
from pairs import chosen,instance
from extra import changed
from seven import example
from evaluate import P
import itertools,lzma,json

KEYS=dict(Hold='H', Left='l', Right='r', CW='>', CCW='<', Rot180='2', SD='v', HD='!')


def games(src):
    group=[]
    with lzma.open('../'+src+'/fresh.xz') as f:
        for line in f:
            a=json.loads(line)
            if 'status' in a:
                yield group
                group=[]
            else:
                group.append(a)


def make(tag,j,v):
    a=roots[j]
    _,game,t=a['id'].split('.')
    t=int(t)
    series=data[int(j>=1058)][int(game)]
    holes={}
    word=''
    keys=[]
    for k,rec in enumerate(series[:t+1]):
        o=rec['observation']
        assert o['locked']==k
        extend=k+6+int(o['hold']!=None)-len(word)
        assert extend in (1,2,6)
        view=o['current']+''.join(o['next'])
        word+=view[-extend:]
        assert word[-6:]==view
        for i,row in enumerate(reversed(o['rows'][:o['garbage_rows']]),100-o['remaining']):
            h=(1023^row).bit_length()-1
            assert row==1023^(1<<h) and holes.setdefault(i,str(h))==str(h)
        keys.append(''.join(KEYS[s] for s in rec['decision']['inputs']))
    assert word[-6:]==a['tape'][1:] and len(word)==t+7
    d=100-v['remaining']
    old=''.join(holes[i] for i in range(d))
    assert ''.join(holes[i] for i in range(d,len(holes)))==a['holes']
    assert a['holes'][0]==v['holes'][0]
    assert v['tape'][:2]==a['tape'][:2]
    pieces=word[:-5]+v['tape'][2:]
    for i in range(0,len(pieces),7):
        seq=pieces[i:i+7]
        assert len(seq)==len(set(seq))
    assert pieces[:2] not in ('SZ','ZS')
    assert ''.join(p for p in P if p not in pieces[len(pieces)//7*7:])==v['q']
    hs=old+v['holes']
    assert all(l!=r for l,r in zip(hs,hs[1:]))
    keys[-1]=v.get('act',keys[-1])
    return dict(v,tag=tag,keys=keys,pieces=pieces,garbage=hs)


if __name__=='__main__':
    roots=list(map(json.loads,open('target/roots')))
    data=[list(games(f)) for f in ('visible_bridges','prep_timing')]
    for j,a in enumerate(roots):
        print(json.dumps(make('old'+str(j),j,a)))
    for k,(j,v,m,n) in enumerate(changed(roots)):
        print(json.dumps(make('extra'+str(k),j,v)))
    for i,j,w,h,a in [*chosen(),example()]:
        print(json.dumps(make('case'+str(i),j,instance(w,h,a))))
