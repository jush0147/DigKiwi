"""Replay the constructed garbage orders from spawn and check all suffixes."""
import gzip,sys,json
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,'../hidden_price')
from validate import advance,replay,holes,checkmove,TYPES,words

def certify(path,id):
    case=json.load(open(path/f'ex{id}.json'))
    traces=json.load(gzip.open(path/f'ex{id}.json.gz'))['scripts']
    if id==115:traces=[v for v in traces if v[3][0]==9889]
    o=case['o']
    t=o['locked']
    with gzip.open(f"../{case['name']}/blind/{id:02}.jsonl.gz")as f:
        tr=[json.loads(next(f))for _ in range(t+1)]
    old=tr[t]['observation']
    H=holes(o)[:4]
    assert old['rows'][4:]==o['rows'][4:]and o['garbage_rows']==4
    prefix=[]
    r0=100-o['remaining']
    for row in tr[:t]:
        a=deepcopy(row['observation'])
        d,g=100-a['remaining'],a['garbage_rows']
        for k in range(g):
            z=d+k-r0
            assert z<4
            if z>=0:a['rows'][g-1-k]=1023^(1<<H[z])
        prefix.append((a,row['decision']['inputs']))
    actual_q,actual_h={},{}
    exits=[]
    cover=set()
    for w,R,S,route,keys in traces:
        a=o
        h=H+[R,S]
        while len(h)<o['remaining']:h.append((h[-1]+1)%10)
        q=o['current']+''.join(o['next'])+w
        while len(q)<len(route)+6:
            n=(t+1+len(q))%7
            q+=''.join(c for c in TYPES if not n or c not in q[-n:])
        trials=[]
        for j,(m,k)in enumerate(zip(route,keys,strict=True)):
            trials.append((a,k))
            b=advance(a,k,q[j:],h[o['remaining']-a['remaining']:])
            checkmove(a,b,k,m)
            if j==0:
                assert b['next'][-1]==w and holes(b)[4:6]==[R,S]
            if j==6 and id==94 and w=='J'and R==3:
                exits.append(dict(s=S,code=m,types=''.join(TYPES[z>>12]for z in route),
                      cap=a['rows'][a['garbage_rows']:],current=a['current'],hold=a['hold'],
                      placements=route,keys=keys))
            a=b
        Q,H0={},{}
        assert replay(prefix+trials,a['remaining'],Q,H0)==t+len(route)
        assert all(len(set(Q[i]for i in range(j,min(j+7,len(Q)))))==min(7,len(Q)-j)for j in range(0,len(Q),7))
        assert all(H0[j]!=H0[j-1]for j in range(1,len(H0)))
        assert len(route)==7 and a['remaining']==o['remaining']-6
        for j in range(t+7):assert actual_q.setdefault(j,Q[j])==Q[j]
        for j in range(r0+4):assert actual_h.setdefault(j,H0[j])==H0[j]
        cover.add((w,R,S))
    if id==115:
        assert {S for w,R,S in cover if w=='O' and R==9}=={0,1,2,3,4,7,8}
        assert len({tuple(v[-1][0])for v in traces})==1
    if id==94:
        assert len(exits)==5 and sorted(z['s']for z in exits)==[2,4,6,7,8]
        assert len(set(tuple(z['placements'][:-1])for z in exits))==5
        for z in exits:
            assert z['current']=='J' and z['hold']=='O'
            assert [s for s in [2,4,6,7,8]if not z['cap'][0]>>s&1]==[z['s']]
        assert len({tuple(v[-1][0])for v in traces})==1
    return dict(id=id,t=t,sequence=''.join(actual_q.values()),garbage=[(z^1023).bit_length()-1 for z in actual_h.values()],
        original=holes(old)[:4],replacement=H,buttons=[k for a,k in prefix],scripts=len(traces),triples=len(cover),
        exits=sorted(exits,key=lambda z:z['s']))
if __name__=='__main__':
    print(json.dumps([certify(Path(sys.argv[1]),int(i))for i in sys.argv[2:]],indent=2))
