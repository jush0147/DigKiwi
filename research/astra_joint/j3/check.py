from run import entry,sources,here
import csv,gzip,json,sys
from pathlib import Path
assert __debug__
pieces='IOTSZJL'
shapes=json.loads((here.parents[2]/'support/guideline.json').read_text())['minos']

def shape(c,r):
    w=shapes[c]['width']
    pts=shapes[c]['coords']
    for _ in range(r%4):
        pts=[(w-y-1,x) for x,y in pts]
    return pts

def normalized(pts):
    i=min(x for x,y in pts)
    j=min(y for x,y in pts)
    return i,j,sorted((x-i,y-j) for x,y in pts)

def transition(a,x,j,r):
    c,i,k,rot=x['ghost']
    cells=[(i+y,k+z) for y,z in shape(c,rot)]
    if j==0:
        color,u,v,angle,_=r['action']
        assert normalized(cells)==(u,v,normalized(shape(color,angle))[2])
    board=x['rows'][:]
    assert any(y==0 or board[y-1]&(1<<z) for y,z in cells)
    for y,z in cells:
        assert 0<=y<20 and 0<=z<10 and not board[y]&(1<<z)
        board[y]|=1<<z
    dig=board[:x['g']].count(1023)
    assert dig<=1 and x['dug']==dig+(a['trace'][j-1]['dug'] if j else 0)
    g=x['g']-dig
    refill=(9-g if 1023 not in board else int(dig and g<3))
    board=[m for m in board if m!=1023]
    index=x['spawned']-a['trace'][0]['spawned']
    for h in a['holes'][index:index+refill]:board.insert(0,1023^(1<<h))
    assert not any(board[20:])
    nxt=a['trace'][j+1] if j<9 else a
    assert nxt['spawned']==x['spawned']+refill
    assert (board+[0]*20)[:20]==nxt['rows' if j<9 else 'final']

def reunion(a,b):
    for j in range(1,10):
        x,y=a['trace'][j],b['trace'][j]
        if all(x[k]==y[k] for k in ('rows','rem','g','spawned','cur','next','mask','hold')):
            assert a['trace'][j:]==b['trace'][j:] and a['final']==b['final']
            return j
    return None

def verify(a,t,r):
    assert len(a['trace'])==10 and a['root']==r['root']
    stream=a['pieces']
    assert stream[:6]==[t['cur']]+t['q']
    residual={p for n,p in enumerate(pieces) if t['mask']>>n&1}
    k=len(residual)
    assert set(stream[6:6+k])==residual
    for j in range(6+k,len(stream),7):
        bag=stream[j:j+7]
        assert len(set(bag))==len(bag)
    holes=[(1023^t['rows'][0]).bit_length()-1]+a['holes']
    assert all(x!=y for x,y in zip(holes,holes[1:]))
    hold=t['hold']
    spawned=t['spawned']
    dug=0
    for j,x in enumerate(a['trace']+[a]):
        n=x['spawned']-spawned
        assert 1<=x['g']<=9 and x['g']==t['g']+x['spawned']-t['spawned']-dug
        board=x['final'] if j==10 else x['rows']
        assert n>=0 and board[:n]==[1023^(1<<h) for h in reversed(a['holes'][spawned-t['spawned']:spawned-t['spawned']+n])]
        if j==10:break
        assert x['hold']==hold and [x['cur']]+x['next']==stream[j:j+6]
        assert x['mask']==sum(1<<pieces.index(p) for p in residual)
        transition(a,x,j,r)
        swapped=x['keys'].startswith('[Hold')
        played=hold if swapped else x['cur']
        assert x['ghost'][0]==played
        if not j:assert [played,swapped]==[r['action'][0],r['action'][4]] and x['rows']==t['rows']
        if swapped:hold=x['cur']
        residual.remove(stream[6+j])
        if not residual:residual=set(pieces)
        spawned=x['spawned']
        assert x['rem']==t['remaining']-dug and x['dug']-dug in (0,1)
        dug=x['dug']
    return [a['trace'][4]['dug'],dug,sum(v.bit_count() for v in a['final'][a['g']:])]
def analyze(folder,smoke):
    result=[]
    for i in range(4):
        t=json.loads(entry(i).splitlines()[-1])
        roots=sorted(t['panel'][0],key=lambda x:(x['ranking'],x['root']))
        ds=[]
        streams=set()
        for phase in (['smoke'] if smoke else ['smoke','rest']):
            rec=list(map(json.loads,gzip.open(folder/f'{phase}-{i}.gz')))
            assert len(rec)==(2 if phase=='smoke' else 10)
            for a,b in zip(rec[::2],rec[1::2]):
                assert a['case']==i and a['world']==len(ds)
                assert all(a[k]==b[k] for k in ['case','world','seed','pieces','holes'])
                assert a['seed']==820030000+i*100+a['world']
                streams.add((tuple(a['pieces']),tuple(a['holes'])))
                x,y=verify(a,t,roots[0]),verify(b,t,roots[1])
                ds.append(y[1]-x[1])
                result.append([i,a['world'],*x,*y,ds[-1],reunion(a,b)])
        assert len(streams)==len(ds)
        print(i,t['turn'],ds,sum(ds))
    if not smoke:
        with (folder/'paired.csv').open('w') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow('case world A5 A10 A_cap B5 B10 B_cap B10_minus_A10 reunion'.split())
            w.writerows(result)
if __name__=='__main__':analyze(Path(sys.argv[1]),len(sys.argv)>2)
