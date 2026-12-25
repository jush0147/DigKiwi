"""Paired single-core timing. Archive labels are read only after the solver exits."""
import csv,gzip,json,subprocess,sys
from collections import defaultdict,Counter
from pathlib import Path
from statistics import median
from itertools import permutations
from inputs import HERE,rules,encode,line,panel,packet
from data import unseen

def positions(folder):
    if not (folder/'draw.json').exists():return panel()
    games={}
    draw=json.loads((folder/'draw.json').read_bytes())
    assert len(draw['seeds'])==32
    for i,seed in enumerate(draw['seeds']):
        rows=gzip.decompress((folder/f'{i:02}.jsonl.gz').read_bytes()).splitlines()
        end=json.loads(rows[-1])
        assert end['seed']==seed and end['strategy']=='wide' and end['pieces']==len(rows)-1
        assert end['bound'] is None and end['source']=='reject' and end['limit']==240
        for t,row in enumerate(rows[:-1]):
            o=json.loads(row)['observation']
            assert t==o['locked']
            g=o['garbage_rows']
            if (6<=t<110 and o['hold'] and 7<=g<=9 and o['remaining']>=16 and
                not any(o['rows'][g+6:]) and unseen(o).bit_count()==4):
                games[i,t]=o
    return games

def parse(output):
    rows=[]
    roots=defaultdict(dict)
    proofs=defaultdict(dict)
    for row in output.splitlines():
        tag,num,*items=row.split()
        i=int(num)
        if tag=='#':
            assert len(rows)==i
            ns,nodes,offers,checks,bfs,triples,pick,bits,n,skip,retry,all24=items
            rows.append((int(ns),pick,*map(int,(bits,nodes,offers,checks,bfs,triples,n,skip,retry,all24))))
        elif tag=='+':
            a,f,r=items
            roots[i][a]=(int(f),int(r))
        else:
            assert tag=='!'
            w,*moves=items
            assert w not in proofs[i]
            proofs[i][w]=moves
    return rows,roots,proofs

def validate(raw,obs,isdev):
    ref=raw['full'][1]
    if isdev:
        lookup={(int(r['game']),int(r['locked']),r['move']):(int(r['F']),int(r['R']))
                for r in csv.DictReader(open(HERE.parent/'reveal_order/results/roots.csv'))}
        assert lookup=={(*k,a):v for j,k in enumerate(obs) for a,v in ref[j].items()}
    for tag,(rows,roots,proofs) in raw.items():
        assert len(rows)==len(obs)
        for j,o in enumerate(obs.values()):
            _,pick,mask,*_=rows[j]
            if tag in ('forward','reverse','full'):assert roots[j]==ref[j],(tag,j,roots[j],ref[j])
            if pick=='zero':
                assert not ref[j] and not mask
            elif pick=='open':
                assert ref[j] and not mask
                assert not any(f>0 and all(a==b or f>=v[1] for b,v in ref[j].items()) for a,(f,r) in ref[j].items())
            else:
                f,r=ref[j][pick]
                assert 0<mask.bit_count()<=f<=r
                assert all(b==pick or mask.bit_count()>=v[1] for b,v in ref[j].items())
                if tag=='defer':
                    w=[''.join(s) for s in permutations(packet(o)[2])]
                    assert set(proofs[j])=={s for i,s in enumerate(w) if mask>>i&1}
                    assert {v[0] for v in proofs[j].values()}=={pick}
                    assert len({tuple(v[:3]) for v in proofs[j].values()})==1
    assert [r[1]=='open' for r in raw['full'][0]]==[r[1]=='open' for r in raw['defer'][0]]

def run(binary,folder):
    dev=not (folder/'draw.json').exists()
    obs=positions(folder)
    buf=encode([*rules(),*map(line,obs.values())])
    modes=['full','cap','defer']
    order=[modes[j:]+modes[:j] for j in range(3)]
    order.append(['forward','reverse'] if dev else ['forward'])
    answers={}
    timeline=[]
    for rep,seq in enumerate(order):
        for mode in seq:
            cmd=[binary,mode]
            if not rep or rep==3:cmd.append('dump')
            raw=parse(subprocess.check_output(cmd,input=buf,text=True))
            if mode not in answers:answers[mode]=raw
            assert len(raw[0])==len(obs)
            for j,((i,t),r) in enumerate(zip(obs,raw[0])):
                assert r[1:]==answers[mode][0][j][1:]
                timeline.append([mode,rep,i,t,*r])
            print(rep,mode,len(obs),round(sum(r[0] for r in raw[0])/1e9,3),flush=True)
    validate(answers,obs,dev)
    with (folder/'timing.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('mode pass game locked ns pick bits states offers checks bfs triples visited deferred retry all24'.split())
        w.writerows(timeline)
    with (folder/'reference.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['game','locked','move','F','R'])
        for j,k in enumerate(obs):
            for a,v in answers['full'][1][j].items():w.writerow([*k,a,*v])
    records=[]
    for j,(i,t) in enumerate(obs):
        for word,moves in answers['defer'][2][j].items():
            records.append((i,t,word,*moves))
    (folder/'paths.gz').write_bytes(gzip.compress(encode(records).encode(),mtime=0))
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))
