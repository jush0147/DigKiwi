"""Decompose an observed binary result with an optimal conditional value function."""
from public10 import *
from fractions import Fraction as F

def audit(src,build,dst):
    history=dict(tapes(src))
    picks=list(csv.DictReader((dst/'picks.csv').open()))
    vals={int(r['i']):r for r in csv.DictReader((dst/'values.csv').open())}
    jobs=[]
    for i,v in vals.items():
        p=picks[i]
        t=int(p['t'])
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        wide=[r['observation'] for r in history[i][t:t+11]]
        alt=[x[0] for x in ev['single']['trace'][:11]]
        root=wide[0]
        _,_,_,_,holes,seq,_,bag,*_=packet(root,7)
        words=suffix(pool(root))
        assert int(v['worlds'])==len(words) and int(v['free_lo'])==int(v['free_hi'])
        for tag,trace in [('wide',wide),('single',alt)]:
            seen=''
            assert trace[0]==root
            for j,o in enumerate(trace[1:],1):
                d=root['remaining']-o['remaining']
                g=o['garbage_rows']
                if d<7:assert holes[d:]==''.join(str((1023^r).bit_length()-1) for r in o['rows'][g-(7-d):g][::-1])
                cap=o['rows'][g:]
                while cap and not cap[-1]:cap.pop()
                job=(j,d,holes,seq,bag,seen or '-',g,o['hold'],len(cap),*cap)
                if j<=4:seen+=o['next'][-1]
                jobs.append((i,tag,j,words,seen,job))
                if d==7 or j-d>3:break
    raw=subprocess.check_output([build/'ledger'],input=encode([*rules(),*(e[-1] for e in jobs)]),text=True)
    records=[]
    for (i,tag,j,words,seen,job),line in zip(jobs,raw.splitlines(),strict=True):
        p=picks[i]
        if j==1:
            start=F(int(vals[i]['free_lo']),len(words))
            prior=start
            total=noise=F(0)
        hi,lo=[int(z,2) for z in line.split()]
        groups=defaultdict(list)
        for k,w in enumerate(words):
            if w.startswith(seen[:j-1]):groups[w[:j]].append(k)
        def count(ix):
            a,b=[sum((m>>k)&1 for k in ix) for m in (lo,hi)]
            assert a==b
            return a
        all_ix=sum(groups.values(),[])
        q=F(count(all_ix),len(all_ix))
        after=F(count(groups[seen]),len(groups[seen]))
        assert q<=prior
        if j==1:assert q==F(int(p['q_w' if tag=='wide' else 'q_s']),len(words))
        delta=prior-q
        luck=after-q
        total+=delta
        noise+=luck
        assert start-total+noise==after
        terminal=job[1]==7 or j-job[1]>3
        if terminal:assert after==int(int(p[tag+'_d10'])>=7)
        records.append(dict(i=i,arm=tag,picked=int(int(p['select'])==int(tag=='single')),lock=j,
            digs=job[1],seen=seen,V=prior,Q=q,after=after,loss=delta,innovation=luck,terminal=int(terminal)))
        prior=after
    table(dst/'ledger.csv',records)
    for arm in ['wide','single','pick']:
        rows=[r for r in records if (r['picked'] if arm=='pick' else r['arm']==arm)]
        n=len(vals)
        assert sum(r['terminal'] for r in rows)==n
        vec=[sum(r['loss'] for r in rows if r['lock']==j) for j in range(1,11)]
        print(arm,n,'mean loss by lock',[round(float(x/n),5) for x in vec],
              'mean later loss',float(sum(vec[1:])/n),'innovation',float(sum(r['innovation'] for r in rows)/n))

if __name__=='__main__':audit(*map(Path,sys.argv[1:]))
