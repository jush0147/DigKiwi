"""Second-engine controls for equal prefixes, hidden kicks and the two omitted moves."""
from physical import src,shapes,landings,TYPES,LIFE,transition
from verify import Game,advance
from pathlib import Path
import json,sys,gzip

def hits(rows,g,h,p):
    opts=landings(tuple(rows),g,p,True)
    return [cells for cells in opts if cells[0]==(g-1,h)]
def pair(a,b):
    k=a['k']
    assert k==b['k'] and a['q']==b['q']
    assert all(sorted(a['q'][i:i+7])==sorted(TYPES)for i in (0,7))
    assert a['q'][:2]not in ('SZ','ZS')
    initial=[1023^(1<<i)for i in range(9)]+[0]*11
    projected=[]
    for side,u in enumerate([a,b]):
        o=u['o']
        q=u['q']
        assert u['init']['rows']==initial and o['hold'] is None
        assert o['current']=='Z' and o['locked']==len(u['steps'])
        assert o['current']+''.join(o['next'])==q[o['locked']:][:6]
        g=Game(u['init'])
        for j,v in enumerate(u['steps']):
            assert 'Hold'not in v['keys'] and v['piece']==q[j]
            assert g.play(q[j],None,v)is None
        rows=[sum(x<<j for j,x in enumerate(m))for m in reversed(g.matrix)]
        assert g.g==9 and rows==o['rows'] and o['remaining']==100
        projected.append(dict(o,rows=rows[:9+k]))
        assert not hits(rows,9,8,o['next'][0])
        paths=hits(rows,9,8,'Z')
        assert len(paths)==side and u['kick']==3+side
        if side:
            cells=paths[0]
            assert list(map(list,cells))==sorted(u['afterDrop'])
            z=rows[:]
            for i,j in cells:z[i]|=1<<j
            step=dict(keys=u['keys'],piece='Z',cells=u['afterDrop'],digs=1,cap=[v for v in z[9:]if 0<v<1023])
            assert g.play('Z',None,step)is None
    assert projected[0]==projected[1]
    assert not hits(projected[0]['rows']+[0]*(11-k),9,8,'Z')
    return [k,q,0,1]

def regress(folder):
    cases=json.loads((folder/'bands.json').read_bytes())['counterexamples']
    games={}
    for i,t,h,a,p,r,x,k,dist,on in cases:
        if i not in games:
            with gzip.open(LIFE.parent/'return_path'/'blind'/f'{i:02}.jsonl.gz')as f:
                games[i]=[json.loads(v)for v in f]
        o=games[i][t]['observation']
        g=o['garbage_rows']
        m=shapes[TYPES.index(p),r,x]
        target=tuple((g-1+j,c)for j,u in enumerate(m)for c in range(10)if u>>c&1)
        assert target in hits(o['rows'],g,h,p)
        assert target not in hits(o['rows'][:g+k]+[0]*(20-g-k),g,h,p)
    return len(cases)

def chain(folder):
    solved=set()
    for name in ['motion','deeper','alternatives']:
        for line in (folder/(name+'.txt')).read_text().splitlines():
            tag,*items=line.split()
            if tag=='B':t=int(items[0].split('_')[0][1:])
            elif tag=='X':
                assert t+1 in solved
                row=tuple(map(int,items))
                j=t-114
                o=src['obs'][j]
                r=transition(tuple(o['rows']),o['garbage_rows'],o['remaining'],row,True)
                f=src['obs'][j+1]
                assert r==(tuple(f['rows']),f['garbage_rows'],f['remaining'])
                assert [TYPES[row[0]],f['hold']] in ([o['current'],o['hold']],[o['hold'],o['current']])
                assert f==advance(o,src['trace'][j],src['q'][j:],src['h'][30-o['remaining']:])
            else:
                assert tag=='E' and items[0]==f't{t}_159' and int(items[2])==0
                if int(items[3]):solved.add(t)
    assert solved==set(range(132,138))
    return sorted(solved)
folder=Path(sys.argv[1])
print(json.dumps(dict(pairs=[pair(*e)for e in json.loads((folder/'twins.json').read_bytes())],
                      false_rejections=regress(folder),closed=chain(folder)),indent=2))
