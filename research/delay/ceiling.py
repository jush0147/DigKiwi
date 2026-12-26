"""Exploratory five-lock catch-up test at the common seven-lock checkpoint."""
from score7 import *

def observed(src):
    for r in csv.DictReader((src/'games.csv').open()):
        if not int(r['changed']):continue
        i,t=int(r['i']),int(r['t'])
        raw=(src/f'{i:02}.jsonl.gz').read_bytes()
        base=json.loads(gzip.decompress(raw).splitlines()[t+7])['observation']
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        for name,o in [('wide',base),('single',ev['single']['trace'][7][0]),
                        ('guard',(ev['kept'] or ev['single'])['trace'][7][0])]:
            assert o['locked']==t+7 and o['hold'] and o['remaining']>=13
            g=o['garbage_rows']
            cap=o['rows'][g:]
            while cap and not cap[-1]:cap.pop()
            h=''.join(str((1023^a).bit_length()-1) for a in o['rows'][:g][::-1][:5])
            task=(h,o['current']+''.join(o['next'][:4]),o['hold'],g,len(cap),*cap)
            yield r,name,o,task

def run(src,build,dst):
    cases=list(observed(src))
    def solve5(flags):
        blob=encode([*rules(),*(c[-1] for c in cases)])
        return subprocess.check_output([build/'short',*flags],text=True,input=blob)
    raw=solve5([])
    assert raw==solve5(['full'])
    dump(dst/'exit.gz',raw.encode())
    rows=[];probe=[];jobs=[];wanted=[]
    for (r,name,o,task),line in zip(cases,raw.splitlines(),strict=True):
        h,s,held,g,n,*cap=task
        head,*proofs=line.split(' | ')
        lo,hi=map(int,head.split())
        d7,d12=map(int,(r[name+'_d7'],r[name+'_d12']))
        # A schedule with trailing zeros ends early. Every lock after
        # the last visible hole is an additional free dig in the relaxation.
        upper=max(x.bit_count()+(0 if x.bit_count()<len(h) else (x&-x).bit_length()-1)
                   for x in range(32) if hi>>x&1)
        lower=max(x.bit_count() for x in range(32) if lo>>x&1)
        assert lower<=upper and d12<=d7+upper
        if lower:
            for proof in proofs:
                k,*moves=proof.split()
                if int(k).bit_count()!=lower:continue
                jobs.append((dict(o,next=o['next'][:4]+['I']),'',moves));wanted.append(lower)
                break
            else:raise AssertionError
        target=max(int(r[k+'_d12']) for k in ['guard','wide'])
        need=target-d7
        outer=None
        if d12<target and upper<need and need<=5:
            k=min(need,len(h))
            probe.append(('0'*(5-need)+'1'*k+'0'*(need-k),h,s,held,n,*cap))
            outer='pending'
        rows.append(dict(i=int(r['i']),arm=name,g=g,d7=d7,d12=d12,low=d7+lower,high=d7+upper,
                         best_pair=target,outer=outer))
    if probe:
        lines=iter(subprocess.check_output([build/'outer5'],text=True,input=encode(probe)).splitlines())
        for r in rows:
            if r['outer']=='pending':r['outer']=int(next(lines).split()[0])
        assert next(lines,None) is None
    for (steps,g,h),goal in zip(check(jobs),wanted,strict=True):assert sum(s['digs'] for s in steps)==goal
    print('proofs',len(jobs),sum(len(v[-1]) for v in jobs))
    table(dst/'exit.csv',rows)
    for name in ('wide','single','guard'):
        group=[r for r in rows if r['arm']==name]
        losses=[r for r in group if r['d12']<r['best_pair']]
        print(name,'n',len(group),'behind best of Guard/Wide',len(losses),
              'cannot catch',sum(r['high']<r['best_pair'] for r in losses),
              'outer',sum(r['outer']==0 or r['best_pair']>r['d7']+5 for r in losses),
              'can catch',sum(r['low']>=r['best_pair'] for r in losses),
              'means',[(k,sum(r[k] for r in group)/len(group)) for k in ('d7','d12','low','high')])

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
