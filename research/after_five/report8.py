"""Classify the earlier losses. No game generation."""
from measure8 import *

def report(src,dst):
    data=[]
    for v in csv.DictReader((src/'values.csv').open()):
        data.append({k:(x if k=='word' else int(x)) for k,x in v.items()})
    assert len(data)==43
    tags=['exit','late','two','same','total','six','seven']
    def summarize(records):
        out={}
        for tag in tags:
            key=tag if tag in tags[:3] else tag+'_legal'
            means=sum(Fraction(r[key],r['n']) for r in records)/len(records)
            out[tag]=dict(average=str(means),share=float(means),
                          guaranteed=sum(r[key]==r['n'] for r in records),
                          impossible=sum(r[key]==0 for r in records),
                          historical=[r['i'] for r in records if r[tag+'_hit']])
        return out
    inter=[]
    for r in data:
        for tag in tags[3:]:
            assert r[tag+'_fixed']==r[tag+'_legal']
            if r[tag+'_legal']<r[tag+'_oracle']:inter.append((r['i'],tag))
    assert inter==[(5,'six')]
    answer=dict(all=summarize(data),blocked=summarize([r for r in data if r['blocked']]))
    answer['pairs']=sum(v['n'] for v in data)
    masks=json.loads((src/'policies.json').read_text())
    raw=gzip.decompress((src/'paths.gz').read_bytes()).decode()
    for i,_,tape,_,pool in cases():
        for k in tags:
            plan,legal,oracle=masks[str(i)][k]
            assert len({z.split('/')[0] for z in plan.values()})<=1
            assert legal&~oracle==0
        # Reconstruct the residual bag again, now from the entire prior tape.
        v=tape[0][0]
        archive=gzip.decompress((OLD/f'blind/{i:02}.jsonl.gz').read_bytes()).splitlines()
        reveal={}
        for record in archive[:v['locked']]:
            o=json.loads(record)['observation']
            offset=o['locked']+int(o['hold'] is not None)
            for j,p in enumerate([o['current'],*o['next']]):
                assert reveal.setdefault(offset+j,p)==p
        for j,p in enumerate([v['current'],*v['next']]):
            assert reveal.setdefault(v['locked']+1+j,p)==p
        assert sorted(reveal)==list(range(v['locked']+7))
        valid=set()
        for x in PIECES:
            for y in PIECES:
                q=''.join(reveal.values())+x+y
                if all(len(set(q[k:k+7]))==len(q[k:k+7]) for k in range(0,len(q),7)):valid.add(x+y)
        assert set(pool)==valid
    proof=defaultdict(int)
    for (lower,upper) in rows(raw):
        proof['tasks']+=1
        for m,paths in lower.values():
            proof['witnesses']+=len(paths)
            proof['locks']+=sum(map(len,paths.values()))
    proof['early_perfect']=raw.count('perfect\n')
    assert proof['tasks']==301
    answer['proof']=dict(proof)
    (dst/'summary.json').write_text(json.dumps(answer,indent=2)+'\n')
    print(answer['proof'])
    for tag in tags:
        print(tag,[(r[tag]['average'],len(r[tag]['historical'])) for r in (answer['all'],answer['blocked'])])
if __name__=='__main__':report(*map(Path,sys.argv[1:]))
