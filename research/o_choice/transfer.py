"""Compare cost at equal dig counts on the same tapes, including the next-hole barrier."""
from report import roots,out,advance,Path,csv,json,gzip,statistics
from collections import Counter
import sys

def frontier(o):
    # Every row of the initial blocked run must clear before the next dig.
    # Each connected component of its missing-column union takes separate pieces.
    g=o['garbage_rows']
    h=(1023^o['rows'][g-1]).bit_length()-1
    cap=o['rows'][g:]
    while cap and not cap[-1]:cap.pop()
    holes=[]
    for row in cap:
        if not row>>h&1:break
        holes.append(1023^row)
    counts=[sum(m>>x&1 for m in holes) for x in range(10)]
    due=run=0
    for n in counts+[0]:
        if n:run+=n
        else:due+=(run+3)//4;run=0
    return len(cap),sum(v.bit_count() for v in cap),h,len(holes),sum(counts),due

def read(root,tape,trace):
    q,h=tape['q'],tape['h']
    o=root['o']
    start=o['remaining']
    hits=[]
    for k,keys in enumerate(trace,1):
        u=advance(o,keys,q[k-1:],h[start-o['remaining']:])
        if u['remaining']<o['remaining']:
            hits.append(k)
            if len(hits)==6:z=frontier(u)
        o=u
    assert len(hits)==start and hits[-1]==len(trace)
    assert hits[6]-hits[5]-1>=z[-1]
    return dict(zip(['height','mass','hole','blocked','need','lower'],z),
                cost7=hits[6]-hits[5],cost8=hits[7]-hits[6],finish=hits[-1],
                **{f'd{k}':hits[k-1] for k in range(1,13)})

def aggregate(rows):
    n=len(rows)
    avg=lambda k:statistics.mean(r[k] for r in rows)
    return dict(n=n,times=[avg(f'd{i}') for i in range(1,13)],**{k:avg(k) for k in ['height','mass','blocked','need','lower','cost7','cost8','finish']},
                barrier=Counter(r['lower'] for r in rows),cost=Counter(r['cost7'] for r in rows))

def run(dest):
    tapes=json.load(open(out/'draw.json'))['tapes']
    data=[]
    for j,root in enumerate(roots):
        for b in range(0,32,8):
            name=f"{root['game']:02}-{b:02}.json.gz"
            pair=json.load(gzip.open(out/name))
            extra=json.load(gzip.open(out.parent/'follow'/name))
            for i,x in enumerate(extra):
                for arm,v in zip('WFC',[pair[2*i+1],pair[2*i],x]):
                    d=read(root,tapes[j][b+i],v['trace'])
                    data.append(dict(game=root['game'],world=b+i,arm=arm,covered=int(x['forced']>1),**d))
    with open(dest/'transfer.csv','w')as f:
        w=csv.DictWriter(f,list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
    def compare(group):
        return {arm:aggregate([r for r in group if r['arm']==arm]) for arm in 'WFC'}
    result=dict(all=compare(data),covered=compare([r for r in data if r['covered']]),
                roots={r['game']:compare([row for row in data if row['game']==r['game']]) for r in roots})
    print(json.dumps(result,indent=2))
if __name__=='__main__':run(Path(sys.argv[1]))
